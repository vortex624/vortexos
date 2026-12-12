## How to install

GitHub limits files to 2 GB, so the ISO is split into **2 parts**. Download **both** `.7z.001` and `.7z.002` into the same folder.

1. **Join the parts:**
   - **Windows:** install [7-Zip](https://www.7-zip.org), then right-click `.7z.001` → 7-Zip → Extract Here.
   - **Mac:** use [Keka](https://www.keka.io) and double-click `.7z.001`.
   - **Linux:** run `7z x vortexos-*.7z.001`.
2. You now have `vortexos-…-x86_64.iso`.
3. **Try it in [VirtualBox](https://www.virtualbox.org)** (4 GB RAM, 3D acceleration on), or put it on a USB stick with [Ventoy](https://www.ventoy.net) and boot from it, with **Secure Boot off**.
4. To install, double-click **Install VortexOS** on the live desktop and choose **Alongside Windows** (dual-boot), **Free space**, or **Erase disk**. For dual-boot, turn off BitLocker and Fast Startup in Windows first and back up your files.

**Heavy Windows apps?** In Vortex Setup → App Support, set up the **Windows Engine**: a hidden real Windows whose apps open as normal windows.

The full guide is in the [README](https://github.com/vortex624/vortexos#readme).

## Already on Windows?
Download **VortexOS-for-Windows.zip**, unzip it and double-click **Install-On-This-PC.cmd** to get the VortexOS look, the Liquid Glass dock and Vortex Setup on your current Windows 11. To build a VortexOS for Windows installer from Microsoft's official ISO, see `windows/README.md`.
