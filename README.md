# VortexOS

An Arch Linux–based desktop OS with a macOS-style **Vortex Glass** desktop.
It runs **Linux, Windows and Android apps side by side**, has a full setup
manager for heavy customization, and includes a graphical installer.

| | |
|---|---|
| Base | Arch Linux (rolling), `linux-zen` kernel |
| Desktop | KDE Plasma 6 on Wayland, with a top menu bar + global menu, a floating glass dock, a Launchpad-style app grid and traffic-light window buttons |
| Glass | Blur and translucency on panels, menus, popups, window title bars and app windows (Kvantum + KWin blur), adjustable from Vortex Setup |
| Windows apps | Wine (preinstalled), plus Bottles with one click |
| Android apps | Waydroid, one click (with or without Google Play); each app gets its own window |
| Linux apps | Native packages, Flathub, the AUR (yay), and Distrobox containers (Ubuntu, Fedora, Debian, Arch) |
| Office | Microsoft 365 web apps (Word, Excel, PowerPoint, Outlook, OneNote, Teams) as standalone apps, ONLYOFFICE, or LibreOffice |
| Setup manager | **Vortex Setup**: appearance, glass, dock, menu bar, effects, app layers, Office, profiles (export/import), install to disk |

---

## 1. Get the bootable ISO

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
profile/airootfs/           files copied into the OS
  usr/lib/vortexos/setup/vortex_setup.py   Vortex Setup (PySide6)
  usr/local/bin/vortex-install             offline disk installer (UEFI: systemd-boot, BIOS: GRUB; Btrfs or ext4)
  usr/local/bin/vortex-tasks               installs app layers / Office (used by Vortex Setup)
  usr/share/plasma/look-and-feel/org.vortexos.glass   menu bar + dock layout
  usr/share/aurorae/themes/VortexGlass*    glass title bars with traffic-light buttons
  usr/share/Kvantum/VortexGlass*           translucent, blurred app style
  usr/share/color-schemes/                 light and dark colour schemes
  etc/xdg/                                 system-wide defaults (blur, genie effect, fonts)
tools/make_assets.py        regenerates logo, wallpapers, splash and window decorations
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
