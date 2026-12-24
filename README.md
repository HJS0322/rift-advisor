# 峡谷智囊 · DeepSeek 阵容与出装助手

## 从源码安装

适用于 Windows 11 x64。先安装 Python 3.11（含 py 启动器）和 Git，在 PowerShell 中执行以下命令。若已下载并解压源码，直接进入项目根目录，从创建虚拟环境开始。

~~~powershell
git clone https://github.com/HJS0322/rift-advisor.git
Set-Location rift-advisor
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force tools | Out-Null
Invoke-WebRequest 'https://github.com/Genymobile/scrcpy/releases/download/v5.2/scrcpy-win64-v5.2.zip' -OutFile tools/scrcpy.zip
if ((Get-FileHash tools/scrcpy.zip).Hash -ne 'f5f70ed1f7fa09577f1b6d79743623bfd52f325c5e4d3c37eec6771d8234e0fa') { throw 'scrcpy 校验失败' }
Expand-Archive tools/scrcpy.zip tools
Rename-Item tools/scrcpy-win64-v5.2 scrcpy
.\.venv\Scripts\python.exe -X utf8 app.py
~~~

后续可双击「启动源码版.cmd」。需要生成 EXE 时，关闭助手后运行 .\build.ps1。仓库不含安装包、桌面快捷方式、私人配置、凭据或截图。

已在原电脑安装的用户可双击桌面「峡谷智囊」。不要单独移动 exe。启动源码版.cmd 是备用入口，请勿同时开两份。

## 首次使用

点「配置密钥」→「获取密钥」，登录 [DeepSeek 开放平台](https://platform.deepseek.com/api_keys)，将 DeepSeek API 密钥填入助手并保存。不要把密钥发到聊天中。保存时不联网，不验证余额和权限。凭据写入当前 Windows 用户的凭据管理器，目标为 RiftAdvisor/DeepSeek。可在「密钥已配置 · 管理」删除本机副本，撤销密钥请到开放平台操作。若没有本机凭据，则使用 DEEPSEEK_API_KEY 环境变量。

两个青色按钮均直接向 DeepSeek 官方接口发送一次图片分析，使用 [deepseek-flash](https://api-docs.deepseek.com/zh-cn/quick_start/pricing)，按输入和输出计费，不调用 OpenAI API 或 Codex。程序没有充值功能。图片在内存编码，每次附带对应提示词、填写的字段和本局最近三条文字记录（最多 2500 字符）。仅在需要时点击，并先确认无隐私信息。检查 API 费用和使用记录请到 DeepSeek 开放平台。模型不联网查询版本，推荐仅供参考。

## 一局怎么用

1. 手机接入 USB 并授权调试，助手自动启动只读投屏。断线后点「重新连接」。在有权使用的横屏录像中暂停到选人画面，留意左侧预览是否清晰。投屏窗口不能最小化。
2. 点「新建对局」，填位置和常用英雄。尚未锁定时「已选英雄」留空。点「发送选人分析」，获取首选、备选、队伍缺口、前中期计划和团战目标。看不清头像或锁定状态时以实际情况为准。常用英雄和版本会保存在本机。
3. 阵容变化后可再次点选人分析。锁定后填入英雄可获取针对该英雄的打法。点击一次会产生一次新请求。两个按钮不自动区分画面，请先核对预览。
4. 打开完整战绩面板，点「发送出装分析」。程序会沿用本局近期建议。两个模式的提示词均可在软件设置编辑。局内记录与截图保留在内存中。新建对局会清除记录，不会撤回已发送的请求。
5. 401 请核对密钥，402 检查余额，429 请稍后重试。超时可能已经计费，程序不自动重发。F8 只复制，监控也不会调用付费接口。
6. 若希望继续在原聊天里分析，请先「复制提示词」并粘贴，再按 F8 把图片粘贴进同一输入框，确认后自行发送。复制带【立即购买】或【行动建议】的回复后按 F9 导入，导入的内容也会用于本局后续一键分析。

## 快捷键和标定

- F6 启动或暂停「自动复制」。默认关闭，没有模板时不可启动。自动监控只复制图片，不上传。
- F7 切换到标题以 ChatGPT 开头的窗口，找不到时打开网页。
- F8 截取当前画面并复制。F9 仅在按下时读取剪贴板文字。系统若开启剪贴板历史或云同步，复制的图片也可能被系统保留。可在设置中修改快捷键。
- 在回放打开完整面板后点「识别标定」，拖框圈住完整双方区域，点「完整面板」。之后在不同时间重复添加面板样本，并将商店、普通画面、设置和结算分别标为「其他画面」。每类上限 12 个。会保留边缘特征文件，重置标定可删除。画面比例或布局变动需重新标定。
- 默认每秒检测约三次，连续稳定至少半秒才复制，冷却 15 秒。相似度是局部边缘匹配分数，并非准确率。自动识别尚未经过国服真实回放标定，有漏判或误判风险。手动发送与识别得分无关。
- 「装备资料」为手工 JSON 编辑器。先新增条目，填写国服官方可核实数据，保存后按主窗口填写的版本导出。当前没有预填数据，导出文件需自行上传，不会自动发给模型。
- 设置中可改帧率、分辨率、检测频率、冷却、相似度及提示词。若设备授权失效，双击「检查连接.cmd」。若画面长时间静止，请在手机重开面板并确认预览刷新后再发送。

## 适用范围

[腾讯游戏许可及服务协议](https://game.qq.com/contract.shtml) 第四、六部分涉及录制传播、未经授权的第三方软件及封号等措施。未查到国服明确许可实时出装决策辅助。只读投屏无法保证免受处罚，建议限于获准使用的录像和复盘。不要上传未经许可的游戏内容。

## 开发与复测

独立 Python 3.11 虚拟环境，依赖见 requirements.txt。主界面与业务逻辑在 app.py，设备检查在 devices.py，窗口采集和标定在 vision.py，DeepSeek 付费分析在 analysis_client.py。执行 build.ps1 重新生成根目录 exe 与 _internal。dist 是构建中间目录，运行请使用项目根目录版本。打包后 --diagnostic 参数运行 8.5 秒连接测试并在验收.log 记录设备状态和画面尺寸，不保存图片。

在 PowerShell 中运行 .\.venv\Scripts\python.exe -X utf8 -m unittest -v 执行离线测试。check_window.py 测试本地色块窗口，check_phone.py 测试真实投屏但不上传。verify_client.py 会提交合成数字测试图并消耗用量，请按需单独运行。

## 荣耀手机

1. 使用支持数据传输的线连接，解锁手机，USB 用途选「传输文件」。
2. 设置 → 关于手机 → 连点版本号 7 次，按提示验证锁屏密码。
3. 设置 → 系统和更新 → 开发人员选项 → USB 调试。若菜单不同，在设置中搜索「USB 调试」。
4. 运行连接检查，仅对自己的可信电脑允许调试。调试授权范围大于只读投屏，用毕可关闭 USB 调试并撤销授权。
5. 显示「已连接」及型号后即可进行下一阶段测试。未检出时换数据线或 USB 接口，离线时重新插拔，待授权时解锁检查弹窗。无需关闭任何系统防护。

参考 [荣耀支持](https://www.honor.com/cn/support/content/zh-cn15808494/) 和 [Android 调试桥](https://developer.android.com/tools/adb)。

## 本机环境与复测

Windows 11 专业版 64 位，Python 3.11.0，独立环境 .venv。Python 包由 PyPI 安装，版本见 requirements.txt。项目使用 [scrcpy Windows 官方包](https://github.com/Genymobile/scrcpy/releases/tag/v5.2) 的 64 位版本及内附 ADB。tools/scrcpy.zip 的 SHA-256 为 f5f70ed1f7fa09577f1b6d79743623bfd52f325c5e4d3c37eec6771d8234e0fa。无需修改系统 PATH。

在项目目录的 PowerShell 运行

~~~powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest -v
.\.venv\Scripts\python.exe -X utf8 devices.py
~~~

第一条使用模拟设备列表，第二条检查实际环境及 ADB。连接检查正常运行时也可能没有手机，须以最后一行的连接状态为准。
