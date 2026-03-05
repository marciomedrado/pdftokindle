@echo off
title PDFtoKindle - Conversor PDF para EPUB
color 0A

echo ============================================
echo    PDFtoKindle - Conversor PDF para EPUB
echo ============================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado!
    echo Instale Python 3.9+ em https://python.org
    echo.
    pause
    exit /b 1
)

:: Check if venv exists
if not exist "venv" (
    echo [*] Criando ambiente virtual...
    python -m venv venv
    echo [OK] Ambiente virtual criado.
    echo.
)

:: Activate venv
echo [*] Ativando ambiente virtual...
call venv\Scripts\activate.bat

:: Install dependencies if needed
if not exist "venv\Lib\site-packages\flask" (
    echo [*] Instalando dependencias...
    pip install -r requirements.txt
    echo [OK] Dependencias instaladas.
    echo.
)

:: Create directories
if not exist "uploads" mkdir uploads
if not exist "output" mkdir output

echo.
echo [*] Iniciando servidor...
echo [*] Acesse: http://localhost:5000
echo [*] SuperAdmin: marciomedrado@gmail.com
echo [*] Pressione Ctrl+C para parar
echo.
echo ============================================

:: Start the application
python app.py

pause
