#!/usr/bin/env bash
# VortexOS ISO builder.
# Run on Arch Linux (or inside an archlinux container, see build-docker.sh).
# Starts from the official archiso "releng" profile and layers VortexOS on top.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="${WORK:-$HERE/work}"
OUT="${OUT:-$HERE/out}"
PROFILE="$WORK/profile"

log()  { printf '\e[1;36m==> %s\e[0m\n' "$*"; }
warn() { printf '\e[1;33m!!  %s\e[0m\n' "$*" >&2; }

if [[ $EUID -ne 0 ]]; then
    exec sudo -E WORK="$WORK" OUT="$OUT" bash "$0" "$@"
fi

if ! command -v mkarchiso >/dev/null 2>&1; then
    log "Installing archiso"
    pacman -Syu --noconfirm --needed archiso
fi

log "Preparing profile from releng"
rm -rf "$WORK"
mkdir -p "$WORK" "$OUT"
cp -a /usr/share/archiso/configs/releng "$PROFILE"

# --- pacman: enable multilib (32-bit libs for Wine / Windows apps) ----------
sed -i '/^#\[multilib\]/{s/^#//;n;s/^#//}' "$PROFILE/pacman.conf"
# Also on the build host so package availability checks below see multilib.
if ! grep -q '^\[multilib\]' /etc/pacman.conf; then
    sed -i '/^#\[multilib\]/{s/^#//;n;s/^#//}' /etc/pacman.conf
fi

# --- kernel: linux-zen (has Android binder built in, needed by Waydroid) -----
sed -i -e 's/^linux$/linux-zen/' -e '/^broadcom-wl$/d' "$PROFILE/packages.x86_64"
while IFS= read -r -d '' f; do
    sed -i -E 's/(vmlinuz|initramfs)-linux([^-a-z]|$)/\1-linux-zen\2/g' "$f"
done < <(find "$PROFILE/efiboot" "$PROFILE/syslinux" "$PROFILE/grub" "$PROFILE/airootfs/etc/mkinitcpio.d" -type f -print0 2>/dev/null)
if [[ -f "$PROFILE/airootfs/etc/mkinitcpio.d/linux.preset" ]]; then
    mv "$PROFILE/airootfs/etc/mkinitcpio.d/linux.preset" "$PROFILE/airootfs/etc/mkinitcpio.d/linux-zen.preset"
fi

# --- AUR packages: Liquid Glass KWin effect + WinBoat (Windows Engine) -------
# Built here and served to mkarchiso from a local repo. If one fails to build
# the ISO still builds without it (Liquid Glass falls back to stock blur).
build_aur() {
    local pkg="$1" dir="/tmp/aur-$1"
    pacman -S --needed --noconfirm base-devel git sudo >/dev/null
    id builder >/dev/null 2>&1 || useradd -m builder
    echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/90-builder
    rm -rf "$dir"
    sudo -u builder git clone --depth 1 "https://aur.archlinux.org/$pkg.git" "$dir" &&
    ( cd "$dir" && sudo -u builder makepkg -s --noconfirm --needed ) &&
    cp "$dir"/*.pkg.tar.zst "$LOCALREPO/"
}
LOCALREPO="$WORK/localrepo"
mkdir -p "$LOCALREPO"
GLASS=0
BUILT=()
for pkg in kwin-effects-glass-git winboat-bin; do
    log "Building $pkg from the AUR"
    if build_aur "$pkg"; then
        BUILT+=("$pkg")
        [[ $pkg == kwin-effects-glass-git ]] && GLASS=1
    else
        warn "$pkg failed to build - VortexOS will ship without it"
    fi
done
rm -f "$LOCALREPO"/*-debug-*.pkg.tar.zst
if (( ${#BUILT[@]} )); then
    repo-add "$LOCALREPO/vortex-local.db.tar.gz" "$LOCALREPO"/*.pkg.tar.zst
    printf '\n[vortex-local]\nSigLevel = Optional TrustAll\nServer = file://%s\n' "$LOCALREPO" >> "$PROFILE/pacman.conf"
    printf '%s\n' "${BUILT[@]}" >> "$PROFILE/packages.x86_64"
fi
[[ $GLASS == 1 ]] || warn "Liquid Glass effect unavailable - using stock blur instead"

# --- packages ---------------------------------------------------------------
log "Adding VortexOS packages"
grep -vE '^\s*(#|$)' "$HERE/profile/packages.x86_64" >> "$PROFILE/packages.x86_64"

log "Checking optional packages against the repositories"
pacman --config "$PROFILE/pacman.conf" -Sy >/dev/null
while read -r pkg; do
    [[ -z "$pkg" || "$pkg" == \#* ]] && continue
    if pacman --config "$PROFILE/pacman.conf" -Si "$pkg" >/dev/null 2>&1; then
        echo "$pkg" >> "$PROFILE/packages.x86_64"
    else
        warn "optional package '$pkg' not found in repos - skipped (Vortex Setup can add it later)"
    fi
done < "$HERE/profile/packages.optional"
sort -u -o "$PROFILE/packages.x86_64" "$PROFILE/packages.x86_64"

# --- identity ---------------------------------------------------------------
cat >> "$PROFILE/profiledef.sh" <<'EOF'

# ---- VortexOS overrides ----
iso_name="vortexos"
iso_label="VORTEX_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="VortexOS <https://github.com/>"
iso_application="VortexOS Live/Install medium"
file_permissions+=(
  ["/usr/local/bin/vortex-setup"]="0:0:755"
  ["/usr/local/bin/vortex-install"]="0:0:755"
  ["/usr/local/bin/vortex-tasks"]="0:0:755"
  ["/usr/local/bin/vortex-live-setup"]="0:0:755"
  ["/usr/local/bin/vortex-firstlogin"]="0:0:755"
  ["/usr/lib/vortexos/setup/vortex_setup.py"]="0:0:755"
)
EOF

# --- overlay our root filesystem --------------------------------------------
log "Overlaying VortexOS files"
cp -a "$HERE/profile/airootfs/." "$PROFILE/airootfs/"

if [[ $GLASS == 0 ]]; then
    sed -i 's/^glassEnabled=true/glassEnabled=false/; s/^blurEnabled=false/blurEnabled=true/' "$PROFILE/airootfs/etc/xdg/kwinrc"
fi

SYSD="$PROFILE/airootfs/etc/systemd/system"
# Use NetworkManager instead of releng's systemd-networkd + iwd.
find "$SYSD" \( -name 'systemd-networkd*' -o -name 'iwd.service' \) -exec rm -rf {} +
mkdir -p "$SYSD/multi-user.target.wants" "$SYSD/bluetooth.target.wants"
ln -sf /usr/lib/systemd/system/NetworkManager.service  "$SYSD/multi-user.target.wants/NetworkManager.service"
ln -sf /usr/lib/systemd/system/bluetooth.service        "$SYSD/bluetooth.target.wants/bluetooth.service"
ln -sf /etc/systemd/system/vortex-live.service           "$SYSD/multi-user.target.wants/vortex-live.service"
ln -sf /usr/lib/systemd/system/sddm.service             "$SYSD/display-manager.service"
ln -sf /usr/lib/systemd/system/graphical.target         "$SYSD/default.target"

# --- boot menu branding -----------------------------------------------------
while IFS= read -r -d '' f; do
    sed -i -e 's/Arch Linux install medium/VortexOS Live/g' -e 's/Arch Linux/VortexOS/g' "$f"
done < <(find "$PROFILE/efiboot" "$PROFILE/syslinux" "$PROFILE/grub" -type f \( -name '*.cfg' -o -name '*.conf' \) -print0 2>/dev/null)
[[ -f "$HERE/branding/splash.png" ]] && cp "$HERE/branding/splash.png" "$PROFILE/syslinux/splash.png"

# --- build --------------------------------------------------------------------
log "Running mkarchiso (this takes a while)"
mkarchiso -v -w "$WORK/build" -o "$OUT" "$PROFILE"

ISO="$(ls -1t "$OUT"/vortexos-*.iso | head -n1)"
( cd "$OUT" && sha256sum "$(basename "$ISO")" > "$(basename "$ISO").sha256" )
log "Done: $ISO"
