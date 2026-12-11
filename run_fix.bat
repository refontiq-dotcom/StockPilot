@echo off
setlocal
echo ==========================================
echo EXECUTION EN TANT QU'ADMINISTRATEUR
echo ==========================================
echo.
echo VERIFICATION DES PRIVILEGES ADMIN...
net session >nul 2>&1
if %errorLevel% == 0 (
    echo [OK] Privileges administrateur detects
) else (
    echo [ERREUR] Ce script doit etre lance en tant qu'administrateur!
    echo Faites clic droit sur ce fichier -> Exécuter en tant qu'administrateur
    pause
    exit /b 1
)

echo.
echo ==========================================
echo ETAPE 1: ExecutionPolicy + Script PowerShell
echo ==========================================
powershell -NoProfile -ExecutionPolicy Bypass -Command "Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force; Get-Content 'G:\Projets\StockPilot\Fix_WSL_Docker.ps1' | Out-String -Width 4000 | Invoke-Expression"
echo.
echo ==========================================
echo FIN DU SCRIPT
echo ==========================================
pause