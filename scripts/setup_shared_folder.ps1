# ==============================================================================
# PowerShell Script: Cấu hình Shared Folder & Phân Quyền NTFS Cho Password Vault
# Dành cho Quản trị viên hệ thống (Chạy với quyền Administrator trên Server)
# ==============================================================================

[CmdletBinding()]
param(
    [string]$VaultLocalPath = "C:\CompanyPasswordVault",
    [string]$ShareName = "PasswordVault$",
    [string]$ITGroupName = "IT_Department"  # Thay bằng tên Security Group nội bộ của bạn
)

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  KHỞI TẠO THƯ MỤC CHIA SẺ & THIẾT LẬP PHÂN QUYỀN NTFS CHO VAULT" -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

# 1. Tạo thư mục vật lý nếu chưa có
if (-not (Test-Path $VaultLocalPath)) {
    Write-Host "[*] Đang tạo thư mục: $VaultLocalPath" -ForegroundColor Yellow
    New-Item -ItemType Directory -Path $VaultLocalPath -Force | Out-Null
} else {
    Write-Host "[*] Thư mục $VaultLocalPath đã tồn tại." -ForegroundColor Green
}

# 2. Tạo Windows SMB Share (Có dấu $ để ẩn khỏi Network Neighborhood)
$ExistingShare = Get-SmbShare -Name $ShareName -ErrorAction SilentlyContinue
if ($null -eq $ExistingShare) {
    Write-Host "[*] Đang tạo SMB Share: $ShareName (Hidden Share)" -ForegroundColor Yellow
    New-SmbShare -Name $ShareName -Path $VaultLocalPath -FullAccess "Administrators" -ChangeAccess "Authenticated Users" | Out-Null
    Write-Host "[OK] Đã tạo Share thành công: \\$($env:COMPUTERNAME)\$ShareName" -ForegroundColor Green
} else {
    Write-Host "[*] Share $ShareName đã tồn tại." -ForegroundColor Green
}

# 3. Cấu hình phân quyền NTFS nghiêm ngặt (Strict Access Control)
Write-Host "[*] Đang thiết lập bảo mật NTFS Access Control List (ACL)..." -ForegroundColor Yellow

$Acl = Get-Acl -Path $VaultLocalPath
# Chặn kế thừa quyền từ ổ đĩa gốc (Disable Inheritance & copy existing rules)
$Acl.SetAccessRuleProtection($true, $false)

# Xóa bỏ các quyền cũ nguy hiểm
$Acl.Access | ForEach-Object { $Acl.RemoveAccessRule($_) } | Out-Null

# Quyền 1: Administrators / SYSTEM -> Full Control
$AdminRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
    "BUILTIN\Administrators",
    "FullControl",
    "ContainerInherit,ObjectInherit",
    "None",
    "Allow"
)
$SystemRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
    "NT AUTHORITY\SYSTEM",
    "FullControl",
    "ContainerInherit,ObjectInherit",
    "None",
    "Allow"
)
$Acl.AddAccessRule($AdminRule)
$Acl.AddAccessRule($SystemRule)

# Quyền 2: Nhóm IT Staff (hoặc User cụ thể) -> Quyền Modify (Đọc + Ghi)
# Nếu nhóm $ITGroupName không tồn tại, cấp quyền cho Domain Users hoặc Authenticated Users
try {
    $ITRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
        $ITGroupName,
        "Modify",
        "ContainerInherit,ObjectInherit",
        "None",
        "Allow"
    )
    $Acl.AddAccessRule($ITRule)
    Write-Host "[OK] Đã gán quyền Modify cho nhóm: $ITGroupName" -ForegroundColor Green
} catch {
    Write-Warning "Không tìm thấy group '$ITGroupName'. Đang gán tạm quyền cho 'Authenticated Users' (Cần đổi lại sau)."
    $AuthUsersRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
        "NT AUTHORITY\Authenticated Users",
        "Modify",
        "ContainerInherit,ObjectInherit",
        "None",
        "Allow"
    )
    $Acl.AddAccessRule($AuthUsersRule)
}

# Áp dụng quyền
Set-Acl -Path $VaultLocalPath -AclObject $Acl
Write-Host "[OK] Đã khóa chặt quyền NTFS cho thư mục Vault." -ForegroundColor Green

# 4. Hướng dẫn copy file
Write-Host "`n[HOÀN TẤT BƯỚC THIẾT LẬP SERVER]" -ForegroundColor Cyan
Write-Host "Bây giờ bạn hãy copy file 'Enterprise_Password_Vault.kdbx' vào: $VaultLocalPath"
Write-Host "Đường dẫn mạng để nhân viên mở từ máy trạm:" -ForegroundColor Yellow
Write-Host "  \\$($env:COMPUTERNAME)\$ShareName\Enterprise_Password_Vault.kdbx`n" -ForegroundColor White
