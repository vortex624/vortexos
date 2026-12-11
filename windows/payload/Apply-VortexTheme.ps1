<#
.SYNOPSIS
  Applies the VortexOS look to Windows 10/11: dark (black + purple) or light
  (white + purple) mode, purple accent, Vortex wallpaper, transparency, centered
  taskbar, and (first run) installs the glass tools and the Vortex Setup app.

.EXAMPLE
  .\Apply-VortexTheme.ps1 -FirstRun            # full setup (used by the installer)
  .\Apply-VortexTheme.ps1 -Mode Light -ThemeOnly
#>
[CmdletBinding()]
param(
    [ValidateSet('Dark', 'Light')] [string]$Mode = 'Dark',
    [string]$Accent = '#8B5CF6',
    [switch]$FirstRun,
    [switch]$ThemeOnly,
    [switch]$NoRestartExplorer
)

$ErrorActionPreference = 'Continue'
$Here      = Split-Path -Parent $MyInvocation.MyCommand.Path
$Home_     = Join-Path $env:ProgramData 'VortexOS'
$WallDir   = Join-Path $Home_ 'Wallpapers'

function Set-Reg($Path, $Name, $Value, $Type = 'DWord') {
    if (-not (Test-Path $Path)) { New-Item -Path $Path -Force | Out-Null }
    New-ItemProperty -Path $Path -Name $Name -Value $Value -PropertyType $Type -Force | Out-Null
}

function Convert-Hex([string]$hex) {
    $h = $hex.TrimStart('#')
    [byte[]]@([Convert]::ToByte($h.Substring(0, 2), 16), [Convert]::ToByte($h.Substring(2, 2), 16),
              [Convert]::ToByte($h.Substring(4, 2), 16))
}

function Get-Shade([byte[]]$rgb, [double]$f) {
    # f > 1 lightens towards white, f < 1 darkens towards black
    $out = foreach ($c in $rgb) {
        if ($f -ge 1) { [byte][Math]::Min(255, $c + (255 - $c) * ($f - 1)) } else { [byte]($c * $f) }
    }
    [byte[]]$out
}

function To-ABGR([byte[]]$rgb) {
    # registry DWORDs for accent colours are 0xAABBGGRR
    [BitConverter]::ToInt32([byte[]]@($rgb[0], $rgb[1], $rgb[2], 255), 0)
}

Add-Type -Namespace Vortex -Name Native -MemberDefinition @'
[DllImport("user32.dll", CharSet = CharSet.Unicode)]
public static extern int SystemParametersInfo(int uAction, int uParam, string lpvParam, int fuWinIni);
[DllImport("user32.dll", CharSet = CharSet.Unicode)]
public static extern IntPtr SendMessageTimeout(IntPtr hWnd, int Msg, IntPtr wParam, string lParam, int fuFlags, int uTimeout, out IntPtr lpdwResult);
'@

# ---------------------------------------------------------------- files
if ($FirstRun -or -not (Test-Path $WallDir)) {
    New-Item -ItemType Directory -Force -Path $WallDir | Out-Null
    Copy-Item (Join-Path $Here 'Wallpapers\*') $WallDir -Force -ErrorAction SilentlyContinue
    foreach ($f in 'VortexSetup.ps1', 'Apply-VortexTheme.ps1', 'vortexos.ico', 'vortexos.png') {
        Copy-Item (Join-Path $Here $f) $Home_ -Force -ErrorAction SilentlyContinue
    }
}

# ---------------------------------------------------------------- colours
$light = [int]($Mode -eq 'Light')
$pers  = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
Set-Reg $pers 'AppsUseLightTheme'   $light
Set-Reg $pers 'SystemUsesLightTheme' $light
Set-Reg $pers 'EnableTransparency'  1
Set-Reg $pers 'ColorPrevalence'     0

$rgb = Convert-Hex $Accent
$palette = New-Object byte[] 32
$shades = 1.55, 1.35, 1.15, 1.0, 0.85, 0.7, 0.45, 0.3
for ($i = 0; $i -lt 8; $i++) {
    $c = Get-Shade $rgb $shades[$i]
    $palette[$i * 4] = $c[0]; $palette[$i * 4 + 1] = $c[1]; $palette[$i * 4 + 2] = $c[2]; $palette[$i * 4 + 3] = 0
}
$acc = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'
Set-Reg $acc 'AccentPalette'  $palette 'Binary'
Set-Reg $acc 'AccentColorMenu' (To-ABGR $rgb)
Set-Reg $acc 'StartColorMenu'  (To-ABGR (Get-Shade $rgb 0.85))

$dwm = 'HKCU:\Software\Microsoft\Windows\DWM'
Set-Reg $dwm 'AccentColor'          (To-ABGR $rgb)
$argb = [BitConverter]::ToInt32([byte[]]@($rgb[2], $rgb[1], $rgb[0], 0xC4), 0)
Set-Reg $dwm 'ColorizationColor'    $argb
Set-Reg $dwm 'ColorizationAfterglow' $argb
Set-Reg $dwm 'ColorPrevalence'      0
Set-Reg $dwm 'EnableWindowColorization' 0

# ---------------------------------------------------------------- wallpaper
$wall = Join-Path $WallDir ($(if ($Mode -eq 'Light') { 'VortexLight.jpg' } else { 'VortexDark.jpg' }))
if (Test-Path $wall) {
    Set-Reg 'HKCU:\Control Panel\Desktop' 'WallpaperStyle' '10' 'String'   # Fill
    Set-Reg 'HKCU:\Control Panel\Desktop' 'TileWallpaper' '0' 'String'
    [Vortex.Native]::SystemParametersInfo(20, 0, $wall, 3) | Out-Null       # SPI_SETDESKWALLPAPER
}

# ---------------------------------------------------------------- taskbar -> dock
if (-not $ThemeOnly) {
    $adv = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced'
    Set-Reg $adv 'TaskbarAl' 1                 # centered, like a dock
    Set-Reg $adv 'ShowTaskViewButton' 0
    try { Set-Reg $adv 'TaskbarDa' 0 } catch { }   # widgets (protected on some builds)
    Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Search' 'SearchboxTaskbarMode' 0
    Set-Reg $adv 'HideFileExt' 0
}

# tell running apps the theme changed
$r = [IntPtr]::Zero
[Vortex.Native]::SendMessageTimeout([IntPtr]0xffff, 0x1A, [IntPtr]::Zero, 'ImmersiveColorSet', 2, 3000, [ref]$r) | Out-Null
if (-not $ThemeOnly -and -not $NoRestartExplorer) {
    Stop-Process -Name explorer -Force -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------- first run
if ($FirstRun) {
    # Start menu shortcut for Vortex Setup
    $lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'Vortex Setup.lnk'
    try {
        $ws = New-Object -ComObject WScript.Shell
        $s = $ws.CreateShortcut($lnk)
        $s.TargetPath = "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
        $s.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Home_\VortexSetup.ps1`""
        $s.IconLocation = "$Home_\vortexos.ico"
        $s.Description = 'Customize VortexOS for Windows'
        $s.Save()
    } catch { Write-Warning "Could not create Start menu shortcut: $_" }

    # Glass tools (winget may not be ready right after a fresh install;
    # Vortex Setup has buttons for these too)
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        foreach ($id in 'RamenSoftware.Windhawk', 'MicaForEveryone.MicaForEveryone') {
            winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements | Out-Null
        }
    }

    Start-Process "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" `
        -ArgumentList "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Home_\VortexSetup.ps1`" -Welcome"
}
