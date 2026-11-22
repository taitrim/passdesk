@echo off
chcp 65001 > nul
title Khởi Động PassDesk
cd /d "%~dp0"
if exist "PassDesk.exe" (
    start "" "PassDesk.exe"
) else (
    start "" pythonw.exe run_desktop.py
)
