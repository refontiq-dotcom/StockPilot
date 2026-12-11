@echo off
echo ==========================================
echo ETAPE 1: Edition et etat de l'image
echo ==========================================
powershell -Command "Get-ComputerInfo | Select-Object WindowsProductName, WindowsEditionId, OsBuildNumber | Format-List"
echo.
echo --- DISM CheckHealth ---
DISM /Online /Cleanup-Image /CheckHealth
echo.
echo ==========================================
echo ETAPE 2: 40 dernieres lignes du journal DISM
echo ==========================================
powershell -Command "Get-Content C:\WINDOWS\Logs\DISM\dism.log -Tail 40"
echo.
echo ==========================================
echo ETAPE 3: Verification des bloqueurs
echo ==========================================
echo --- Registre DeviceGuard ---
reg query "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard"
echo.
echo --- Registre WindowsUpdate Policies ---
reg query "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
echo.
echo --- Services ---
sc query vmcompute
sc query hvhost
echo.
echo ==========================================
echo ETAPE 4: Recherche sources Windows
echo ==========================================
echo --- Recherche install.wim ---
dir C:\install.wim /s /b 2>nul
dir D:\install.wim /s /b 2>nul
echo --- Recherche install.esd ---
dir C:\install.esd /s /b 2>nul
dir D:\install.esd /s /b 2>nul
echo.
echo --- Fichiers cab dans WinSxS ---
dir C:\Windows\WinSxS\*VirtualMachinePlatform* /s /b 2>nul
dir C:\Windows\WinSxS\*HypervisorPlatform* /s /b 2>nul
echo.
echo ==========================================
echo ETAPE 5: Etat actuel VirtualMachinePlatform
echo ==========================================
powershell -Command "Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List"
echo.
echo ==========================================
echo ETAPE 6: Activation VirtualMachinePlatform
echo ==========================================
Dism /online /enable-feature /featurename:VirtualMachinePlatform /All /norestart
echo.
echo ==========================================
echo ETAPE 7: Etat apres activation
echo ==========================================
powershell -Command "Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List"
echo.
echo --- WSL Status ---
wsl --status
echo.
pause