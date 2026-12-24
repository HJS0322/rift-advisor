import cv2
import numpy as np
from time import monotonic
import win32gui as gui
import win32process
from windows_capture import WindowsCapture
from PySide6.QtGui import QImage


def image(a):
    h,w = a.shape[:2]
    return QImage(a.data,w,h,a.strides[0],QImage.Format.Format_BGR888).copy()


def features(frame, roi):
    h,w = frame.shape[:2]
    x,y,r,b = [round(n*d) for n,d in zip(roi,(w,h,w,h))]
    crop = frame[y:b,x:r]
    gray = cv2.cvtColor(cv2.resize(crop,(480,240),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
    edges = cv2.convertScaleAbs(cv2.Laplacian(gray,cv2.CV_16S))
    return gray, cv2.GaussianBlur(edges,(9,9),2), edges.std()


def score(a,b):
    def corr(x,y):
        if min(x.std(),y.std()) < 1:
            return 0
        return float(cv2.matchTemplate(x,y,cv2.TM_CCOEFF_NORMED)[0,0])
    parts=[corr(a[i:i+80,j:j+240],b[i:i+80,j:j+240]) for i in (0,80,160) for j in (0,240)]
    return max(0, min(1, .7*np.mean(parts)+.3*min(parts)))


class Detector:
    def __init__(self,cfg):
        self.cfg=cfg
        self.previous=self.last=None
        self.start=self.missing=None
        self.locked=False
        self.shot=-1e9

    def feed(self,frame,samples,t):
        gray,edge,sharp=features(frame,self.cfg.get("roi",[0,0,1,1]))
        pos=max((score(edge,p) for p in samples["panel"]),default=0)
        neg=max((score(edge,p) for p in samples["other"]),default=0)
        stable=self.previous is not None and cv2.absdiff(gray,self.previous).mean()<10
        self.previous=gray
        if pos<self.cfg.get("threshold",0.62) or pos<neg+0.04 or sharp<7:
            if self.missing is None: self.missing=t
            if t-self.missing>=.3: self.locked=False
            self.start=None
            return pos,False
        self.missing=None
        if not stable or self.start is None: self.start=t
        if self.locked or t-self.start<self.cfg["stable_seconds"] or t-self.shot<self.cfg["cooldown_seconds"]:
            return pos,False
        if self.last is not None and cv2.absdiff(gray,self.last).mean()<1.5:
            return pos,False
        self.last,self.shot,self.locked=gray,t,True
        return pos,True


class Stream:
    def __init__(self,hwnd,pid,cfg,samples,deliver):
        if not hwnd or win32process.GetWindowThreadProcessId(hwnd)[1]!=pid:
            raise ValueError("窗口不匹配")
        self.hwnd=hwnd
        self.closed=False
        self.active=False
        self.cfg=cfg
        self.samples=samples
        self.detector=Detector(cfg)
        self.changed=monotonic()
        self.received=0
        self.small=None
        self.capture=WindowsCapture(cursor_capture=False,window_hwnd=hwnd,minimum_update_interval=50)

        @self.capture.event
        def on_closed():
            self.closed=True

        @self.capture.event
        def on_frame_arrived(frame,control):
            now=monotonic()
            if now-self.received<1/cfg["checks_per_second"]: return
            try:
                if gui.IsIconic(hwnd) or win32process.GetWindowThreadProcessId(hwnd)[1]!=pid: return
                _,_,w,h=gui.GetClientRect(hwnd)
                if min(w,h)<80 or frame.width<w or frame.height<h: return
                x=(frame.width-w)//2
                y=max(0,frame.height-h-x)
                a=cv2.cvtColor(frame.frame_buffer[y:y+h,x:x+w],cv2.COLOR_BGRA2BGR)
                small=cv2.resize(a,(96,48))
                if self.small is None or cv2.absdiff(self.small,small).mean()>.25:
                    self.changed=now
                    self.small=small
                self.received=now
                if small.max()<12:
                    deliver(None,0,False,"检测到黑屏")
                    return
                pct,shot=0,False
                if self.active and w>h and self.samples["panel"]:
                    pct,shot=self.detector.feed(a,self.samples,now)
                deliver(a,pct,shot,"横屏" if w>h else "等待横屏")
            except Exception:
                deliver(None,0,False,"画面处理失败，请重新连接")
        self.control=self.capture.start_free_threaded()

    def stop(self):
        if not self.closed:
            self.closed=True
            self.control.stop()
