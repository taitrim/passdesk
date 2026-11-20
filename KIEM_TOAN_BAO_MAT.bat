@echo off
chcp 65001 > nul
title Báo Cáo Kiểm Toán Mật Khẩu Yếu & Bản Quyền Hết Hạn
cd /d "%~dp0"
python scripts\check_vault_health.py --vault vault\Enterprise_Password_Vault.kdbx --days 30
echo.
pause
