# PyInstaller build:  pyinstaller --noconfirm --clean ShutdownTimer.spec
# Produces dist/ShutdownTimer.exe (single file, no console window).

analysis = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick"],
)
pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="ShutdownTimer",
    icon="assets/icon.ico",
    console=False,
    upx=False,  # UPX packing tends to trigger antivirus false positives
    uac_admin=False,
)
