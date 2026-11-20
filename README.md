# 🛡️ PassDesk — Quản Lý Hạ Tầng IT, Tài Sản & Mật Khẩu Đa Khách Hàng

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python: 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB.svg?logo=python&logoColor=white)](https://python.org)
[![Storage: KDBX v4](https://img.shields.io/badge/Storage-KeePass%20KDBX%20v4-brightgreen.svg)](https://keepass.info)
[![UI: Apple System Settings / TwinDesk](https://img.shields.io/badge/UI-Liquid%20Glass%20(TwinDesk%20Style)-0a84ff.svg)](https://github.com/InukaAsith/TwinDesk)
[![Platform: Windows Desktop Portable](https://img.shields.io/badge/Platform-Windows%20Portable%20x64-black.svg?logo=windows)](https://microsoft.com)

> **PassDesk** là giải pháp phần mềm desktop mã nguồn mở chuyên sâu cho quản trị viên hệ thống (SysAdmins), kỹ sư mạng, DevOps và các đơn vị cung cấp dịch vụ CNTT (MSP). PassDesk quản lý toàn diện toàn bộ tài khoản, thiết bị mạng, máy chủ vật lý/ảo hóa, cơ sở dữ liệu, key bản quyền và chứng thư số SSL cho nhiều tổ chức/khách hàng khác nhau trên **một file cơ sở dữ liệu duy nhất** đặt tại thư mục chia sẻ mạng (Windows Server SMB Share / NAS).
>
> Giao diện được thiết kế chuẩn mực theo phong cách **Liquid Glass / Apple System Settings** kế thừa từ dự án mã nguồn mở [TwinDesk](https://github.com/InukaAsith/TwinDesk) (GPL-3.0).

---

## ✨ Điểm Nổi Bật

### 1. 🖥️ Quản Trị Toàn Diện 7 Nhóm Hạ Tầng Doanh Nghiệp (ITAM)
Mỗi khách hàng được tự động phân nhóm với các thông số chuẩn hóa và mẫu trường nhập liệu thông minh:
1. 🌐 **Thiết Bị Mạng (Network)**: Router, Firewall, Core Switch, Access Point, VPN Gateway (`Management_IP`, `Port`, `Protocol`, `Enable_Secret`).
2. 🖥️ **Máy Chủ & Ảo Hóa (Server)**: Dell/HP iDRAC, IPMI, VMware ESXi vCenter, Proxmox, Hyper-V (`iDRAC_IP`, `Specs`, `OS`, `Service_Tag`).
3. 👑 **Quản Trị Hệ Thống (Admin)**: Active Directory Domain Admin, Linux Root, AWS/Azure IAM (`Domain`, `Tenant_ID`, `MFA_Backup_Token`).
4. 🗄️ **Cơ Sở Dữ Liệu (Database)**: Oracle 19c, MS SQL Server, PostgreSQL, MySQL, Redis (`Host_IP`, `Port`, `DB_Name`, `SID_Schema`).
5. ☁️ **Dịch Vụ Web & App (WebApp)**: Portal HRM, ERP Core, CRM, Internal Wiki, Cloud Storage (`URL`, `SSO_Provider`, `Admin_Portal`).
6. 🔑 **Key Bản Quyền Phần Mềm (License)**: Windows Server, SQL Server Core, VMware vSphere, Antivirus (`Product_Name`, `License_Key`, `Seats_Cores`, `PO_Number`).
7. 📜 **Chứng Thư & Tên Miền (Certificate)**: SSL Wildcard, SAN Certs, DNS Registrar (`Domain`, `Issuer_CA`, `DNS_Provider`, `Auto_Renew`).

### 2. 🧩 Hỗ Trợ Dynamic Custom Fields (Trường Thuộc Tính Tùy Biến)
* Không giới hạn số lượng trường tùy biến cho mỗi tài sản hoặc thiết bị.
* Cơ chế tự động nhận diện và bảo vệ bí mật (**Secret Masking**): Tự động che mắt `••••••••••••` với nút bật/tắt hiển thị (`👁️`) và sao chép 1-click cho các trường chứa từ khóa nhạy cảm (`secret`, `key`, `password`, `token`, `private`).
* Lưu trữ nguyên bản trong chuẩn **KDBX v4 Custom String Fields** mà không làm thay đổi cấu trúc bảo mật.

### 3. 📂 1 File CSDL Duy Nhất Trên Shared Folder (SMB / Windows Server)
* Toàn bộ dữ liệu của tất cả khách hàng được lưu gói gọn trong file duy nhất: `vault/Enterprise_Password_Vault.kdbx`.
* Mã hóa cấp độ quân sự: **AES-256** kết hợp hàm dẫn xuất khóa **Argon2id** (chống brute-force GPU).
* Đặt trên folder chia sẻ mạng nội bộ (`\\SERVER\IT_Vault$`) với phân quyền Windows NTFS (Read/Write cho IT Staff, cấm xóa file).
* Cơ chế chống xung đột ghi đồng thời: Khi lưu dữ liệu, PassDesk tự động tạo bản sao lưu tạm thời và đồng bộ an toàn.

### 4. 🚨 Trung Tâm Cảnh Báo Bản Quyền Hết Hạn & Mật Khẩu Yếu (Security Audit)
* **Cảnh báo đếm ngược thời hạn**: Phát hiện các chứng thư SSL, key bản quyền sắp hết hạn trong vòng 30 ngày hoặc đã quá hạn.
* **Đánh giá độ an toàn Entropy**: Tự động đo độ phức tạp mật khẩu, phát hiện các mật khẩu mặc định nguy hiểm (`admin`, `123456`, `cisco`, `password`) để khuyến cáo kỹ thuật viên đổi ngay.

### 5. 🎨 Giao Diện Liquid Glass Chuẩn TwinDesk
* Thanh bên macOS Settings với square tile icons phân loại màu sắc rực rỡ.
* Bộ điều khiển Segmented Pill chuyển tab hạ tầng mượt mà.
* Khung hiển thị Card Bo Góc với specular lit rim, hiển thị thông tin rõ ràng, hỗ trợ sao chép 1-click có thông báo Toast phản hồi.

---

## 🚀 Hướng Dẫn Khởi Chạy Nhanh (Windows)

### Cách 1: Chạy Trực Tiếp Bằng VBScript (Không hiện cửa sổ đen Console)
Nhấp đúp chuột vào:
👉 **[PassDesk.vbs](file:///d:/AI%20SOFT/PASS_MGMT/PassDesk.vbs)**

### Cách 2: Chạy Qua File Batch
Nhấp đúp chuột vào:
👉 **[CHAY_APP_DESKTOP.bat](file:///d:/AI%20SOFT/PASS_MGMT/CHAY_APP_DESKTOP.bat)**

### Cách 3: Chạy File Portable Độc Lập (.EXE)
Sau khi đóng gói, chạy trực tiếp file:
👉 `dist/PassDesk/PassDesk.exe`

* **Mật khẩu Master Vault mặc định:**
  ```text
  Admin@Company2026!
  ```

---

## 🛠️ Đóng Gói Ứng Dụng Portable (PyInstaller)

Để biên dịch ứng dụng thành thư mục Portable phân phối cho nhân viên không cần cài Python:
```powershell
python build_portable.py
```
Kết quả đóng gói sẽ nằm tại thư mục `dist/PassDesk/` sẵn sàng copy sang USB hoặc thư mục mạng.

---

## 📁 Cấu Trúc Thư Mục Dự Án

```
PASS_MGMT/
├── PassDesk.vbs                      # ⭐ Cửa sổ Native Desktop (Khởi động êm ái, không hiện console)
├── CHAY_APP_DESKTOP.bat              # Script khởi động PassDesk Desktop
├── run_desktop.py                    # File khởi tạo cửa sổ Desktop Native (WebView2)
├── build_portable.py                 # Script đóng gói PyInstaller thành PassDesk.exe
├── vault/
│   └── Enterprise_Password_Vault.kdbx # File cơ sở dữ liệu mã hóa KDBX đặt trên Server Share
├── src/
│   ├── app.py                        # FastAPI Backend & Engine xử lý file KDBX
│   ├── templates/
│   │   └── index.html                # Giao diện Liquid Glass TwinDesk hoàn chỉnh
│   └── static/
│       └── glass.css                 # CSS Design Tokens phong cách TwinDesk
├── scripts/
│   ├── check_vault_health.py         # Quét kiểm toán Mật khẩu yếu & Hết hạn (CLI)
│   ├── generate_vault_template.py    # Sinh cơ sở dữ liệu mẫu KDBX với 7 nhóm hạ tầng
│   └── setup_shared_folder.ps1       # Cấu hình phân quyền SMB Share trên Windows Server
├── requirements.txt                  # Danh sách thư viện Python
├── LICENSE                           # Giấy phép GPL-3.0
└── README.md                         # Tài liệu hướng dẫn dự án
```

---

## 📜 Giấy Phép & Đóng Góp (GPL-3.0)

Dự án được phát hành theo giấy phép mã nguồn mở **GNU General Public License v3.0 (GPL-3.0)**.
Thiết kế giao diện tham khảo phong cách của [InukaAsith/TwinDesk](https://github.com/InukaAsith/TwinDesk).
Mọi đóng góp từ cộng đồng quản trị hệ thống đều được chào đón nồng nhiệt!
