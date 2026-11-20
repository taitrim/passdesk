"""
PassDesk - Script Đóng Gói 1 FILE DUY NHẤT (Single Standalone Executable)
Tạo ra 1 file dist/PassDesk.exe duy nhất có thể copy đi bất cứ đâu (Desktop, Downloads, USB)
không bao giờ báo lỗi thiếu thư mục _internal hay python311.dll.
"""

import os
import sys
import PyInstaller.__main__

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

def build_single():
    print("=== BẮT ĐẦU ĐÓNG GÓI PASSDESK THÀNH 1 FILE .EXE DUY NHẤT ===")

    sep = ";" if sys.platform.startswith("win") else ":"
    templates_data = f"src/templates{sep}src/templates"
    static_data = f"src/static{sep}src/static"
    vault_data = f"vault/Enterprise_Password_Vault.kdbx{sep}vault"
    schema_data = f"config/asset_schemas.json{sep}config"
    users_data = f"config/users.json{sep}config"

    args = [
        "run_desktop.py",
        "--name=PassDesk",
        "--onefile",  # Đóng gói tất cả Python, DLLs, UI vào 1 file EXE duy nhất
        "--windowed",  # Không hiện cửa sổ terminal đen
        f"--add-data={templates_data}",
        f"--add-data={static_data}",
        f"--add-data={vault_data}",
        f"--add-data={schema_data}",
        f"--add-data={users_data}",
        "--hidden-import=uvicorn",
        "--hidden-import=uvicorn.logging",
        "--hidden-import=uvicorn.loops",
        "--hidden-import=uvicorn.loops.auto",
        "--hidden-import=uvicorn.protocols",
        "--hidden-import=uvicorn.protocols.http",
        "--hidden-import=uvicorn.protocols.http.auto",
        "--hidden-import=uvicorn.lifespans",
        "--hidden-import=uvicorn.lifespans.on",
        "--hidden-import=pykeepass",
        "--hidden-import=webview",
        "--hidden-import=starlette",
        "--hidden-import=fastapi",
        "--clean",
        "-y"
    ]

    print("Đang chạy PyInstaller (--onefile)...")
    PyInstaller.__main__.run(args)
    print("=== HOÀN TẤT! File chạy 1-click độc lập: dist/PassDesk.exe ===")

if __name__ == "__main__":
    build_single()
