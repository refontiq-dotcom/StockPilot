@echo off
setlocal EnableDelayedExpansion

:: =============================================================================
:: REPARER_WSL_DOCKER.bat
:: Diagnostic et reparation automatique pour Docker Desktop + WSL2 sur Windows 11
:: Basé sur Microsoft Learn (erreur 0x800f0912 / CBS_E_SOURCE_MISSING)
:: =============================================================================

title REPARATION WSL2 + DOCKER DESKTOP - Administrateur requis
color 0F

echo.
echo ============================================================================
echo   REPARATION WSL2 + DOCKER DESKTOP - Windows 11
echo   Reference: Microsoft Learn dotnet-framework-35-installation-error
echo ============================================================================
echo.

:: VERIFICATION DES PRIVILEGES ADMINISTRATEUR
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERREUR] Ce script doit etre execute en tant qu'Administrateur.
    echo.
    echo PROCEDURE :
    echo 1. Fermez cette fenetre.
    echo 2. Faites un clic-droit sur ce fichier : REPARER_WSL_DOCKER.bat
    echo 3. Choisissez "Executer en tant qu'administrateur"
    echo.
    pause
    exit /b 1
)

echo [OK] Privileges Administrateur confirmes.
echo.

:: =============================================================================
:: ETAPE 1 : Edition et etat de l'image Windows
:: =============================================================================
echo ============================================================================
echo ETAPE 1 : Edition et etat de l'image Windows
echo ============================================================================
powershell -NoProfile -Command "Get-ComputerInfo | Select-Object WindowsProductName, WindowsEditionId, OsBuildNumber | Format-List"
echo.
echo --- DISM CheckHealth ---
DISM /Online /Cleanup-Image /CheckHealth
echo.

:: =============================================================================
:: ETAPE 2 : Verification des bloqueurs (registre)
:: =============================================================================
echo ============================================================================
echo ETAPE 2 : Verification des bloqueurs de strategie
echo ============================================================================

echo --- Registre DeviceGuard ---
reg query "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" 2>nul
if %errorLevel% neq 0 (
    echo (Aucune cle DeviceGuard trouvee - normal)
)
echo.

echo --- Registre WindowsUpdate Policies (UseWUServer) ---
reg query "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate" 2>nul
if %errorLevel% neq 0 (
    echo (Aucune strategie WindowsUpdate trouvee - normal)
) else (
    echo ATTENTION: Strategie WindowsUpdate detectee. Verifiez si UseWUServer = 1.
)
echo.

echo --- Services vmcompute / hvhost ---
sc query vmcompute 2>nul | findstr /C:"STATE" /C:"NOM"
sc query hvhost 2>nul | findstr /C:"STATE" /C:"NOM"
echo.

:: =============================================================================
:: ETAPE 3 : Recherche de sources Windows (install.wim / install.esd)
:: =============================================================================
echo ============================================================================
echo ETAPE 3 : Recherche de sources Windows valides
echo ============================================================================

set WIM_PATH=
set ESD_PATH=

echo --- Recherche install.wim ---
for %%D in (C D E F) do (
    if exist "%%D:\sources\install.wim" (
        echo TROUVE: %%D:\sources\install.wim
        if not defined WIM_PATH set WIM_PATH=%%D:\sources\install.wim
    )
    if exist "%%D:\install.wim" (
        echo TROUVE: %%D:\install.wim
        if not defined WIM_PATH set WIM_PATH=%%D:\install.wim
    )
)

echo --- Recherche install.esd ---
for %%D in (C D E F) do (
    if exist "%%D:\sources\install.esd" (
        echo TROUVE: %%D:\sources\install.esd
        if not defined ESD_PATH set ESD_PATH=%%D:\sources\install.esd
    )
    if exist "%%D:\install.esd" (
        echo TROUVE: %%D:\install.esd
        if not defined ESD_PATH set ESD_PATH=%%D:\install.esd
    )
)

if not defined WIM_PATH echo (Aucun install.wim trouve sur C:, D:, E:, F:)
if not defined ESD_PATH echo (Aucun install.esd trouve sur C:, D:, E:, F:)
echo.

:: =============================================================================
:: ETAPE 4 : Etat actuel de VirtualMachinePlatform
:: =============================================================================
echo ============================================================================
echo ETAPE 4 : Etat actuel de VirtualMachinePlatform
echo ============================================================================
powershell -NoProfile -Command "Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List"
echo.

:: =============================================================================
:: ETAPE 5 : Reparation du magasin de composants (recommandation Microsoft)
:: =============================================================================
echo ============================================================================
echo ETAPE 5 : Reparation du magasin de composants (DISM RestoreHealth)
echo   Cette etape peut prendre plusieurs minutes...
echo ============================================================================
DISM /Online /Cleanup-Image /RestoreHealth
echo.

:: =============================================================================
:: ETAPE 6 : Activation de VirtualMachinePlatform
:: =============================================================================
echo ============================================================================
echo ETAPE 6 : Activation de VirtualMachinePlatform
echo ============================================================================
Dism /online /enable-feature /featurename:VirtualMachinePlatform /All /norestart
echo.

:: =============================================================================
:: ETAPE 7 : Verification post-activation
:: =============================================================================
echo ============================================================================
echo ETAPE 7 : Verification post-activation
echo ============================================================================
powershell -NoProfile -Command "Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List"
echo.
echo --- WSL Status ---
wsl --status
echo.

:: =============================================================================
:: Si l'erreur 0x800f0912 persiste, utiliser la source WIM/ESD trouvee
:: =============================================================================
echo ============================================================================
echo ETAPE 8 : Si l'erreur 0x800f0912 persiste, tentative avec source WIM
echo ============================================================================

if defined WIM_PATH (
    echo Source WIM trouvee: %WIM_PATH%
    echo Recuperation des indexes WIM disponibles...
    Dism /Get-WimInfo /WimFile:%WIM_PATH%
    echo.
    echo ============================================================================
    echo ACTION MANUELLE REQUISE (si l'Etape 6 a echoue avec 0x800f0912) :
    echo.
    echo 1. Identifiez l'index correspondant a votre edition Windows dans la liste ci-dessus
    echo 2. Lancez la commande suivante (remplacez INDEX par le numero trouve) :
    echo.
    echo     Dism /online /enable-feature /featurename:VirtualMachinePlatform /All ^
    echo           /Source:WIM:%WIM_PATH%:INDEX /LimitAccess
    echo.
    echo 3. Puis redemarrez l'ordinateur.
    echo ============================================================================
) else if defined ESD_PATH (
    echo Source ESD trouvee: %ESD_PATH%
    echo ACTION MANUELLE REQUISE :
    echo     Dism /online /enable-feature /featurename:VirtualMachinePlatform /All ^
    echo           /Source:%ESD_PATH% /LimitAccess
) else (
    echo Aucune source WIM/ESD trouvee localement.
    echo Si l'Etape 6 a echoue avec 0x800f0912 :
    echo   1. Montez un ISO Windows 11 (clic-droit -> Monter)
    echo   2. Notez la lettre du lecteur (ex: D:)
    echo   3. Lancez :
    echo       Dism /online /enable-feature /featurename:VirtualMachinePlatform /All ^
    echo             /Source:D:\sources\sxs /LimitAccess
)

echo.
echo ============================================================================
echo FIN DU DIAGNOSTIC
echo ============================================================================
echo.
echo SI VirtualMachinePlatform est passe a "Enabled" :
echo   1. REDemarrez l'ordinateur (obligatoire)
echo   2. Verifiez ensuite :
echo      powershell -Command "Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform"
echo      wsl --status
echo.
echo Critere de succes :
echo   - VirtualMachinePlatform -> State : Enabled
echo   - wsl --status -> Default version: 2 (sans erreur de virtualisation)
echo.
pause