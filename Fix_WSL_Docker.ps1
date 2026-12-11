# =============================================================================
# SCRIPT DE DIAGNOSTIC ET RÉPARATION - Docker Desktop + WSL2 sur Windows 11
# Exécuter en tant qu'Administrateur PowerShell
# =============================================================================

Write-Host "=== ÉTAPE 1 : Vérification de l'édition et de l'état de l'image Windows ===" -ForegroundColor Cyan
Get-ComputerInfo | Select-Object WindowsProductName, WindowsEditionId, OsBuildNumber, OsName | Format-List
Write-Host "`n--- DISM CheckHealth ---" -ForegroundColor Cyan
DISM /Online /Cleanup-Image /CheckHealth

Write-Host "`n=== ÉTAPE 2 : Lecture des 40 dernières lignes du journal DISM ===" -ForegroundColor Cyan
Get-Content "C:\WINDOWS\Logs\DISM\dism.log" -Tail 40

Write-Host "`n=== ÉTAPE 3 : Vérification des bloqueurs (registre et services) ===" -ForegroundColor Cyan

Write-Host "`n--- Registre DeviceGuard ---" -ForegroundColor Cyan
Try {
    Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard" -ErrorAction Stop | Format-List
} Catch {
    Write-Warning "Clé DeviceGuard non trouvée ou inaccessible : $($_.Exception.Message)"
}

Write-Host "`n--- Registre WindowsUpdate Policies ---" -ForegroundColor Cyan
Try {
    Get-ItemProperty "HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate" -ErrorAction Stop | Format-List
} Catch {
    Write-Warning "Clé WindowsUpdate Policies non trouvée : $($_.Exception.Message)"
}

Write-Host "`n--- Services Hyper-V / VMCompute ---" -ForegroundColor Cyan
Get-Service -Name vmcompute, hvhost, vmicvss, vmicshutdown, vmicheartbeat, vmicdataexchange -ErrorAction SilentlyContinue | Format-Table Name, Status, StartType -AutoSize

Write-Host "`n=== ÉTAPE 4 : Recherche de sources Windows valides ===" -ForegroundColor Cyan

Write-Host "`n--- Recherche install.wim / install.esd ---" -ForegroundColor Cyan
Get-ChildItem -Path "C:\", "D:\", "E:\", "F:\" -Filter "install.wim" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName, Length | Format-Table -AutoSize
Get-ChildItem -Path "C:\", "D:\", "E:\", "F:\" -Filter "install.esd" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName, Length | Format-Table -AutoSize

Write-Host "`n--- Recherche fichiers .cab dans WinSxS ---" -ForegroundColor Cyan
Get-ChildItem -Path "C:\Windows\WinSxS" -Filter "*.cab" -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "*VirtualMachinePlatform*" -or $_.Name -like "*HypervisorPlatform*" -or $_.Name -like "*Hyper-V*" } | Select-Object Name, FullName | Format-Table -AutoSize

Write-Host "`n--- Recherche dans SoftwareDistribution ---" -ForegroundColor Cyan
Get-ChildItem -Path "C:\Windows\SoftwareDistribution\Download" -Filter "*.cab" -Recurse -ErrorAction SilentlyContinue | Select-Object Name, FullName | Format-Table -AutoSize

Write-Host "`n=== ÉTAPE 5 : État actuel de VirtualMachinePlatform ===" -ForegroundColor Cyan
Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List

Write-Host "`n=== ÉTAPE 6 : Tentative d'activation de VirtualMachinePlatform ===" -ForegroundColor Cyan
Dism /online /enable-feature /featurename:VirtualMachinePlatform /All /norestart

Write-Host "`n=== ÉTAPE 7 : État après tentative ===" -ForegroundColor Cyan
Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List
wsl --status