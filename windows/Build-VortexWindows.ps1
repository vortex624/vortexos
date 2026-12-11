<#
.SYNOPSIS
  Turns an official Windows 11 ISO from Microsoft into a VortexOS for Windows
  installer ISO. Windows installs already styled as VortexOS (liquid glass,
  black/white + purple, Vortex wallpaper, Vortex Setup app).

.DESCRIPTION
  Works like tiny11builder: you supply Microsoft's ISO, and this script adds
  the VortexOS files and an answer file, then writes a new ISO on your PC. The
  VortexOS repository never contains or redistributes any Microsoft files.
  You still need a valid Windows licence to activate.

.PARAMETER IsoPath   Path to the official Windows 11 ISO (download it from
                     https://www.microsoft.com/software-download/windows11).
.PARAMETER OutIso    Where to write the new ISO. Default: VortexOS-Windows.iso next to this script.
.PARAMETER Debloat   Also remove preinstalled extras (Clipchamp, News, Solitaire, Teams consumer,
                     Xbox apps, ...) from every edition in the image. Takes 10-20 extra minutes.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\Build-VortexWindows.ps1 -IsoPath "$HOME\Downloads\Win11_English_x64.iso"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string]$IsoPath,
    [string]$OutIso = (Join-Path $PSScriptRoot 'VortexOS-Windows.iso'),
    [switch]$Debloat
)

$ErrorActionPreference = 'Stop'
function Step($msg) { Write-Host "==> $msg" -ForegroundColor Magenta }

# --- admin --------------------------------------------------------------------
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
    Step 'Restarting as administrator'
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-IsoPath', "`"$IsoPath`"", '-OutIso', "`"$OutIso`"")
    if ($Debloat) { $a += '-Debloat' }
    Start-Process powershell.exe -Verb RunAs -ArgumentList $a
    return
}

$IsoPath = (Resolve-Path $IsoPath).Path
# no spaces allowed in paths given to oscdimg's -bootdata, so stay out of %TEMP%
$Work    = Join-Path $env:SystemDrive 'VortexOS-build\iso'
$Mount   = Join-Path $env:SystemDrive 'VortexOS-build\wim'

# --- oscdimg (Microsoft's ISO writer, part of the free Windows ADK) ----------------
function Find-Oscdimg {
    $c = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\Assessment and Deployment Kit\Deployment Tools" `
         -Recurse -Filter oscdimg.exe -ErrorAction SilentlyContinue | Where-Object FullName -match 'amd64' | Select-Object -First 1
    if ($c) { return $c.FullName }
    $c = Get-Command oscdimg.exe -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    return $null
}
$oscdimg = Find-Oscdimg
if (-not $oscdimg) {
    Step 'Installing the Windows ADK Deployment Tools (provides oscdimg, from Microsoft)'
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install --id Microsoft.WindowsADK -e --accept-package-agreements --accept-source-agreements `
            --override '/features OptionId.DeploymentTools /quiet /norestart'
        $oscdimg = Find-Oscdimg
    }
    if (-not $oscdimg) {
        throw 'oscdimg.exe not found. Install the Windows ADK (Deployment Tools only) from https://learn.microsoft.com/windows-hardware/get-started/adk-install and run this again.'
    }
}

# --- copy the ISO -------------------------------------------------------------
Step "Reading $IsoPath"
if (Test-Path $Work) { Remove-Item $Work -Recurse -Force }
New-Item -ItemType Directory -Path $Work | Out-Null
$img = Mount-DiskImage -ImagePath $IsoPath -PassThru
try {
    $drive = ($img | Get-Volume).DriveLetter + ':\'
    if (-not (Test-Path "$drive\sources\boot.wim")) { throw 'This does not look like a Windows installation ISO.' }
    Step 'Copying installation files (a few minutes)'
    robocopy $drive $Work /E /NFL /NDL /NJH /NJS /NP | Out-Null
} finally {
    Dismount-DiskImage -ImagePath $IsoPath | Out-Null
}
Get-ChildItem $Work -Recurse -File | ForEach-Object { $_.IsReadOnly = $false }

# --- optional: remove preinstalled extras ---------------------------------------
if ($Debloat) {
    $wim = Join-Path $Work 'sources\install.wim'
    $esd = Join-Path $Work 'sources\install.esd'
    if (-not (Test-Path $wim) -and (Test-Path $esd)) {
        Step 'Converting install.esd to install.wim'
        foreach ($i in (Get-WindowsImage -ImagePath $esd)) {
            Export-WindowsImage -SourceImagePath $esd -SourceIndex $i.ImageIndex -DestinationImagePath $wim -CompressionType Maximum | Out-Null
        }
        Remove-Item $esd -Force
    }
    $remove = 'Clipchamp', 'BingNews', 'BingWeather', 'GamingApp', 'XboxGamingOverlay', 'XboxSpeechToTextOverlay',
              'Xbox.TCUI', 'XboxIdentityProvider', 'MicrosoftSolitaireCollection', 'MicrosoftOfficeHub', 'GetHelp',
              'Getstarted', 'People', 'PowerAutomateDesktop', 'Todos', 'WindowsFeedbackHub', 'ZuneMusic', 'ZuneVideo',
              'YourPhone', 'MicrosoftTeams', 'MSTeams', 'Copilot', 'OutlookForWindows', 'Microsoft.549981C3F5F10'
    New-Item -ItemType Directory -Force -Path $Mount | Out-Null
    foreach ($i in (Get-WindowsImage -ImagePath $wim)) {
        Step "Cleaning up $($i.ImageName)"
        Mount-WindowsImage -ImagePath $wim -Index $i.ImageIndex -Path $Mount | Out-Null
        try {
            Get-AppxProvisionedPackage -Path $Mount | Where-Object {
                $n = $_.DisplayName; $remove | Where-Object { $n -like "*$_*" }
            } | ForEach-Object {
                Write-Host "    removing $($_.DisplayName)"
                Remove-AppxProvisionedPackage -Path $Mount -PackageName $_.PackageName | Out-Null
            }
            Dismount-WindowsImage -Path $Mount -Save | Out-Null
        } catch {
            Dismount-WindowsImage -Path $Mount -Discard | Out-Null
            throw
        }
    }
}

# --- add VortexOS -----------------------------------------------------------------
Step 'Adding VortexOS'
$oem = Join-Path $Work 'sources\$OEM$\$$\Setup\Scripts\VortexOS'     # copied to C:\Windows\Setup\Scripts\VortexOS
New-Item -ItemType Directory -Force -Path $oem | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'payload\*') $oem -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot 'autounattend.xml') (Join-Path $Work 'autounattend.xml') -Force

# --- write the ISO -------------------------------------------------------------------
Step "Writing $OutIso"
$bios = Join-Path $Work 'boot\etfsboot.com'
$uefi = Join-Path $Work 'efi\microsoft\boot\efisys.bin'
& $oscdimg -m -o -u2 -udfver102 -lVORTEXOS_WIN "-bootdata:2#p0,e,b$bios#pEF,e,b$uefi" $Work $OutIso
if ($LASTEXITCODE -ne 0) { throw "oscdimg failed ($LASTEXITCODE)" }

Remove-Item (Split-Path $Work) -Recurse -Force -ErrorAction SilentlyContinue
Step "Done: $OutIso"
Write-Host 'Put it on a USB stick with Rufus or Ventoy and boot from it. Windows installs as VortexOS.' -ForegroundColor Green
