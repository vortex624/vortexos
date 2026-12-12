# VortexOS

An Arch Linux–based desktop OS with a **Liquid Glass** desktop in black + purple (dark) or white + purple (light).
It runs **Linux, Windows and Android apps side by side**, has a full setup
manager for heavy customization, and includes a graphical installer.

| | |
|---|---|
| Base | Arch Linux (rolling), `linux-zen` kernel |
| Desktop | KDE Plasma 6 on Wayland. No top bar: one floating liquid-glass dock holds the menu, a Launchpad-style app grid, apps, tray and clock. Traffic-light window buttons |
| Liquid Glass | Real refraction (the background bends at glass edges) via the kwin-effects-glass KWin effect, plus blur and translucency on the dock, menus, title bars and app windows |
| Look | Dark mode is black + purple; light mode is white + purple, each with a matching purple-swirl wallpaper |
| Windows apps | Wine (preinstalled) for most `.exe`/`.msi` programs, plus Bottles with one click |
| Windows Engine | For heavy apps Wine can't run: WinBoat runs a real, hidden Windows in the background and its apps open as normal windows (needs virtualization on, 8 GB RAM recommended, a Windows licence) |
| Android apps | Waydroid, one click (with or without Google Play); each app gets its own window |
| Linux apps | Native packages, Flathub, the AUR (yay), and Distrobox containers (Ubuntu, Fedora, Debian, Arch) |
| Office | Microsoft 365 web apps (Word, Excel, PowerPoint, Outlook, OneNote, Teams) as standalone apps, ONLYOFFICE, or LibreOffice |
| Setup manager | **Vortex Setup**: full-screen and made of liquid glass, with a light/dark switch that's always visible. Covers appearance, glass, dock, effects, app layers, Office, profiles (export/import) and install to disk |

![Vortex Setup, dark](branding/setup-dark.png)
![Vortex Setup, light](branding/setup-light.png)

---

## ⬇️ Download & install

**[Download the latest VortexOS release →](https://github.com/vortex624/vortexos/releases/latest)**

GitHub doesn't allow single files over 2 GB, so the ISO comes in **2 parts**.
Download **both** `.7z.001` and `.7z.002` into the same folder, then put them back together:

| Your computer | How to get the `.iso` |
|---|---|
| **Windows** | Install [7-Zip](https://www.7-zip.org), right-click `…7z.001` → **7-Zip → Extract Here** |
| **Mac** | Install [Keka](https://www.keka.io) or The Unarchiver, then double-click `…7z.001` |
| **Linux** | `7z x vortexos-*.7z.001` |

You'll get **`vortexos-…-x86_64.iso`**. That file is the OS.

### Try it in a virtual machine (safest, nothing on your PC changes)
1. Install [VirtualBox](https://www.virtualbox.org).
2. Click **New**, set Type **Linux** and Version **Arch Linux (64-bit)**, and choose the `.iso` as the ISO image.
3. Give it **4 GB+ RAM**, **2+ CPUs** and a **30 GB** disk. Under Display, turn on **3D acceleration**.
4. Start it. VortexOS boots straight to the desktop.

### Run it on a real PC from a USB stick (8 GB+)
1. Put the `.iso` on the USB stick with [Ventoy](https://www.ventoy.net) (install Ventoy on the stick, then copy the `.iso` onto it) or [balenaEtcher](https://etcher.balena.io).
2. Restart the PC and open the boot menu (usually **F12**, **F11**, **F8** or **Esc** while it starts).
   **Secure Boot must be turned off** in the BIOS/UEFI settings.
3. Choose the USB stick. You're now in the **live** VortexOS. Nothing is installed yet, so you can look around freely.

### Install it permanently
In the live system, double-click **Install VortexOS** on the desktop, pick a disk, and choose how to install:

- **Alongside Windows (dual-boot):** VortexOS shrinks drive C: by the amount you choose and installs in that space.
  Windows and your files stay, and a menu at startup lets you pick **VortexOS** or **Windows**.
  Do these in Windows first:
  1. **Back up** anything important.
  2. **Turn off BitLocker / Device encryption** (Settings → Privacy & security → Device encryption).
  3. **Turn off Fast Startup** (Control Panel → Power Options → *Choose what the power buttons do*), then **Shut down** fully.
  4. Make sure C: has at least **35 GB free**.
- **Use free space:** for a disk that already has unallocated space. Nothing existing is touched.
- **Erase disk:** ⚠️ wipes the whole disk.

Installing takes 10–20 minutes. Afterwards, remove the USB stick and restart.

**Recommended PC:** 64-bit Intel/AMD CPU, 4 GB RAM (8 GB for Android apps), 30 GB disk.
Android apps need Intel or AMD graphics (not NVIDIA).

---

## 🪟 VortexOS for Windows
Want to keep Windows, with real Microsoft Office and every Windows app, but have the VortexOS look?
Download **VortexOS-for-Windows.zip** from the [latest release](https://github.com/vortex624/vortexos/releases/latest)
and double-click **Install-On-This-PC.cmd**, or build a VortexOS for Windows installer from Microsoft's official ISO.
Details are in **[windows/README.md](windows/README.md)**.

---

## Build the ISO yourself (for developers)

### 1. Get the bootable ISO

Building means downloading about 3 GB of Arch packages, so the ISO is built
on GitHub's servers or on your own machine. Pick **one** of the options below.

### Option A: GitHub builds it for you (no Linux needed)
1. Create a **public** repository on GitHub. Private repos on the free plan
   only have 500 MB of artifact storage, which is too small for the ISO.
2. Upload this whole folder to it (`git init && git add . && git commit -m init && git push`),
   or use the web "Upload files" button and include the hidden `.github` folder.
3. Open the **Actions** tab, select **Build VortexOS ISO**, then click **Run workflow**.
4. After about 30–50 minutes, open the finished run and download **vortexos-iso**.
   It's a zip that contains `vortexos-YYYY.MM.DD-x86_64.iso` and its checksum.

### Option B: On an Arch Linux PC
```bash
sudo ./build.sh          # ISO appears in ./out
```

### Option C: Any Linux, macOS or Windows machine with Docker
```bash
./build-docker.sh        # ISO appears in ./out
```
You need about 20 GB of free disk space.

## 2. Boot it
- **USB stick:** use [Ventoy](https://www.ventoy.net) (copy the ISO onto the stick),
  balenaEtcher, Rufus in DD mode, or `sudo dd if=vortexos-*.iso of=/dev/sdX bs=4M status=progress`.
- **Virtual machine:** use VirtualBox, VMware or GNOME Boxes with at least 4 GB RAM and 2 CPUs,
  with 3D acceleration on. On Arch, `run_archiso -u -i out/vortexos-*.iso` also works.
- It boots on both UEFI and legacy BIOS. Secure Boot must be **off**.

The live session logs in automatically and shows **Vortex Setup**. To install,
click **Install VortexOS** (on the desktop or in Vortex Setup), choose a disk,
enter your name and password, and wait about 10–20 minutes. If **Bring my
customizations** is ticked, everything you changed in the live session is
carried over to the installed system.

## 3. Things to know
- **Microsoft Office desktop apps are not included.** Their license forbids
  redistributing them in an OS image. Vortex Setup adds the Microsoft 365 web
  apps instead, in their own windows with dock icons. Sign in with your
  Microsoft account. ONLYOFFICE and LibreOffice work offline.
- **The look is macOS-inspired, not macOS.** All artwork (logo, wallpapers,
  window buttons, glass theme) is original. No Apple assets are used.
- **Android (Waydroid)** needs Intel or AMD graphics. NVIDIA proprietary
  drivers aren't supported by Waydroid. It also downloads about 1 GB on first setup.
- **Windows apps (Wine/Bottles)** run most desktop software and many games.
  Programs that need kernel anti-cheat, Windows drivers or very new DRM won't run.
- Waydroid and Bottles need internet during setup. Everything else in the
  live session works offline.

## 4. What's in this folder
```
build.sh                    builds the ISO from Arch's official "releng" profile + VortexOS layer
build-docker.sh             same, inside an Arch container
.github/workflows/          GitHub Actions ISO build
profile/packages.x86_64     packages added to the ISO (must exist in Arch repos)
profile/packages.optional   packages added only if found (Wine, Waydroid, Kvantum, ...)
profile/airootfs/           files copied into the OS (installer is tested on fake Windows disks by .github/workflows/test-installer.yml)
  usr/lib/vortexos/setup/vortex_setup.py   Vortex Setup (PySide6)
  usr/local/bin/vortex-install             offline disk installer (UEFI: systemd-boot, BIOS: GRUB; Btrfs or ext4)
  usr/local/bin/vortex-tasks               installs app layers / Office (used by Vortex Setup)
  usr/share/plasma/look-and-feel/org.vortexos.glass   dock layout
  usr/share/aurorae/themes/VortexGlass*    glass title bars with traffic-light buttons
  usr/share/Kvantum/VortexGlass*           translucent, blurred app style
  usr/share/color-schemes/                 light and dark colour schemes
  etc/xdg/                                 system-wide defaults (blur, genie effect, fonts)
tools/make_assets.py        regenerates logo, wallpapers (from branding/wallpaper-source.png), splash and window decorations
tools/make_themes.py        regenerates the colour schemes and Kvantum themes
```

## 5. Customize the build
- **Add apps:** add package names to `profile/packages.x86_64`.
- **Change the default look:** edit `profile/airootfs/etc/xdg/kwinrc` and
  `kdeglobals`, or the layout script in `look-and-feel/.../layouts/`.
- **Change colours or artwork:** edit `tools/make_assets.py`, then run
  `python3 tools/make_assets.py`. It needs Pillow and NumPy.
- **Apply a profile from the command line:** `vortex-setup --apply-profile my-profile.json`

## Command-line reference
```
vortex-setup [--page appearance|dock|apps|office|install|system]
vortex-tasks windows | android | android-gapps | flathub | ms365 | onlyoffice | libreoffice | update
vortex-tasks container-ubuntu | container-fedora | container-debian | container-arch | aur
echo 'password' | sudo vortex-install --disk /dev/sdX --user alex --fullname "Alex" \
     --hostname vortex --timezone Asia/Kolkata --locale en_US.UTF-8 --keymap us --fs btrfs
```
