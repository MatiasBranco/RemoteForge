@echo off
cd /d "%~dp0"
py -m venv .venv || goto erro
.venv\Scripts\pip install -r requirements.txt pyinstaller || goto erro
.venv\Scripts\pyinstaller --noconsole --onefile --name RemoteForge app.py || goto erro
echo Pronto: dist\RemoteForge.exe
pause
exit /b
:erro
echo Falhou. Confirma que tens o Python instalado.
pause
