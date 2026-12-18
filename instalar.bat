@echo off
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" goto semPython
%PY% -m venv .venv || goto erro
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller || goto erro
.venv\Scripts\python -m PyInstaller --noconsole --onefile --name RemoteForge app.py || goto erro
echo.
echo Pronto! O programa esta em: dist\RemoteForge.exe
start "" dist
pause
exit /b
:semPython
echo Python nao encontrado. Instala em python.org/downloads e marca "Add python.exe to PATH".
pause
exit /b
:erro
echo Falhou. Copia a mensagem de erro acima e envia-a.
pause
