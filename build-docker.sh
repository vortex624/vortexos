#!/usr/bin/env bash
# Build the VortexOS ISO from any Linux distro (or macOS/Windows with Docker
# Desktop) using an Arch Linux container. Output lands in ./out
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="${ENGINE:-$(command -v docker || command -v podman)}"

"$ENGINE" run --rm --privileged \
    -v "$HERE":/vortexos \
    -e WORK=/tmp/vortex-work -e OUT=/vortexos/out \
    docker.io/archlinux:latest \
    bash -c 'pacman-key --init && pacman-key --populate archlinux && pacman -Syu --noconfirm --needed archiso && bash /vortexos/build.sh'
