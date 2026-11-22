<div align="center">
  <img src="passdesk_logo.png" alt="PassDesk Logo" width="160">
  <h1>PassDesk</h1>
  <p><b>Hệ Thống Quản Lý Hạ Tầng CNTT, Thiết Bị & Mật Khẩu Doanh Nghiệp Đa Khách Hàng (ITAM & MSP)</b></p>
  <p><i>KeePass KDBX v4 • Zero-Knowledge Envelope Encryption (Argon2id) • Liquid Glass macOS UI</i></p>

  <p>
    <a href="https://github.com/taitrim/passdesk/releases/latest"><img src="https://img.shields.io/github/v/release/taitrim/passdesk?logo=github&color=emerald&label=Release" alt="Latest Release"></a>
    <a href="https://github.com/taitrim/passdesk/actions"><img src="https://img.shields.io/github/actions/workflow/status/taitrim/passdesk/build-release.yml?logo=githubactions&logoColor=white&label=CI%2FCD" alt="Build Status"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-blue.svg" alt="License: GPL v3"></a>
    <a href="https://python.org"><img src="https://img.shields.io/badge/Python-3.11+-3776AB.svg?logo=python&logoColor=white" alt="Python 3.11+"></a>
    <a href="https://keepass.info"><img src="https://img.shields.io/badge/Storage-KeePass%20KDBX%20v4-brightgreen.svg" alt="Storage KDBX v4"></a>
    <a href="https://github.com/InukaAsith/TwinDesk"><img src="https://img.shields.io/badge/UI-Liquid%20Glass-0a84ff.svg" alt="UI Liquid Glass"></a>
  </p>
</div>

> **PassDesk** là phần mềm Desktop chuyên sâu dành cho Quản trị viên hệ thống (SysAdmin), Kỹ sư mạng/Hạ tầng, DevOps và các đơn vị cung cấp dịch vụ CNTT (MSP).
> PassDesk quản lý tập trung toàn diện tài khoản quản trị, thiết bị mạng, máy chủ vật lý & ảo hóa, cơ sở dữ liệu, VPN, key bản quyền phần mềm và chứng thư số SSL cho nhiều tổ chức/khách hàng trên **một file cơ sở dữ liệu mã hóa chuẩn KeePass KDBX v4 duy nhất** đặt tại ổ cứng cục bộ, USB hoặc thư mục chia sẻ mạng nội bộ (Windows SMB Share / NAS).

---

## ✨ Tính Năng Nổi Bật

### 1. 🖥️ Quản Trị Toàn Diện 8 Phân Nhóm Hạ Tầng CNTT Doanh Nghiệp
* 🌐 **Thiết Bị Mạng (Network)**: Firewall, Core Switch, Access Switch, Router, WiFi Gateway (`Management_IP`, `Port`, `Protocol`, `Enable_Secret`).
* 🖥️ **Máy Chủ & Ảo Hóa (Server)**: Dell/HP iDRAC, IPMI, VMware ESXi, vCenter, Proxmox, Hyper-V (`iDRAC_IP`, `Specs`, `OS`, `Service_Tag`).
* 👑 **Quản Trị Hệ Thống (Admin)**: Active Directory Domain Admin, Linux Root, AWS/Azure IAM (`Domain`, `Tenant_ID`, `MFA_Backup_Token`).
* 🗄️ **Cơ Sở Dữ Liệu (Database)**: Oracle 19c, MS SQL Server, PostgreSQL, MySQL, Redis (`Host_IP`, `Port`, `DB_Name`, `SID_Schema`).
* ☁️ **Dịch Vụ & Web App (WebApp)**: Portal HRM, ERP Core, CRM, Internal Wiki, Cloud Storage (`URL`, `SSO_Provider`, `Admin_Portal`).
* 🔑 **Key Bản Quyền Phần Mềm (License)**: Windows Server, SQL Server Core, VMware vSphere, Antivirus (`Product_Name`, `License_Key`, `Seats_Cores`, `PO_Number`).
* 📜 **Chứng Thư & Tên Miền (Certificate)**: SSL Wildcard, SAN Certs, DNS Registrar (`Domain`, `Issuer_CA`, `DNS_Provider`, `Auto_Renew`).
* 🔒 **Tài Khoản VPN (VPN Profiles)**: Fortinet SSL-VPN, WireGuard, OpenVPN, IPsec IKEv2 (`Server_Address`, `Tunnel_Type`, `Port`, `Keys`).

### 2. 🔐 Cơ Chế Xác Thực Zero-Knowledge Envelope Encryption
* **2 Chế độ đăng nhập linh hoạt**:
  * **Kỹ Thuật Viên (Staff)**: Đăng nhập bằng tài khoản cá nhân được cấp quyền. Khóa Master Key được bảo vệ bằng lớp mã hóa phong bì (Key Envelope: PBKDF2 + AES-256-GCM) giải mã trực tiếp trong RAM và zeroize ngay khi khóa.
  * **Master Key (Toàn Quyền)**: Mở trực tiếp CSDL bằng Master Password của file KDBX.
* **Mật mã học tiêu chuẩn cao**: Mật khẩu người dùng được băm bằng thuật toán **Argon2id** (đạt chuẩn NIST/OWASP, chống tấn công brute-force phần cứng GPU/ASIC).
* **Niêm phong chống can thiệp (Anti-Tamper Seal)**: File cấu hình được bảo vệ bằng chữ ký số HMAC-SHA256 kết hợp Windows DPAPI.

### 3. 📊 Nhập / Xuất Dữ Liệu Excel Thông Minh & Mã Hóa An Toàn
* **Nhập Excel / CSV linh hoạt**: Tự động nhận diện cấu trúc tệp thông tin hạ tầng đa cột, tự động map các cột Thiết bị, IP, Username, Password vào đúng danh mục.
* **Xuất Excel có mật khẩu bảo vệ (ECMA-376 Standard Encryption)**: Cho phép xuất báo cáo tổng thể hạ tầng cho khách hàng ra file Excel đẹp mắt, có thể đặt mật khẩu mở file bằng thuật toán AES-128/256 của Microsoft Excel để bàn giao an toàn.

### 4. 🗃️ Chuyển Đổi & Khởi Tạo CSDL KDBX Dễ Dàng
* Hỗ trợ chuyển đổi nhanh giữa nhiều file CSDL `.kdbx` khác nhau (trên máy tính, USB, ổ cứng ngoài hoặc mạng LAN SMB `\\SERVER\...`).
* Tích hợp hộp thoại chọn tệp trực quan của Windows (Native Windows File Dialog).
* Tính năng tự động sao lưu Snapshot tức thì chống thảm họa và Ransomware.

### 5. 🎨 Giao Diện Đồ Họa Liquid Glass Độc Bản
* Giao diện phong cách macOS 27 / Apple System Settings kế thừa triết lý thiết kế từ [TwinDesk](https://github.com/InukaAsith/TwinDesk).
* Tự động đồng bộ giao diện Dark Mode với thanh tiêu đề Windows (Windows DWM API).
* Khung hiển thị Card Bo Góc với specular lit rim, hỗ trợ sao chép mật khẩu 1-click có thông báo Toast phản hồi.

---

## 🔑 Tài Khoản Mẫu Khởi Tạo (Demo Accounts)

Khi lần đầu mở ứng dụng với file mẫu `vault/Enterprise_Password_Vault.kdbx`:

| Vai Trò | Tên Đăng Nhập | Mật Khẩu Mẫu | Phân Quyền |
| :--- | :--- | :--- | :--- |
| **Super Admin** | `admin` | `Admin@Company2026!` | Toàn quyền quản trị, thêm sửa xóa user, đổi Master Key |
| **Kỹ Thuật Viên** | `kythuat_ha_tang` | `Tech@2026!` | Vận hành hệ thống, xem & sao chép mật khẩu |
| **Kiểm Toán Viên** | `kiem_toan_vien` | `Audit@2026!` | Kiểm toán độc lập, chỉ xem thông số, ẩn hoàn toàn mật khẩu |
| **Master Key CSDL** | *(Mở trực tiếp)* | `Admin@Company2026!` | Khóa gốc AES-256 mở file KDBX |

> 💡 **Khuyến nghị**: Sau khi triển khai thực tế, Quản trị viên nên đổi Master Key và mật khẩu tài khoản trong mục **Cài Đặt Hệ Thống**.

---

## 🚀 Hướng Dẫn Khởi Chạy

### Yêu Cầu Môi Trường
* Hệ điều hành: **Windows 10 / Windows 11 (64-bit)**
* Python: **3.11+** (nếu chạy từ mã nguồn)
* Microsoft Edge WebView2 Runtime (đã tích hợp sẵn trên Windows 10/11)

### 1. Cài Đặt Thư Viện (Dành cho Developer)
```powershell
# Di chuyển vào thư mục dự án
cd "PASS_MGMT"

# Cài đặt các gói thư viện phụ thuộc
pip install -r requirements.txt
```

### 2. Khởi Chạy Ứng Dụng Desktop Native
```powershell
python run_desktop.py
```
*(Hoặc nhấp đúp vào file `CHAY_APP_DESKTOP.bat` hoặc `PassDesk.vbs`)*

### 3. Khởi Chạy Ở Chế Độ Web App (Dùng Qua Trình Duyệt Web / Mạng LAN)
```powershell
python -m uvicorn src.app:app --host 0.0.0.0 --port 8000
```
*(Hoặc nhấp đúp vào file `CHAY_WEB_APP.bat` rồi mở `http://localhost:8000`)*

---

## 📦 Đóng Gói Thành 1 File .EXE Duy Nhất (Single Standalone Executable)

Để đóng gói toàn bộ mã nguồn, giao diện và thư viện thành **1 file `PassDesk.exe` duy nhất** (có thể mang sang bất kỳ máy tính Windows nào chạy ngay mà không cần cài Python):

```powershell
python build_single_exe.py
```

File thực thi sau khi hoàn tất sẽ nằm tại:
`dist/PassDesk.exe`

---

## 📁 Cấu Trúc Thư Mục Dự Án

```
PASS_MGMT/
├── PassDesk.vbs                     # Script khởi động êm ái không hiện console
├── CHAY_APP_DESKTOP.bat             # Batch script khởi động PassDesk Desktop
├── CHAY_WEB_APP.bat                 # Batch script khởi chạy Web Server LAN
├── run_desktop.py                   # Điểm khởi chạy Native Desktop Window (PyWebView)
├── build_single_exe.py              # Script đóng gói 1 file PassDesk.exe duy nhất
├── build_portable.py                # Script đóng gói dạng thư mục portable
├── passdesk.ico                     # Icon ứng dụng chất lượng cao
├── requirements.txt                 # Danh mục thư viện Python
├── config/
│   ├── asset_schemas.json           # Schema định nghĩa các trường thuộc tính 8 nhóm IT
│   ├── users.json                   # Danh sách tài khoản nhân viên kèm niêm phong bảo mật
│   ├── security_settings.json       # Thiết lập thời gian khóa tự động & sao lưu
│   └── vault_config.json            # Cấu hình đường dẫn CSDL KDBX mặc định
├── src/
│   ├── app.py                       # Khởi tạo FastAPI application
│   ├── excel_manager.py             # Xử lý nhập & xuất Excel mã hóa mật khẩu
│   ├── core/                        # Nhân xử lý logic nghiệp vụ
│   │   ├── config.py                # Quản lý đường dẫn và tham số cấu hình
│   │   ├── security.py              # Mã hóa Argon2id, AES-GCM, PBKDF2, HMAC, DPAPI
│   │   └── vault_session.py         # Quản lý phiên làm việc KDBX trong RAM
│   ├── routers/                     # API Routers phân tách theo module
│   │   ├── auth.py                  # API Đăng nhập, mở khóa, xoay vòng mật khẩu
│   │   ├── clients.py               # API Quản lý khách hàng, xuất Excel
│   │   ├── entries.py               # API Thêm, sửa, xóa, tìm kiếm tài sản
│   │   ├── schemas.py               # API Quản lý mẫu trường thuộc tính hạ tầng
│   │   ├── system.py                # API Trạng thái hệ thống, dọn dẹp trùng lặp
│   │   ├── users.py                 # API Quản lý nhân viên & phân quyền RBAC
│   │   └── vault.py                 # API Đổi Master Key, Snapshot, Backup, Restore, Switch
│   ├── static/
│   │   ├── glass.css                # CSS hiệu ứng Liquid Glass
│   │   └── fix247_logo.png          # Logo thương hiệu ứng dụng
│   └── templates/
│       └── index.html               # Giao diện chính hoàn chỉnh (TailwindCSS + Alpine.js)
├── vault/
│   ├── Enterprise_Password_Vault.kdbx # Cơ sở dữ liệu mẫu KDBX v4 mã hóa AES-256
│   ├── blank_database.kdbx          # File phôi KDBX phục vụ khởi tạo nhanh
│   └── backups/                     # Thư mục chứa các bản sao lưu tự động (Snapshots)
└── scripts/
    ├── generate_vault_template.py   # Script sinh file CSDL KDBX mẫu với 8 nhóm IT
    ├── check_vault_health.py        # Công cụ quét mật khẩu yếu và bản quyền hết hạn
    ├── migrate_security_argon2.py   # Công cụ di chuyển hash mật khẩu sang Argon2id
    ├── generate_ico.py              # Công cụ tạo icon chuẩn Windows từ ảnh nguồn
    ├── generate_cool_logo.py        # Công cụ tạo logo thương hiệu
    └── setup_shared_folder.ps1      # PowerShell script tự động tạo SMB Share an toàn
```

---

## 🤝 Đóng Góp & Cộng Đồng (Community & Contributing)

Chúng tôi luôn hoan nghênh mọi sự đóng góp từ cộng đồng quản trị hệ thống và bảo mật!
* 📖 **Hướng Dẫn Đóng Góp**: Xem chi tiết tại [CONTRIBUTING.md](CONTRIBUTING.md).
* 🛡️ **Chính Sách Báo Lỗi Bảo Mật**: Xem tại [SECURITY.md](SECURITY.md).
* 📜 **Quy Tắc Ứng Xử**: Xem tại [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

---

## 📜 Bản Quyền & Giấy Phép (License)

Dự án được phân phối theo giấy phép mã nguồn mở **GNU General Public License v3.0 (GPL-3.0)**.
Thiết kế giao diện kế thừa và phát triển từ phong cách Liquid Glass của [TwinDesk](https://github.com/InukaAsith/TwinDesk).
Mọi đóng góp (Pull Requests, Bug Reports, Feature Suggestions) từ cộng đồng đều được hoan nghênh!
