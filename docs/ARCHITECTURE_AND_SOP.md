# Kiến Trúc Hệ Thống & Quy Trình Vận Hành Chuẩn (Architecture & SOP)
## Hệ Thống Quản Lý Mật Khẩu Doanh Nghiệp (Multi-Client Enterprise Password Vault)

---

### 1. Tổng Quan Kiến Trúc (Architecture Overview)

Hệ thống được thiết kế theo mô hình **Client-Side Encryption với Shared Network Storage**. 
Toàn bộ dữ liệu được lưu trữ trong một tập tin duy nhất định dạng chuẩn công nghiệp **KeePass KDBX v4** (`.kdbx`), được đặt trên ổ đĩa mạng chia sẻ (SMB Share) của Windows Server hoặc NAS nội bộ.

```mermaid
flowchart TD
    subgraph Server["Windows Server / NAS Nội Bộ"]
        Share["Folder Ẩn: \\SERVER\\PasswordVault$"]
        KDBX[("File Mã Hóa Tập Trung\nEnterprise_Password_Vault.kdbx\n(AES-256 / Argon2id)")]
        VSS["Volume Shadow Copy / Daily Backup"]
        Share --> KDBX
        KDBX -.-> VSS
    end

    subgraph Clients["Các Máy Trạm Nhân Viên IT"]
        IT1["Nhân viên IT 1\n(KeePassXC Client)"]
        IT2["Nhân viên IT 2\n(KeePassXC Client)"]
        IT3["Quản trị viên Trưởng\n(KeePassXC / Python Auditor)"]
    end

    IT1 -- "Mở qua SMB (Đọc / Ghi)" --> KDBX
    IT2 -- "Mở qua SMB (Đọc / Ghi)" --> KDBX
    IT3 -- "Mở qua SMB (Đọc / Ghi)" --> KDBX
```

#### Các Đặc Tính Kỹ Thuật Chính:
1. **Mã Hóa Zero-Knowledge**: Dữ liệu chỉ được giải mã trên RAM của máy trạm người dùng. Server lưu file chỉ thấy khối nhị phân mã hóa an toàn bằng **AES-256** kết hợp thuật toán biến đổi khóa **Argon2id** (chống brute-force GPU).
2. **Cấu Trúc Đa Khách Hàng (Multi-Client Hierarchy)**: Phân tách rõ ràng giữa các khách hàng, mỗi khách hàng có các nhóm con:
   - `01_Thiet_Bi_Ha_Tang`: Router, Firewall, Core Switch, Card iLO/iDRAC, Máy chủ vật lý.
   - `02_Tai_Khoan_Quan_Tri`: Domain Admin Active Directory, Root Linux, SQL Admin, M365/Google Admin.
   - `03_Tai_Khoan_Dich_Vu_Web`: Cổng thông tin nội bộ, ERP, CRM, Email Gateway.
   - `04_Key_Ban_Quyen_Va_Chung_Thu`: Bản quyền phần mềm, License Key, Chứng thư số SSL, Domain.
3. **Phân Quyền Lưu Trữ (NTFS Security ACLs)**:
   - Chỉ các tài khoản thuộc nhóm bảo mật `IT_Department` mới có quyền truy cập vào đường dẫn mạng.
   - Chặn quyền Delete trên cấp thư mục để ngăn ngừa rủi ro nhân viên vô tình xóa file vault.

---

### 2. Cơ Chế Xử Lý Xung Đột Đồng Thời (Concurrency & Conflict Resolution)

Một trong những thách thức lớn nhất khi dùng chung 1 file trên mạng là **Nhiều nhân viên cùng mở và sửa dữ liệu đồng thời**. Hệ thống giải quyết bằng các cơ chế sau:

#### A. Nhận Diện Thực Thể Độc Lập Bằng UUID
Mỗi Khách hàng, Thư mục và Bản ghi mật khẩu (Entry) trong file KDBX đều được gắn một mã định danh ngẫu nhiên bất biến **UUID v4 (128-bit)**. 
- Khi Nhân viên A sửa mật khẩu của *Khách hàng 1*, và Nhân viên B thêm thiết bị mới cho *Khách hàng 2*, hai hành động này tác động lên 2 UUID hoàn toàn khác nhau.

#### B. Cơ Chế Tự Động Nạp Lại (Auto-Reload on Change)
Trong file cấu hình [keepassxc.ini](file:///d:/AI%20SOFT/PASS_MGMT/config/keepassxc.ini), tham số sau được kích hoạt:
```ini
AutoReloadOnChange=true
AutoSaveOnModify=true
BackupBeforeSave=true
```
- Khi Nhân viên A lưu file lên server: File `Enterprise_Password_Vault.kdbx` thay đổi timestamp trên đĩa.
- Client KeePassXC của Nhân viên B ngay lập tức phát hiện file đã thay đổi, tự động đọc các thay đổi mới nhất vào bộ nhớ mà không làm gián đoạn công việc của Nhân viên B.

#### C. Xử Lý Khi Hai Người Cùng Sửa Đồng Thời
1. **Trường hợp sửa 2 mục khác nhau**: KeePassXC tự động ghép (Merge) dữ liệu vào file trung tâm một cách an toàn.
2. **Trường hợp cùng sửa đúng 1 mục (Field Collision)**:
   - KeePassXC sẽ hiển thị hộp thoại cảnh báo: *"File trên đĩa đã bị thay đổi bởi người khác kể từ lần cuối bạn tải"*.
   - Người dùng được chọn:
     - **Merge (Ghép tự động)**: Giữ lại bản ghi có timestamp mới nhất, đồng thời lưu phiên bản cũ vào tab **History (Lịch sử)** của Entry đó. **Không bao giờ bị mất dữ liệu**.
     - **Save to different file**: Lưu tạm bản của mình ra máy cục bộ để đối chiếu sau.

---

### 3. Quy Trình Vận Hành Chuẩn (Standard Operating Procedure - SOP)

#### SOP 1: Tạo Khách Hàng Mới
1. Mở KeePassXC, đăng nhập vào Vault.
2. Tìm đến thư mục `00_TEMPLATES_MAU_NHAP_LIEU`.
3. Nhấp chuột phải vào `00_TEMPLATES...` $\rightarrow$ Chọn **Clone Group (Nhân bản nhóm)**.
4. Đổi tên nhóm vừa nhân bản thành tên khách hàng mới (ví dụ: `KhachHang_03_TapDoanSunGroup`).
5. Vào các nhóm con (`01_Thiet_Bi`, `02_Tai_Khoan_Quan_Tri`,...) để điền thông tin chi tiết.

#### SOP 2: Nhập Key Bản Quyền & Kích Hoạt Cảnh Báo Hết Hạn
1. Tạo một Entry mới trong mục `04_Key_Ban_Quyen_Va_Chung_Thu`.
2. Điền thông tin:
   - **Title**: Tên bản quyền (ví dụ: `VMware vSphere 8 Standard - 16 CPUs`).
   - **Username**: Tên đối tác / Email đăng ký bản quyền.
   - **Password**: Để `N/A`.
   - **Custom Properties**: Thêm trường `License_Key` (tích chọn bảo vệ để che ký tự).
3. **Kích hoạt cảnh báo hết hạn**:
   - Tích chọn ô **Expires (Hết hạn)**.
   - Chọn ngày hết hạn theo hợp đồng mua bán.
   - Khi còn dưới 30 ngày, hệ thống sẽ tự động đổi màu biểu tượng sang màu đỏ/vàng cảnh báo.

#### SOP 3: Kiểm Toán Định Kỳ Hàng Tuần (Password & License Audit)
Mỗi tuần, Quản trị viên IT thực hiện 1 trong 2 cách sau:
- **Cách 1 (Trực quan trong KeePassXC)**: Vào menu **Database** $\rightarrow$ **Database Reports** $\rightarrow$ Xem tab:
  - *Expired Entries*: Xem bản quyền và mật khẩu đã quá hạn.
  - *Password Health*: Xem các tài khoản có mật khẩu yếu (Entropy < 50 bits) hoặc bị dùng trùng lặp.
- **Cách 2 (Tự động bằng Python)**: Chạy script kiểm toán:
  ```powershell
  python scripts/check_vault_health.py --days 30
  ```

#### SOP 4: Quy Trình Xử Lý Khi Có Nhân Viên Nghỉ Việc (Offboarding)
Do toàn bộ đội ngũ sử dụng chung file qua mạng:
1. **Thu hồi quyền truy cập mạng**: Xóa tài khoản Windows/Active Directory của nhân viên nghỉ việc khỏi Security Group `IT_Department`. Ngay lập tức người này không còn khả năng đọc file qua SMB.
2. **Đổi Master Password của Vault**:
   - Trưởng phòng IT mở KeePassXC $\rightarrow$ Menu **Database** $\rightarrow$ **Change Master Key**.
   - Nhập Master Password mới phức tạp và an toàn.
   - Bàn giao Master Password mới cho các nhân viên đang làm việc qua kênh bảo mật nội bộ.
3. **Đổi các mật khẩu quan trọng nhất (High-value targets)**: Ưu tiên đổi mật khẩu các tài khoản quản trị Domain Admin, Root Firewall của các khách hàng trọng yếu mà nhân viên đó từng nắm giữ.

---

### 4. Chiến Lược Sao Lưu & Dự Phòng (Backup Strategy)

> [!IMPORTANT] Quy tắc 3-2-1 để bảo vệ dữ liệu mật khẩu:
> 1. **Bật Volume Shadow Copy (VSS) trên Server**: Giúp khôi phục trạng thái file tại các mốc thời gian 7:00 sáng và 12:00 trưa mỗi ngày.
> 2. **Lưu trữ lịch sử tự động của KeePassXC**: Bản thân KeePassXC giữ lại tối đa 100 lần thay đổi gần nhất cho từng record trong tab *History*.
> 3. **Tự động sao lưu sang vị trí độc lập**: Cấu hình Windows Task Scheduler chạy script copy file `.kdbx` sang máy chủ backup hoặc lưu trữ lạnh mỗi đêm lúc 23:00.
