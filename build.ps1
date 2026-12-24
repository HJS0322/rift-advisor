$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --windowed --hidden-import win32timezone --hidden-import win32api --hidden-import encodings.utf_16_le --onedir --name RiftAdvisor --log-level WARN --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets app.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }
Copy-Item .\dist\RiftAdvisor\RiftAdvisor.exe .\峡谷智囊.exe -Force
Copy-Item .\dist\RiftAdvisor\_internal . -Recurse -Force

