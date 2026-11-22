@echo off
chcp 65001 > nul
title Mở Kho Mật Khẩu Bằng KeeWeb Desktop
cd /d "%~dp0"
start "" "%~dp0tools\KeeWeb\KeeWeb.exe" "%~dp0vault\Enterprise_Password_Vault.kdbx"
