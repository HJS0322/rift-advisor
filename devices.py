from pathlib import Path
import os, sys
os.environ["ADB_LIBUSB"] = "1"
import subprocess
import json
import re

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
BIN = ROOT / "tools" / "scrcpy"
ADB = BIN / "adb.exe"
SCRCPY = BIN / "scrcpy.exe"


def run(*args):
    proc = subprocess.run(args, cwd=BIN, capture_output=True, timeout=12,
                          encoding="utf-8", errors="replace",
                          creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise RuntimeError("工具运行失败，请检查驱动和端口占用")
    return proc.stdout.strip()


def parse_devices(output):
    devices = []
    for row in output.splitlines():
        fields = row.split()
        if len(fields) < 2 or fields[1] not in ("device", "offline", "unauthorized"):
            continue
        serial, state = fields[:2]
        if serial.startswith("emulator-") or ":" in serial or "_adb-tls-" in serial:
            continue
        model = re.search(r"\bmodel:(\S+)", row)
        devices.append((serial, state, model[1].replace("_", " ") if model else "安卓设备"))
    return devices


def check_usb():
    devices = parse_devices(run(ADB, "devices", "-l"))
    if not devices:
        return None, "未检测到手机，请连接数据线并开启 USB 调试"
    if len(devices) > 1:
        return None, "检测到多个设备，请仅连接目标手机"
    serial, state, model = devices[0]
    if state == "unauthorized":
        return None, "请解锁手机并允许此电脑进行 USB 调试"
    if state == "offline":
        return None, "设备离线，请重新连接数据线"
    # Windows 的 devices -l 输出可能没有 usb: 字段，使用 -d 验证。
    if run(ADB, "-d", "get-serialno") != serial:
        return None, "请检查 USB 连接方式"
    return serial, f"已连接 · {model}"


def check_environment():
    import cv2, numpy as np, PIL, PySide6, win32gui, windows_capture, PyInstaller
    from PySide6.QtWidgets import QApplication, QLabel
    from PIL import Image
    app = QApplication.instance() or QApplication([])
    assert not QLabel("峡谷智囊").grab().isNull()
    img = np.asarray(Image.new("RGB", (80, 60), "blue"))
    assert cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).shape == (60, 80)
    assert win32gui.IsWindow(win32gui.GetDesktopWindow())
    print("界面、图像处理、窗口接口和打包模块检查通过")
    print("投屏工具", run(SCRCPY, "--version").splitlines()[0])
    print("调试工具", run(ADB, "version").splitlines()[1].replace("Version", "版本"))
    help_text = run(SCRCPY, "--help")
    for flag in ("--no-audio", "--no-control", "--max-fps", "--max-size"):
        assert flag in help_text
    config = json.loads((ROOT / "config.example.json").read_text("utf-8-sig"))
    assert config["fps"] == 30
    print(check_usb()[1])


if __name__ == "__main__":
    try:
        check_environment()
    except subprocess.TimeoutExpired:
        raise SystemExit("设备检查超时，请重新连接后重试")
    except OSError:
        raise SystemExit("未能启动本地工具，请检查投屏工具目录")
    except RuntimeError as error:
        raise SystemExit(str(error))

