# Hướng Dẫn Sử Dụng Dành Cho Nhân Viên IT (User Guide)
## Quản Lý Mật Khẩu, Thiết Bị & Bản Quyền Bằng KeePassXC

Tài liệu này hướng dẫn chi tiết từng bước cho nhân viên phòng CNTT để kết nối, tra cứu, cập nhật mật khẩu khách hàng và kiểm tra các cảnh báo bảo mật.

---

### Bước 1: Cài Đặt KeePassXC Trên Máy Trạm

KeePassXC là phần mềm mã nguồn mở chuẩn doanh nghiệp, hoàn toàn miễn phí và không có quảng cáo.

*   **Cách 1 (Nhanh nhất qua lệnh PowerShell Windows)**:
    ```powershell
    winget install KeePassXCTeam.KeePassXC
    ```
*   **Cách 2 (Tải file cài đặt)**:
    - Truy cập trang chủ chính thức: [https://keepassxc.org/download/](https://keepassxc.org/download/)
    - Tải bản **Windows Installer (64-bit)** hoặc **Portable** (không cần cài đặt).

---

### Bước 2: Áp Dụng Cấu Hình Đồng Bộ Đa Người Dùng

Để đảm bảo máy trạm của bạn tự động cập nhật khi có đồng nghiệp khác thêm hoặc sửa mật khẩu, hãy sao chép file cấu hình tối ưu sẵn có:

1. Tắt phần mềm KeePassXC nếu đang mở.
2. Mở thư mục cấu hình trên Windows:
   - Nhấn tổ hợp phím `Windows + R` $\rightarrow$ Nhập `%APPDATA%\KeePassXC` $\rightarrow$ Nhấn `Enter`.
3. Sao chép file [config/keepassxc.ini](file:///d:/AI%20SOFT/PASS_MGMT/config/keepassxc.ini) vào thư mục này.

> [!TIP] Tác dụng của cấu hình này:
> - Tự động tải lại file khi có thay đổi trên máy chủ mạng (`AutoReloadOnChange = true`).
> - Tự động xóa clipboard sau 30 giây khi bạn vừa Copy mật khẩu để chống virus đọc trộm.
> - Bật tính năng cảnh báo mật khẩu yếu và cảnh báo hết hạn màu đỏ nổi bật.

---

### Bước 3: Mở Kho Mật Khẩu Trên Ổ Đĩa Chia Sẻ

1. Khởi động phần mềm **KeePassXC**.
2. Chọn menu **Database** $\rightarrow$ **Open Database...** (hoặc phím tắt `Ctrl + O`).
3. Dán đường dẫn thư mục chia sẻ trên máy chủ vào thanh địa chỉ:
   ```
   \\SERVER\PasswordVault$\Enterprise_Password_Vault.kdbx
   ```
   *(Hoặc đường dẫn file cục bộ khi thử nghiệm: `d:\AI SOFT\PASS_MGMT\vault\Enterprise_Password_Vault.kdbx`)*
4. Nhập **Master Password**:
   - Mật khẩu mặc định khởi tạo: `Admin@Company2026!` *(Hãy đổi lại sau khi triển khai)*
5. Nhấn **OK** để đăng nhập.

---

### Bước 4: Cấu Trúc Dữ Liệu & Hướng Dẫn Thao Tác Thường Ngày

Giao diện bên trái sẽ hiển thị cấu trúc phân cấp trực quan theo từng khách hàng:

```
📁 Enterprise Password Vault
├── 📂 00_TEMPLATES_MAU_NHAP_LIEU      <-- Chứa mẫu chuẩn
├── 📂 KhachHang_TapDoan_HoaBinh       <-- Khách hàng A
│   ├── 📁 01_Thiet_Bi_Ha_Tang         <-- Firewall, Core Switch, iDRAC
│   ├── 📁 02_Tai_Khoan_Quan_Tri       <-- Domain Admin, Root Linux, O365
│   ├── 📁 03_Tai_Khoan_Dich_Vu_Web    <-- Portal HRM, ERP, VPN
│   └── 📁 04_Key_Ban_Quyen_Va_Chung_Thu <-- Windows Server CAL, SSL Cert
├── 📂 KhachHang_CongTy_SongDa         <-- Khách hàng B
└── 📂 03_Noi_Bo_Phong_CNTT            <-- Hạ tầng nội bộ IT
```

#### 1. Tra cứu mật khẩu nhanh:
- Nhấn tổ hợp phím `Ctrl + F` để mở thanh tìm kiếm.
- Có thể tìm theo: Tên khách hàng, Địa chỉ IP thiết bị (ví dụ `192.168.10.1`), Tên miền, hoặc Loại thiết bị (`FortiGate`, `Cisco`).
- Nhấp đúp vào cột **Username** để copy tên đăng nhập.
- Nhấp đúp vào cột **Password** (hoặc nhấn `Ctrl + C`) để copy mật khẩu. Mật khẩu sẽ tự động biến mất khỏi clipboard sau 30 giây.

#### 2. Thêm thiết bị mới cho khách hàng:
1. Nhấp chuột vào nhóm `01_Thiet_Bi_Ha_Tang` của khách hàng đó.
2. Nhấn nút **Add New Entry** (hoặc `Ctrl + N`).
3. Điền các trường cơ bản:
   - **Title**: Tên thiết bị (ví dụ: `Switch Access Tang 2 - Aruba 2930F`).
   - **Username**: Tài khoản quản trị thiết bị.
   - **Password**: Mật khẩu (Có thể nhấn biểu tượng xúc xắc để tạo mật khẩu ngẫu nhiên độ dài 16-24 ký tự).
   - **URL**: Địa chỉ web quản trị (ví dụ: `https://192.168.10.15`).
4. Chuyển sang tab **Advanced (Nâng cao)** $\rightarrow$ Bấm **Add** để thêm các thuộc tính mở rộng:
   - Thêm `IP_Address`: `192.168.10.15`
   - Thêm `Management_Port`: `443`
   - Thêm `Rack_Location`: `Tủ Tầng 2 - U05`
5. Nhấn **OK** $\rightarrow$ Nhấn `Ctrl + S` để lưu vào file máy chủ.

#### 3. Quản lý Key bản quyền & Thiết lập ngày hết hạn:
1. Vào nhóm `04_Key_Ban_Quyen_Va_Chung_Thu`.
2. Tạo Entry mới cho bản quyền phần mềm hoặc chứng thư SSL.
3. Trong ô **Password**: Để `N/A`.
4. Trong tab **Advanced**: Thêm trường `License_Key` (tích chọn *Protect* để che key).
5. **Thiết lập cảnh báo hết hạn**:
   - Ở góc dưới bên trái của cửa sổ Entry, tích chọn ô **Expires**.
   - Chọn ngày hết hạn theo hóa đơn hoặc chứng chỉ.
   - Nhấn **OK**. Khi gần đến ngày này, phần mềm sẽ hiển thị biểu tượng đồng hồ cát cảnh báo.

---

### Bước 5: Xem Báo Cáo Cảnh Báo Mật Khẩu Yếu & Hết Hạn

KeePassXC có công cụ phân tích an toàn thông tin tích hợp rất mạnh mẽ:

1. Trên thanh menu trên cùng, chọn **Database** $\rightarrow$ **Database Reports**.
2. **Tab 1 - Expired Entries (Mục đã hết hạn)**:
   - Danh sách toàn bộ bản quyền, chứng chỉ SSL và mật khẩu đã quá hạn sử dụng.
   - Các mục sắp hết hạn sẽ được đánh dấu để bạn chủ động liên hệ nhà cung cấp gia hạn trước cho khách hàng.
3. **Tab 2 - Password Health (Độ mạnh mật khẩu)**:
   - Đánh giá điểm Entropy của từng mật khẩu trong toàn bộ kho dữ liệu.
   - Cảnh báo rõ ràng các mục:
     - 🔴 **Weak Passwords**: Mật khẩu quá ngắn, dễ đoán, mật khẩu mặc định của thiết bị (như `admin`, `123456`, `cisco`).
     - 🟡 **Reused Passwords**: Mật khẩu bị dùng chung cho nhiều hệ thống/khách hàng khác nhau (nguy cơ khi 1 hệ thống bị lộ sẽ kéo theo các hệ thống khác).

---

### Bước 6: Xử Lý Trường Hợp Đồng Nghiệp Sửa Cùng Lúc

Nếu bạn và một đồng nghiệp cùng bấm Lưu file vào cùng một thời điểm:
- Màn hình sẽ xuất hiện thông báo: *"The database file has been modified on disk"*.
- **Hành động cần làm**: Chọn nút **Merge changes into current database (Ghép dữ liệu)**.
- Phần mềm sẽ tự động kết hợp cả hai bản sửa đổi mà không làm mất thông tin của bất kỳ ai.
