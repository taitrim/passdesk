@echo off
chcp 65001 > nul
title Kho Quản Lý Mật Khẩu Doanh Nghiệp (KeePassXC Portable)
echo ==============================================================================
echo     HỆ THỐNG QUẢN LÝ MẬT KHẨU & TÀI SẢN CNTT DOANH NGHIỆP (PORTABLE)
echo ==============================================================================
echo.
echo [*] Mật khẩu Master mặc định:  Admin@Company2026!
echo [*] Đang mở ứng dụng KeePassXC Portable và nạp kho dữ liệu...
echo.

cd /d "%~dp0"
start "" "%~dp0tools\KeePassXC\KeePassXC.exe" "%~dp0vault\Enterprise_Password_Vault.kdbx"

echo [OK] Đã mở giao diện KeePassXC! Bạn hãy nhập Master Password để truy cập.
timeout /t 5 > nul
