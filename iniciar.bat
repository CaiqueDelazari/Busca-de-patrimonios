@echo off
setlocal
cd /d "%~dp0"
title InventarTI Web - Inicializador

echo ==========================================
echo       Iniciando InventarTI Web
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/5] Criando ambiente virtual...
    py -m venv .venv 2>nul
    if errorlevel 1 (
        python -m venv .venv
        if errorlevel 1 (
            echo ERRO: Nao foi possivel criar o ambiente virtual.
            pause
            exit /b 1
        )
    )
) else (
    echo [1/5] Ambiente virtual ja existe.
)

echo [2/5] Atualizando pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul

echo [3/5] Instalando dependencias...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERRO: Falha ao instalar dependencias.
    pause
    exit /b 1
)

if not exist ".env" (
    echo [4/5] Criando .env a partir do modelo...
    copy /y ".env.example" ".env" >nul
    echo ATENCAO: Configure o arquivo .env com seu PostgreSQL antes do login.
) else (
    echo [4/5] Arquivo .env ja existe.
)

echo [5/5] Abrindo sistema web...
echo.
start "" "http://127.0.0.1:5000"
".venv\Scripts\python.exe" "web_app.py"

echo.
echo Sistema encerrado.
pause
