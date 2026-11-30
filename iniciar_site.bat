@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  Agenda de Reunioes - versao web
echo ============================================================
echo.
echo Iniciando o servidor...
echo Quando aparecer o endereco, abra no navegador:
echo     http://localhost:5000
echo.
echo Para encerrar, feche esta janela ou aperte Ctrl+C.
echo.
start "" http://localhost:5000
python site\app.py
pause
