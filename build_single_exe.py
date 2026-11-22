"""
PassDesk - Script Đóng Gói 1 FILE DUY NHẤT (Single Standalone Executable)
Tạo ra 1 file dist/PassDesk.exe duy nhất có thể copy đi bất cứ đâu (Desktop, Downloads, USB)
không bao giờ báo lỗi thiếu thư mục _internal hay python311.dll.
"""

import os
import sys
import shutil
import PyInstaller.__main__

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

def build_single():
    print("=== BẮT ĐẦU ĐÓNG GÓI PASSDESK THÀNH 1 FILE .EXE DUY NHẤT ===")

    sep = ";" if sys.platform.startswith("win") else ":"
    templates_data = f"src/templates{sep}src/templates"
    static_data = f"src/static{sep}src/static"
    vault_data = f"vault/Enterprise_Password_Vault.kdbx{sep}vault"
    blank_kdbx_data = f"vault/blank_database.kdbx{sep}vault"
    blank_pykeepass_data = f"vault/blank_database.kdbx{sep}pykeepass"
    schema_data = f"config/asset_schemas.json{sep}config"
    users_data = f"config/users.json{sep}config"
    vault_config_data = f"config/vault_config.json{sep}config"
    ico_data = f"passdesk.ico{sep}."

    args = [
        "run_desktop.py",
        "--name=PassDesk",
        "--onefile",  # Đóng gói tất cả Python, DLLs, UI vào 1 file EXE duy nhất
        "--windowed",  # Không hiện cửa sổ terminal đen
        "--icon=passdesk.ico",  # Tích hợp Icon ứng dụng cho file EXE và taskbar
        f"--add-data={templates_data}",
        f"--add-data={static_data}",
        f"--add-data={vault_data}",
        f"--add-data={blank_kdbx_data}",
        f"--add-data={blank_pykeepass_data}",
        f"--add-data={schema_data}",
        f"--add-data={users_data}",
        f"--add-data={vault_config_data}",
        f"--add-data={ico_data}",
        "--collect-data=pykeepass",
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
        "--hidden-import=argon2",
        "--hidden-import=argon2.low_level",
        "--hidden-import=cryptography",
        "--hidden-import=cryptography.hazmat.primitives.ciphers.aead",
        "--hidden-import=win32crypt",
        "--hidden-import=scripts.check_vault_health",
        "--hidden-import=src.app",
        "--hidden-import=src.excel_manager",
        "--hidden-import=src.core",
        "--hidden-import=src.core.config",
        "--hidden-import=src.core.security",
        "--hidden-import=src.core.vault_session",
        "--hidden-import=src.routers",
        "--hidden-import=src.routers.auth",
        "--hidden-import=src.routers.vault",
        "--hidden-import=src.routers.clients",
        "--hidden-import=src.routers.entries",
        "--hidden-import=src.routers.users",
        "--hidden-import=src.routers.schemas",
        "--hidden-import=src.routers.system",
        "--hidden-import=openpyxl",
        "--hidden-import=openpyxl.styles",
        "--hidden-import=et_xmlfile",
        "--hidden-import=msoffcrypto",
        "--hidden-import=msoffcrypto.method",
        "--hidden-import=msoffcrypto.format",
        "--hidden-import=olefile",
        "--hidden-import=webview",
        "--hidden-import=starlette",
        "--hidden-import=fastapi",
        "--clean",
        "-y"
    ]

    print("Đang chạy PyInstaller (--onefile)...")
    PyInstaller.__main__.run(args)
    print("=== HOÀN TẤT ĐÓNG GÓI! ===")

    dist_exe = os.path.join(BASE_DIR, "dist", "PassDesk.exe")
    if os.path.exists(dist_exe):
        print(f"File tạo thành công tại: {dist_exe} ({os.path.getsize(dist_exe) // 1024 // 1024} MB)")
        root_exe = os.path.join(BASE_DIR, "PassDesk.exe")
        try:
            shutil.copy2(dist_exe, root_exe)
            print(f"Đã tự động cập nhật file tại thư mục gốc: {root_exe}")
        except Exception as e:
            print(f"Không thể copy sang root: {e}")
        downloads_dir = os.path.expanduser("~/Downloads")
        dest_downloads = os.path.join(downloads_dir, "PassDesk.exe")
        try:
            shutil.copy2(dist_exe, dest_downloads)
            print(f"Đã tự động cập nhật file sang Downloads: {dest_downloads}")
            try:
                shutil.copy2(os.path.join(BASE_DIR, "passdesk.ico"), os.path.join(downloads_dir, "passdesk.ico"))
            except Exception:
                pass
            # Bảo mật chống sửa file: Tệp cấu hình đã được đóng gói an toàn bên trong file .exe (sys._MEIPASS)
            # Không trích xuất JSON thô ra ngoài Downloads để ngăn người dùng sửa đổi lậu.
            downloads_config = os.path.join(downloads_dir, "config")
            if os.path.exists(downloads_config):
                # Đồng bộ file users có niêm phong chữ ký số HMAC-SHA256
                shutil.copy2(os.path.join(BASE_DIR, "config", "users.json"), os.path.join(downloads_config, "users.json"))
        except Exception as e:
            print(f"Không thể copy sang Downloads (có thể file đang mở): {e}")

if __name__ == "__main__":
    build_single()
