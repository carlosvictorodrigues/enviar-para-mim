@echo off
setlocal
cd /d "%~dp0"
echo Enviar para mim
echo.
echo Escolha uma pasta privada do Google Drive para compartilhar o historico.
echo Para usar somente o armazenamento local na primeira instalacao, cancele a selecao.
if exist "%~dp0Preparar.ps1" (
    powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Preparar.ps1" -Instalar
) else (
    powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Instalar.ps1" -EscolherDrive
)
if errorlevel 1 pause
endlocal
