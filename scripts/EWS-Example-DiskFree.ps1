<#
.SYNOPSIS
Free space percentage of the drive holding the AVI upload folder.
Copy this file into EWS/Scripts to make it an Early Warning System monitor.
#>
# EWS-NAME: Upload drive free space
# EWS-UNIT: %
# EWS-WARN: 20
# EWS-CRIT: 10
# EWS-DIR: below

$path = "C:\Vision_Uploads"
if (-not (Test-Path $path)) { $path = $env:SystemDrive + "\" }
$drive = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot((Resolve-Path $path).Path))
$freePct = [math]::Round($drive.AvailableFreeSpace / $drive.TotalSize * 100, 1)
Write-Output ("value={0} ({1:N1} GB free of {2:N1} GB)" -f $freePct, ($drive.AvailableFreeSpace / 1GB), ($drive.TotalSize / 1GB))
