@echo off
chcp 65001 >nul
title AeroStandart AI
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\baslat.ps1"
