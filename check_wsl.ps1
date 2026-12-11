# Check VirtualMachinePlatform feature
Write-Output "Checking VirtualMachinePlatform feature..."
Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Format-List

Write-Output ""
Write-Output "Checking WSL status..."
wsl --status