@echo off
chcp 65001 > nul
title PassEnterprise - Máy Chủ Quản Lý Mật Khẩu (Web Dashboard)
echo ==============================================================================
echo     HỆ THỐNG QUẢN LÝ MẬT KHẨU & TÀI SẢN CNTT DOANH NGHIỆP (WEB DASHBOARD)
echo ==============================================================================
echo.
echo [*] Mật khẩu Master mặc định:  Admin@Company2026!
echo [*] Đang khởi động Web App tại: http://localhost:8000
echo [*] Các nhân viên trong mạng LAN có thể truy cập qua: http://[IP_MAY_CHU]:8000
echo.

cd /d "%~dp0"

REM Mở trình duyệt web sau 2 giây
start "" cmd /c "timeout /t 2 > nul && start http://localhost:8000"

REM Khởi chạy Web Server bằng Uvicorn
python -m uvicorn src.app:app --host 0.0.0.0 --port 8000
pause
