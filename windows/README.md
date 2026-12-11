# VortexOS for Windows

VortexOS's look and setup manager on top of **your own genuine Windows 11**.

| | |
|---|---|
| Look | Dark = black + purple, light = white + purple, the Vortex purple-swirl wallpaper, transparency on |
| Liquid Glass | The Windhawk **MacOS Style Dock** mod turns the taskbar into a floating dock with real Liquid Glass refraction. Mica For Everyone adds glass title bars |
| Vortex Setup | A full-screen glass setup app with an always-visible ☀ Light / ☾ Dark switch |
| Windows apps | ✅ Native, including **real Microsoft Office** (one click; you need your own Microsoft 365 / Office licence) |
| Linux apps | ✅ WSL with Ubuntu (one click) |
| Android apps | Google Play Games for PC or BlueStacks (Microsoft retired its own Android support in 2025) |

## Option 1: Apply it to the Windows you have now (easiest)
1. Download **VortexOS-for-Windows.zip** from the [latest release](https://github.com/vortex624/vortexos/releases/latest) and unzip it.
2. Double-click **`Install-On-This-PC.cmd`**.
3. Vortex Setup opens full screen. Go to **Liquid Glass dock** to turn on the glass dock.

Nothing is reinstalled and your files are untouched. To go back, open **Settings → Personalization → Themes** and pick a Windows theme.

## Option 2: Build a VortexOS for Windows installer ISO
Use this for a clean install on a PC.

1. Download the official **Windows 11 ISO** from Microsoft: https://www.microsoft.com/software-download/windows11
2. Unzip **VortexOS-for-Windows.zip**, then open PowerShell in that folder and run:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\Build-VortexWindows.ps1 -IsoPath "C:\path\to\Win11.iso"
   ```
   Add `-Debloat` to also remove preinstalled extras (Clipchamp, News, Xbox apps, Solitaire…).
   The first run installs Microsoft's free ISO tool (Windows ADK Deployment Tools) if it's missing.
3. You get **`VortexOS-Windows.iso`**. Put it on a USB stick with [Rufus](https://rufus.ie) or [Ventoy](https://www.ventoy.net) and boot from it.
4. Windows installs as usual. Choose the edition and disk, then create your account.
   At your first sign-in, VortexOS sets itself up and opens Vortex Setup.

**Why a builder instead of a ready-made ISO?** Microsoft's licence doesn't allow sharing modified Windows ISOs,
and GitHub removes repos that do. The builder works the same way tiny11builder does: the Microsoft files come
from Microsoft and stay on your PC. You still need a Windows licence to activate.

## Files
```
Build-VortexWindows.ps1     builds the installer ISO from Microsoft's ISO
Install-On-This-PC.cmd      applies VortexOS to the current Windows
autounattend.xml            skips the EULA and privacy screens; runs VortexOS setup at first sign-in
payload/Apply-VortexTheme.ps1   colours, wallpaper, dock-style taskbar, glass tools, Start-menu shortcut
payload/VortexSetup.ps1         the full-screen glass setup app (WPF)
payload/Wallpapers/             Vortex dark + light wallpapers
```

> Third-party UI mods (Windhawk) can stop working after big Windows updates until they're updated.
> If the dock misbehaves, Windhawk lets you turn the mod off with one click.
