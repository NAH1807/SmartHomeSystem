@echo off
setlocal
"%~dp0..\.studio-venv\Scripts\python.exe" -X utf8 -B "%~dp0generate_demo.py" %*
exit /b %ERRORLEVEL%
