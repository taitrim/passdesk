"""
PassDesk - Script Đóng Gói Ứng Dụng Desktop Portable Windows
Sử dụng PyInstaller đóng gói ứng dụng native desktop không phụ thuộc Python cài sẵn
"""

import os
import sys
import shutil
import PyInstaller.__main__

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

def build():
    print("=== BẮT ĐẦU ĐÓNG GÓI PASSDESK PORTABLE CHO WINDOWS ===")

    # Đường dẫn template & static
    sep = ";" if sys.platform.startswith("win") else ":"
    templates_data = f"src/templates{sep}src/templates"
    static_data = f"src/static{sep}src/static"

    args = [
        "run_desktop.py",
        "--name=PassDesk",
        "--onedir",
        "--windowed",  # Không hiện cửa sổ terminal đen
        f"--add-data={templates_data}",
        f"--add-data={static_data}",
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

    print("Đang chạy PyInstaller...")
    PyInstaller.__main__.run(args)

    dist_app_dir = os.path.join(BASE_DIR, "dist", "PassDesk")
    if os.path.exists(dist_app_dir):
        # Copy thư mục vault mẫu vào dist/PassDesk/vault để chạy độc lập
        vault_dist = os.path.join(dist_app_dir, "vault")
        os.makedirs(vault_dist, exist_ok=True)
        sample_vault = os.path.join(BASE_DIR, "vault", "Enterprise_Password_Vault.kdbx")
        if os.path.exists(sample_vault):
            shutil.copy2(sample_vault, os.path.join(vault_dist, "Enterprise_Password_Vault.kdbx"))
            print(f"[+] Đã copy file Vault mẫu vào {vault_dist}")

        # Tạo file hướng dẫn sử dụng nhanh trong thư mục dist
        readme_dist = os.path.join(dist_app_dir, "HUONG_DAN_SU_DUNG.txt")
        with open(readme_dist, "w", encoding="utf-8") as f:
            f.write(
                "PASSDESK - QUẢN LÝ MẬT KHẨU & HẠ TẦNG DOANH NGHIỆP\n"
                "====================================================\n\n"
                "1. Khởi động: Nhấp đúp vào PassDesk.exe để mở ứng dụng.\n"
                "2. Mật khẩu Master mở khóa mặc định: Admin@Company2026!\n"
                "3. File CSDL KDBX được lưu tại: vault/Enterprise_Password_Vault.kdbx\n"
                "   Bạn có thể chuyển file này lên Shared Folder (SMB/Server) để nhiều\n"
                "   kỹ thuật viên cùng truy cập và chỉnh sửa.\n"
                "4. Ứng dụng hỗ trợ 7 nhóm hạ tầng hệ thống:\n"
                "   - Thiết bị Mạng (Router, Firewall, Core Switch, WiFi)\n"
                "   - Máy Chủ & Ảo Hóa (Dell/HP iDRAC, VMware ESXi, Proxmox)\n"
                "   - Quản Trị Hệ Thống (Active Directory, Root Linux, Cloud)\n"
                "   - Cơ Sở Dữ Liệu (Oracle, MS SQL, PostgreSQL, MySQL)\n"
                "   - Dịch Vụ & Web Apps (Portal HRM, ERP, CRM, Email, VPN)\n"
                "   - Key Bản Quyền Phần Mềm (Windows Server, VMware CALs)\n"
                "   - Chứng Thư & Tên Miền (SSL Wildcard, Domain DNS)\n\n"
                "5. Các trường tùy biến (Custom Fields):\n"
                "   Có thể thêm không giới hạn các thuộc tính riêng cho từng thiết bị.\n"
            )
        print(f"[+] Đã tạo file {readme_dist}")
        print("=== HOÀN TẤT ĐÓNG GÓI THÀNH CÔNG: dist/PassDesk/PassDesk.exe ===")

if __name__ == "__main__":
    build()
