"""
Build script to compile SpotiDown into a single standalone executable.
Usage:
    python build.py
"""

import subprocess
import sys
import os

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

def build_exe():
    print("🚀 Installing build requirements (pyinstaller)...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    print("🔨 Building SpotiDown.exe with PyInstaller...")
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name=SpotiDown",
        "--onefile",
        "--console",
        "--clean",
        "--collect-all=imageio_ffmpeg",
        "--collect-all=yt_dlp",
        "--collect-all=mutagen",
        "--collect-all=rich",
        "--collect-all=InquirerPy",
        "--collect-all=telebot",
        "--distpath=exe",
        "main.py"
    ]
    subprocess.check_call(cmd)
    
    exe_path = os.path.join("exe", "SpotiDown.exe")
    if os.path.exists(exe_path):
        print(f"\n🎉 Build successful! Executable is located at: {os.path.abspath(exe_path)}")
    else:
        print("\n❌ Build finished, check exe/ folder.")

if __name__ == "__main__":
    build_exe()
