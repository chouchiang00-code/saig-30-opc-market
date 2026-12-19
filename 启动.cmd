@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "01_项目源码\启动店铺.cmd" %*
exit /b %ERRORLEVEL%
