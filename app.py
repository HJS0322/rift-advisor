import sys,os,subprocess,json,time,ctypes,ctypes.wintypes as wt,webbrowser
from datetime import datetime
from PySide6.QtCore import Qt,QTimer,Signal,QObject,QThreadPool
from PySide6.QtGui import QPixmap,QIcon
from PySide6.QtWidgets import *
from devices import ROOT,BIN,SCRCPY,check_usb
import win32gui as gui
from vision import Stream,image
from analysis_client import analyze,get_key,set_key
import cv2,numpy as np

def read(name):
    return (ROOT/name).read_text("utf-8-sig").strip()

def write(name,text):
    p=ROOT/name
    tmp=p.with_suffix(".tmp")
    tmp.write_text(text,"utf-8")
    tmp.replace(p)

def button(text,action,primary=False):
    b=QPushButton(text)
    if primary: b.setObjectName("primary")
    b.clicked.connect(lambda:action())
    return b

def row(parent,*items):
    box=QHBoxLayout()
    parent.addLayout(box)
    for item in items: box.addWidget(item)
    return box

def label(text,kind=""):
    l=QLabel(text)
    l.setObjectName(kind)
    l.setWordWrap(True)
    return l

def picture():
    l=QLabel("等待画面")
    l.setAlignment(Qt.AlignCenter)
    l.setMinimumSize(200,110)
    l.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
    l.setObjectName("screen")
    return l

def paint(widget,a):
    widget.setPixmap(QPixmap.fromImage(image(a)).scaled(widget.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

class Bus(QObject):
    device=Signal(object,str)
    frame=Signal(int,object,float,bool,str)
    answer=Signal(int,str,bool)

class Main(QMainWindow):
    def __init__(self,test=False):
        super().__init__()
        self.test=test
        self.setWindowTitle("峡谷智囊  ·  DeepSeek 阵容与出装助手")
        self.resize(1090,750)
        self.setMinimumSize(840,580)
        self.cfg=json.loads(read("config.example.json"))
        try: self.cfg.update(json.loads(read("config.json")))
        except Exception: pass
        self.samples={"panel":[],"other":[]}
        for k in self.samples:
            for f in sorted(ROOT.glob(k+"-*.npy")):
                self.samples[k].append(np.load(f,allow_pickle=False))
        self.bus=Bus()
        self.bus.device.connect(self.connected)
        self.bus.frame.connect(self.received)
        self.bus.answer.connect(self.answer)
        self.proc=self.stream=self.frame=self.shot=None
        self.seq=self.game=0
        self.busy=self.probing=False
        self.history=[]
        self.logs=[]
        self.keys={}
        self.title="峡谷智囊 · 手机投屏 "+str(os.getpid())
        main=QWidget()
        self.setCentralWidget(main)
        v=QVBoxLayout(main)
        v.setContentsMargins(22,16,22,16)
        v.setSpacing(11)
        self.phone=label("正在检查手机","cyan")
        self.state=label("投屏待连接")
        row(v,label("峡谷智囊","brand"),self.phone,self.state,label("DeepSeek  /  回放分析","gold"))
        split=QHBoxLayout()
        v.addLayout(split,1)
        left,right=QVBoxLayout(),QVBoxLayout()
        split.addLayout(left,6)
        split.addLayout(right,5)
        self.live,self.still=picture(),picture()
        self.conf=label("自动识别已暂停")
        row(left,label("实时预览","head"),self.conf)
        left.addWidget(self.live,3)
        self.stamp=label("尚未截图")
        row(left,label("最近截图","head"),self.stamp)
        left.addWidget(self.still,2)
        self.hero,self.lane,self.version=QLineEdit(),QLineEdit(),QLineEdit()
        for field,hint in zip((self.hero,self.lane,self.version),("已选英雄","我的位置","国服版本")):
            field.setPlaceholderText(hint)
            field.setMaxLength(32)
        self.version.setText(self.cfg.get("version",""))
        row(right,self.hero,self.lane,self.version)
        self.pool=QLineEdit(self.cfg.get("pool",""))
        self.pool.setPlaceholderText("常用英雄，例如 盖伦、墨菲特、菲奥娜（可选）")
        self.pool.setMaxLength(160)
        self.pool.editingFinished.connect(self.save_pool)
        self.version.editingFinished.connect(self.save_pool)
        right.addWidget(self.pool)
        self.credentials=button("配置密钥",self.key_dialog)
        row(right,label("本局建议","head"),self.credentials)
        self.key_status()
        self.output=QTextBrowser()
        self.output.setPlainText("选人时填位置和常用英雄，尚未锁定请留空「已选英雄」。确认左侧是选人画面后点「发送选人分析」。\n\n进入对局后填好已选英雄，打开完整战绩面板，点「发送出装分析」。\n\n每局开始先点「新建对局」，以免沿用上局建议。")
        right.addWidget(self.output,1)
        self.draft=button("发送选人分析",lambda:self.submit(True),True)
        self.send=button("发送出装分析",self.submit,True)
        for btn in (self.draft,self.send): btn.setMinimumHeight(48)
        row(right,self.draft,self.send)
        right.addWidget(label("点任一青色按钮即发送当前画面给 DeepSeek，按用量计费。","gold"))
        self.note=label("连接后可直接发送，无需开启自动识别。","cyan")
        self.note.setMinimumHeight(42)
        right.insertWidget(right.count()-2,self.note)
        self.progress=QTimer(self)
        self.progress.timeout.connect(self.waiting)
        self.monitor=button("自动复制",self.toggle)
        row(v,self.monitor,button("仅截图复制",self.copy_live),button("复制截图",self.copy_last),button("打开 ChatGPT",self.chat),button("复制提示词",self.copy_prompt),button("导入回答",self.paste),button("新建对局",self.reset))
        row(v,button("重新连接",self.reconnect),button("识别标定",self.calibrate),button("本局历史",self.records),button("装备资料",self.items),button("软件设置",self.settings),button("调试日志",lambda:self.dialog("调试日志","\n".join(self.logs))),button("使用帮助",lambda:os.startfile(ROOT/"README.md")))
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        if not test:
            self.bind()
            self.timer.start(600)
            self.reconnect()

    def info(self,msg):
        self.note.setText(msg)
        self.note.setStyleSheet("font-weight:600;color:"+("#ffb986" if any(k in msg for k in ("失败","超时","错误","请先","未发送","没有","请检查","返回")) else "#51ddcb"))
        self.logs=(self.logs+[time.strftime("%H:%M:%S  ")+msg])[-100:]

    def bind(self):
        self.unbind()
        for n,((k,val),fn) in enumerate(zip(self.cfg["hotkeys"].items(),[self.toggle,self.chat,self.copy_live,self.paste]),1):
            try:
                if not ctypes.windll.user32.RegisterHotKey(int(self.winId()),n,0x4000,111+int(val[1:])): raise ValueError()
                self.keys[n]=fn
            except Exception: self.info(val+" 被占用，请在设置中修改")

    def unbind(self):
        for n in self.keys: ctypes.windll.user32.UnregisterHotKey(int(self.winId()),n)
        self.keys.clear()

    def nativeEvent(self,kind,ptr):
        msg=wt.MSG.from_address(int(ptr))
        if msg.message==0x312 and msg.wParam in self.keys:
            if not QApplication.activeModalWidget(): QTimer.singleShot(0,self.keys[msg.wParam])
            return True,0
        return super().nativeEvent(kind,ptr)

    def disconnect_phone(self):
        self.seq+=1
        if self.stream:
            try: self.stream.stop()
            except Exception: pass
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.proc=self.stream=self.frame=None
        self.live.setText("等待投屏")
        self.monitor.setText("自动复制")
        self.conf.setText("自动识别已暂停")
        self.state.setText("投屏待连接")

    def reconnect(self):
        if self.probing: return
        self.disconnect_phone()
        self.probing=True
        self.phone.setText("正在检查手机")
        def work():
            try: self.bus.device.emit(*check_usb())
            except Exception: self.bus.device.emit(None,"ADB 检查失败，请重新连接")
        QThreadPool.globalInstance().start(work)

    def connected(self,serial,msg):
        self.probing=False
        self.phone.setText(msg)
        if not serial:
            self.info("请检查 USB 调试授权，再点重新连接")
            return
        args=[str(SCRCPY),"-s",serial,"--no-control","--no-audio","--max-fps="+str(self.cfg["fps"]),
              "--max-size="+str(self.cfg["max_size"]),"--window-title="+self.title]
        try:
            self.proc=subprocess.Popen(args,cwd=BIN,creationflags=subprocess.CREATE_NO_WINDOW,
                                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.started=time.monotonic()
            self.state.setText("投屏启动中")
            self.info("确认左侧预览后，选择阵容或出装分析。F8 仅复制。")
        except OSError: self.info("投屏工具启动失败，请检查安装目录")

    def tick(self):
        if not self.proc: return
        if self.proc.poll() is not None or (self.stream and self.stream.closed):
            self.disconnect_phone()
            self.phone.setText("投屏已断开")
            self.info("请检查手机，点击重新连接")
            return
        if not self.stream:
            hwnd=gui.FindWindow(None,self.title)
            if hwnd:
                tag=self.seq
                try:
                    self.stream=Stream(hwnd,self.proc.pid,self.cfg,self.samples,lambda *a:self.bus.frame.emit(tag,*a))
                    gui.SetWindowPos(hwnd,0,0,0,0,0,0x0001|0x0002|0x0004|0x0010)
                    self.raise_()
                except Exception:
                    self.disconnect_phone()
                    self.info("窗口采集启动失败，请重新连接")
            elif time.monotonic()-self.started>18:
                self.disconnect_phone()
                self.info("等待投屏超时，请重新连接")
        elif gui.IsIconic(self.stream.hwnd):
            self.frame=None
            self.state.setText("请还原投屏窗口")
            self.live.setText("投屏已最小化")
        elif time.monotonic()-self.stream.changed>8:
            self.state.setText("画面静止或冻结")

    def received(self,tag,a,pct,shot,status):
        if tag!=self.seq: return
        self.frame=a
        self.state.setText(status if not self.stream or time.monotonic()-self.stream.changed<8 else "画面静止或冻结")
        if a is None:
            self.live.setText(status)
            return
        paint(self.live,a)
        if self.stream and self.stream.active:
            self.conf.setText(f"面板相似度  {pct:.0%}")
            if shot: self.copy_live()

    def current(self):
        if self.frame is None or (self.stream and (gui.IsIconic(self.stream.hwnd) or self.stream.closed)):
            self.info("暂无有效画面，请还原投屏或重新连接")
            return
        self.shot=self.frame.copy()
        paint(self.still,self.shot)
        self.stamp.setText(time.strftime("%H:%M:%S")+f"   {self.shot.shape[1]} × {self.shot.shape[0]}")
        return self.shot

    def copy_live(self):
        if self.current() is not None: self.copy_last()

    def copy_last(self):
        if self.shot is None: return self.info("请先截图")
        QApplication.clipboard().setImage(image(self.shot))
        self.info("截图已复制，没有上传")

    def save_pool(self):
        self.cfg["pool"]=self.pool.text().strip()
        self.cfg["version"]=self.version.text().strip()
        write("config.json",json.dumps(self.cfg,ensure_ascii=False,indent=2))

    def key_status(self):
        try: ready=bool(get_key())
        except Exception as e:
            self.credentials.setText("凭据异常 · 管理")
            self.logs.append("读取凭据异常 "+type(e).__name__)
            return
        self.credentials.setText("密钥已配置 · 管理" if ready else "配置密钥")

    def key_dialog(self):
        d=QDialog(self)
        d.setWindowTitle("DeepSeek 官方 API")
        d.resize(470,250)
        layout=QVBoxLayout(d)
        layout.addWidget(label("模型 deepseek-flash 支持图像输入。保存时仅写入当前用户的 Windows 凭据管理器，不发送测试请求。密钥不要发到聊天中。"))
        field=QLineEdit()
        field.setEchoMode(QLineEdit.Password)
        field.setPlaceholderText("粘贴 DeepSeek API 密钥，保存后覆盖旧值")
        layout.addWidget(field)
        msg=label("也可通过 DEEPSEEK_API_KEY 环境变量配置。","gold")
        layout.addWidget(msg)
        def save(remove=False):
            if not remove and not field.text().strip():
                msg.setText("请先填入密钥")
                return
            try: set_key("" if remove else field.text())
            except ValueError as exc: return msg.setText(str(exc))
            except Exception: return msg.setText("Windows 凭据操作失败，请检查账户权限")
            field.clear()
            self.key_status()
            self.info("已删除本机保存的凭据，环境变量仍有效" if remove else "密钥已保存，未发送画面。请重新点击分析按钮")
            d.accept()
        row(layout,button("获取密钥",lambda:webbrowser.open("https://platform.deepseek.com/api_keys")),button("删除本机密钥",lambda:save(True)),button("保存",save,True))
        for b in d.findChildren(QPushButton): b.setAutoDefault(False)
        field.returnPressed.connect(save)
        d.exec()

    def prompt(self,draft=False):
        if draft:
            return read("draft.txt")+"\n"+"\n".join(k+"："+(v.text().strip() or "未知") for k,v in [("已选英雄",self.hero),("我的位置",self.lane),("常用英雄",self.pool),("国服版本",self.version)])

        p=read("prompt.txt")
        for name,field in zip(("我的英雄","我的位置","当前游戏版本"),(self.hero,self.lane,self.version)):
            p="\n".join(name+"："+(field.text().strip() or "未知，请勿猜测") if line.startswith(name+"：") else line for line in p.splitlines())
        return p+"\n若不是完整战绩面板，请提示重新截图。版本未核实时明确标注。仅输出要求的六行。"

    def copy_prompt(self):
        QApplication.clipboard().setText(self.prompt())
        self.info("提示词已复制")

    def waiting(self):
        if self.busy:
            self.note.setText(f"DeepSeek 正在分析{self.kind} · 已等待 {int(time.monotonic()-self.begin)} 秒")

    def submit(self,draft=False):
        if self.busy: return
        self.info("已点击"+("选人" if draft else "出装")+"分析，正在检查预览")
        self.step="检查画面"
        try:
            self.prepare(draft)
        except Exception as e:
            self.answer(self.game, self.step+"失败（"+type(e).__name__+"），请查看调试日志",False)

    def prepare(self,draft):
        if self.frame is None or self.frame.shape[0]>=self.frame.shape[1]:
            return self.info("请先打开横屏选人画面或战绩面板")
        if self.stream and (time.monotonic()-self.stream.received>8 or not self.proc or self.proc.poll() is not None):
            return self.info("画面长时间没有更新，请重开战绩面板后再发送")
        self.step="读取密钥"
        try:
            if not get_key():
                self.info("请先配置 DeepSeek 密钥，未发送")
                return self.key_dialog()
        except RuntimeError as exc: return self.info(str(exc))
        self.step="截取预览"
        a=self.current()
        if a is None: return
        self.step="读取提示词"
        prompt=self.prompt(draft)+"\n本局前几次建议（仅作参考）：\n"+"\n".join(self.history[-3:])[-2500:]
        self.step="启动分析任务"
        self.busy=True
        self.begin=time.monotonic()
        self.progress.start(1000)
        self.credentials.setEnabled(False)
        self.draft.setEnabled(False)
        self.kind="选人" if draft else "战绩"
        self.send.setEnabled(False)
        (self.draft if draft else self.send).setText("正在分析…")
        self.info("已截取"+self.kind+"画面，正在连接 DeepSeek")
        self.output.setPlainText("正在发送"+self.kind+"分析请求…\n\n请稍候，不需要再点击导入回答。")
        tag=self.game
        def work():
            try: self.bus.answer.emit(tag,analyze(a,prompt),True)
            except RuntimeError as e: self.bus.answer.emit(tag,str(e),False)
            except subprocess.TimeoutExpired: self.bus.answer.emit(tag,"请求超时，没有自动重发",False)
            except Exception as e: self.bus.answer.emit(tag,"分析失败（"+type(e).__name__+"），请检查网络或使用 F8",False)
        QThreadPool.globalInstance().start(work)

    def answer(self,tag,text,ok):
        self.progress.stop()
        self.busy=False
        self.send.setEnabled(True)
        self.send.setText("发送出装分析")
        self.credentials.setEnabled(True)
        self.draft.setEnabled(True)
        self.draft.setText("发送选人分析")
        if tag!=self.game: return
        if not ok:
            self.output.setPlainText("分析未完成\n\n"+text)
            return self.info(text)
        self.add("【"+self.kind+"】\n"+text)

    def add(self,text):
        self.history.append(time.strftime("%H:%M:%S")+"\n"+text)
        self.output.setPlainText(text)
        self.info("已更新本局建议 · 仅保存在本次会话内")

    def paste(self):
        text=QApplication.clipboard().text().strip()
        if "【立即购买】" not in text and "【行动建议】" not in text:
            return self.info("未找到带【立即购买】或【行动建议】的回答")
        self.add(text[:6000])

    def reset(self):
        self.game+=1
        self.history.clear()
        self.hero.clear()
        self.lane.clear()
        self.shot=None
        self.still.setText("尚未截图")
        self.stamp.clear()
        self.output.clear()
        if self.stream and self.stream.active: self.toggle()
        if self.stream:
            from vision import Detector
            self.stream.detector=Detector(self.cfg)
        self.info("已清空本局记录。已发送的请求无法撤回。")

    def chat(self):
        targets=[]
        def find(h,_):
            if gui.IsWindowVisible(h) and gui.GetWindowText(h).startswith("ChatGPT"): targets.append(h)
        gui.EnumWindows(find,None)
        if targets:
            try:
                gui.ShowWindow(targets[0],9)
                gui.SetForegroundWindow(targets[0])
                return
            except Exception: pass
        webbrowser.open("https://chatgpt.com/")

    def dialog(self,title,text,edit=False):
        d=QDialog(self)
        d.setWindowTitle(title)
        d.resize(680,520)
        box=QVBoxLayout(d)
        area=QPlainTextEdit(text)
        area.setReadOnly(not edit)
        box.addWidget(area)
        box.addWidget(button("保存" if edit else "关闭",d.accept,True))
        if d.exec(): return area.toPlainText()

    def records(self):
        self.dialog("本局记录","\n\n".join(reversed(self.history)) or "本局还没有建议")

    def items(self):
        d=QDialog(self)
        d.setWindowTitle("国服装备资料")
        d.resize(720,500)
        v=QVBoxLayout(d)
        v.addWidget(label("手动维护 JSON 数组。每件装备须填写名称、版本、来源和更新时间。导出仅包含顶部版本对应的条目。"))
        fields="名称 价格 属性 被动 主动 合成路径 适用英雄类型 克制场景 版本 来源 更新时间".split()
        box=QPlainTextEdit(read("items.json"))
        v.addWidget(box)
        def save(export=False,append=False):
            try:
                data=json.loads(box.toPlainText())
                assert isinstance(data,list)
                for obj in data:
                    assert isinstance(obj,dict) and all(k in obj for k in fields)
                    assert all(str(obj[k]).strip() for k in ("名称","版本","来源","更新时间"))
            except Exception:
                QMessageBox.warning(d,"资料不完整","请检查格式，填写必要字段后再操作。")
                return
            if append:
                data.append(dict.fromkeys(fields,""))
                box.setPlainText(json.dumps(data,ensure_ascii=False,indent=2))
                return
            write("items.json",json.dumps(data,ensure_ascii=False,indent=2))
            if export:
                selected=[x for x in data if str(x["版本"])==self.version.text().strip()]
                if not selected:
                    QMessageBox.information(d,"无匹配资料","请先填写对应的游戏版本和资料。")
                    return
                write("装备参考.txt","国服手游装备参考（手工维护）\n"+json.dumps(selected,ensure_ascii=False,indent=2))
                os.startfile(ROOT/"装备参考.txt")
            d.accept()
        row(v,button("新增条目",lambda:save(append=True)),button("保存",save),button("保存并导出本版本",lambda:save(True)))
        d.exec()

    def settings(self):
        d=QDialog(self)
        d.setWindowTitle("软件设置")
        v=QFormLayout(d)
        inputs={}
        for k,name,lo,hi in [("fps","投屏帧率",10,60),("max_size","投屏长边上限",720,3840),("checks_per_second","每秒检测次数",1,10),("cooldown_seconds","冷却秒数",0,120),("threshold","相似度阈值（百分比）",30,99)]:
            field=QSpinBox()
            field.setRange(lo,hi)
            field.setValue(round(self.cfg.get(k,.62)*(100 if k=="threshold" else 1)))
            inputs[k]=field
            v.addRow(name,field)
        keys={}
        for k,name in zip(("monitor","chat","capture","import_text"),("开始或暂停复制","打开 ChatGPT","仅截图复制","导入文字")):
            c=QComboBox()
            c.addItems(["F"+str(i) for i in range(1,13)])
            c.setCurrentText(self.cfg["hotkeys"][k])
            keys[k]=c
            v.addRow(name,c)
        def edit():
            s=self.dialog("分析提示词",read("prompt.txt"),True)
            if s and s.strip(): write("prompt.txt",s)
        def edit_draft():
            s=self.dialog("选人提示词",read("draft.txt"),True)
            if s and s.strip(): write("draft.txt",s)
        v.addRow(button("编辑出装提示词",edit),button("编辑选人提示词",edit_draft))
        v.addRow(button("保存设置并重连",d.accept,True))
        if not d.exec(): return
        hot={k:x.currentText() for k,x in keys.items()}
        if len(set(hot.values()))!=4: return self.info("快捷键重复，未保存")
        self.cfg.update({k:f.value() for k,f in inputs.items()})
        self.cfg["threshold"]/=100
        self.cfg.update(hotkeys=hot,version=self.version.text())
        write("config.json",json.dumps(self.cfg,ensure_ascii=False,indent=2))
        self.bind()
        self.reconnect()

    def toggle(self):
        if not self.stream: return self.info("请先连接投屏")
        if not self.samples["panel"]: return self.info("自动复制需要标定。手动发送无需标定。")
        self.stream.active=not self.stream.active
        self.monitor.setText("暂停复制" if self.stream.active else "自动复制")
        self.conf.setText("监控中" if self.stream.active else "自动识别已暂停")
        self.info("自动识别只复制，不发送" if self.stream.active else "监控已暂停")

    def calibrate(self):
        from vision import features
        if self.frame is None: return self.info("请先连接投屏")
        a=self.frame.copy()
        d=QDialog(self)
        d.setWindowTitle("识别标定")
        v=QVBoxLayout(d)
        v.addWidget(label("首次请拖框选中完整面板，后续样本沿用同一区域。仅保存边缘特征。"))
        class Area(QLabel):
            def mousePressEvent(me,e):
                me.origin=e.position().toPoint()
                band.setGeometry(me.origin.x(),me.origin.y(),0,0)
                band.show()
            def mouseMoveEvent(me,e):
                from PySide6.QtCore import QRect
                band.setGeometry(QRect(me.origin,e.position().toPoint()).normalized().intersected(me.rect()))
        area=Area()
        pix=QPixmap.fromImage(image(a)).scaled(800,420,Qt.KeepAspectRatio)
        area.setPixmap(pix)
        area.setFixedSize(pix.size())
        v.addWidget(area)
        band=QRubberBand(QRubberBand.Rectangle,area)
        def store(k):
            if not self.samples["panel"] and k=="other": return
            if not self.samples["panel"]:
                r=band.geometry()
                if band.isVisible() and r.width()>80 and r.height()>50:
                    self.cfg["roi"]=[r.x()/area.width(),r.y()/area.height(),(r.x()+r.width())/area.width(),(r.y()+r.height())/area.height()]
                else: self.cfg["roi"]=[0,0,1,1]
                write("config.json",json.dumps(self.cfg,ensure_ascii=False,indent=2))
            if len(self.samples[k])>=12: return self.info("每类最多 12 个样本")
            edge=features(a,self.cfg["roi"])[1]
            np.save(ROOT/(k+"-"+str(time.time_ns())+".npy"),edge)
            self.samples[k].append(edge)
            self.info("已保存本地模板。面板 %d 张，其他 %d 张"%(len(self.samples["panel"]),len(self.samples["other"])))
            d.accept()
        def clear():
            if QMessageBox.question(d,"重置","删除本项目的全部标定特征？")!=QMessageBox.Yes: return
            if self.stream and self.stream.active: self.toggle()
            for k in self.samples:
                for p in ROOT.glob(k+"-*.npy"):
                    if p.stem.split("-")[-1].isdigit(): p.unlink()
                self.samples[k].clear()
            d.accept()
        row(v,button("完整面板",lambda:store("panel")),button("其他画面",lambda:store("other")),button("重置标定",clear))
        d.exec()

    def closeEvent(self,event):
        if self.busy:
            self.info("分析进行中，请等结果返回或超时后再关闭")
            event.ignore()
            return
        self.timer.stop()
        self.unbind()
        self.disconnect_phone()
        event.accept()

STYLE="""
QWidget{background:#091627;color:#dceaf6;font-family:'Microsoft YaHei UI';font-size:14px}
QLabel#brand{font-size:25px;font-weight:700;color:#f1ce89}
QLabel#cyan{color:#51ddcb} QLabel#gold{color:#e9c78a;font-size:13px}
QLabel#head{font-weight:600;font-size:16px}
QLabel#screen,QTextEdit,QPlainTextEdit,QLineEdit,QComboBox,QSpinBox{background:#101f34;border:1px solid #27435c;border-radius:8px;padding:7px}
QLabel#screen{background:#050e1b;padding:0}
QTextBrowser{font-size:16px;padding:12px}
QPushButton{background:#17334d;border:1px solid #29506a;border-radius:7px;padding:9px 8px}
QPushButton:hover{background:#21506a}
QPushButton#primary{background:#39d6c4;color:#052331;font-size:17px;font-weight:700}
QPushButton#primary:hover{background:#78e8d9}
QPushButton#primary:disabled{background:#7597a3}
"""
if __name__=="__main__":
    app=QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    app.setStyle("Fusion")
    localtest="--button-test" in sys.argv
    test="--smoke" in sys.argv or localtest
    w=Main(test)
    w.show()
    if "--diagnostic" in sys.argv:
        def report():
            write("验收.log",str((w.phone.text(),w.state.text(),len(w.keys),w.frame.shape if w.frame is not None else None)))
            w.close()
        QTimer.singleShot(8500,report)
    if localtest:
        def simulate(a,p):
            return "本地测试完成"
        analyze=simulate
        def run_test():
            w.frame=np.zeros((300,650,3),np.uint8)
            report=[w.credentials.text()]
            if "已配置" in w.credentials.text():
                for b in [w.draft,w.send]:
                    b.click()
                    QThreadPool.globalInstance().waitForDone(2000)
                    app.processEvents()
                    report.append(w.output.toPlainText()[:30])
            write("按钮验收.log","\n".join(report+w.logs))
            w.close()
        QTimer.singleShot(300,run_test)
    elif test:
        QTimer.singleShot(900,app.quit)
    sys.exit(app.exec())


