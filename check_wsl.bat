@echo off
echo Checking VirtualMachinePlatform feature...
powershell -Command "Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List"
echo.
echo Checking WSL status...
wsl --status
pause