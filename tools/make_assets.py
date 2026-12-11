#!/usr/bin/env python3
"""Generates VortexOS artwork: logo, wallpapers, boot splash and the
Vortex Glass window decorations (Aurorae). Re-run after editing colours."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
AIR = ROOT / "profile" / "airootfs"
SHARE = AIR / "usr" / "share"


# ------------------------------------------------------------------ logo
LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#c4b5fd"/>
      <stop offset="0.5" stop-color="#8b5cf6"/>
      <stop offset="1" stop-color="#5b21b6"/>
    </linearGradient>
    <linearGradient id="s" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect x="6" y="6" width="116" height="116" rx="28" fill="url(#g)"/>
  <rect x="6" y="6" width="116" height="58" rx="28" fill="url(#s)"/>
  <g fill="none" stroke="#ffffff" stroke-linecap="round" stroke-width="7">
    <path d="M64 30 A34 34 0 1 1 30 64" stroke-opacity="0.95"/>
    <path d="M64 44 A20 20 0 1 1 44 64" stroke-opacity="0.8"/>
    <path d="M64 57 A7 7 0 1 1 57 64" stroke-opacity="0.65"/>
  </g>
</svg>
"""

LAUNCHPAD = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#4c1d95"/></linearGradient></defs>
  <rect x="6" y="6" width="116" height="116" rx="28" fill="url(#g)"/>
  <g fill="#ffffff">
    {cells}
  </g>
</svg>
"""


def write_icons():
    d = SHARE / "icons/hicolor/scalable/apps"
    d.mkdir(parents=True, exist_ok=True)
    (d / "vortexos-logo.svg").write_text(LOGO)
    cols = ["#f87171", "#fbbf24", "#34d399", "#60a5fa", "#a78bfa", "#f472b6", "#fb923c", "#2dd4bf", "#e2e8f0"]
    cells = []
    for i in range(9):
        x, y = 26 + (i % 3) * 28, 26 + (i // 3) * 28
        cells.append(f'<rect x="{x}" y="{y}" width="20" height="20" rx="6" fill="{cols[i]}"/>')
    (d / "vortexos-launchpad.svg").write_text(LAUNCHPAD.format(cells="\n    ".join(cells)))


# ------------------------------------------------------------- wallpaper
def wallpaper(w, h, dark):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    if dark:
        base = np.array([10, 12, 28], np.float32)
        blobs = [((0.25, 0.30), 0.55, (88, 28, 180)), ((0.78, 0.25), 0.45, (14, 116, 200)),
                 ((0.62, 0.82), 0.50, (180, 40, 140)), ((0.12, 0.88), 0.40, (20, 160, 170))]
    else:
        base = np.array([226, 232, 248], np.float32)
        blobs = [((0.22, 0.28), 0.55, (167, 139, 250)), ((0.80, 0.22), 0.50, (125, 211, 252)),
                 ((0.65, 0.85), 0.55, (244, 170, 220)), ((0.10, 0.90), 0.45, (153, 246, 228))]
    img = np.broadcast_to(base, (h, w, 3)).copy()
    # swirl field: rotate sample coords around centre -> vortex look
    cx, cy = 0.5, 0.5
    dx, dy = (nx - cx) * (w / h), ny - cy
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx) + 2.2 * np.exp(-r * 2.4)
    sx = cx + r * np.cos(ang) / (w / h)
    sy = cy + r * np.sin(ang)
    for (bx, by), rad, col in blobs:
        d2 = ((sx - bx) * (w / h)) ** 2 + (sy - by) ** 2
        a = np.exp(-d2 / (2 * (rad * 0.42) ** 2))[..., None]
        img = img * (1 - a * 0.85) + np.array(col, np.float32) * a * 0.85
    # soft glass rings
    ring = np.exp(-((r - 0.33) ** 2) / 0.0009) * 0.10 + np.exp(-((r - 0.52) ** 2) / 0.0016) * 0.06
    img = img + (255 - img) * ring[..., None] * (0.6 if dark else 1.0)
    noise = np.random.default_rng(7).normal(0, 1.6, img.shape[:2])[..., None]
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGB")


def wallpapers_from_source(src):
    """Dark = the supplied image; light = the same swirl with lightness inverted
    (white/lavender), keeping the purple hue."""
    import cv2
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if w / h > 16 / 9:
        cw = int(h * 16 / 9); im = im.crop(((w - cw) // 2, 0, (w - cw) // 2 + cw, h))
    else:
        ch = int(w * 9 / 16); im = im.crop((0, (h - ch) // 2, w, (h - ch) // 2 + ch))
    dark = im.resize((3840, 2160), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 60, 2))
    hls = cv2.cvtColor(np.asarray(dark), cv2.COLOR_RGB2HLS).astype(np.float32)
    hls[..., 1] = 255 - hls[..., 1] * 0.92
    hls[..., 2] *= 0.85
    light = Image.fromarray(cv2.cvtColor(np.clip(hls, 0, 255).astype(np.uint8), cv2.COLOR_HLS2RGB))
    return light, dark


def write_wallpapers():
    base = SHARE / "wallpapers/VortexGlass"
    (base / "contents/images").mkdir(parents=True, exist_ok=True)
    (base / "contents/images_dark").mkdir(parents=True, exist_ok=True)
    src = ROOT / "branding/wallpaper-source.png"
    if src.exists():
        light, dark = wallpapers_from_source(src)
    else:
        light, dark = (wallpaper(1920, 1080, d).resize((3840, 2160), Image.LANCZOS) for d in (False, True))
    for im, sub in ((light, "images"), (dark, "images_dark")):
        im.save(base / "contents" / sub / "3840x2160.jpg", quality=90)
        im.resize((640, 360), Image.LANCZOS).save(base / "contents" / sub / "screenshot.jpg", quality=85)
    (base / "metadata.json").write_text("""{
    "KPlugin": {
        "Authors": [{ "Name": "VortexOS" }],
        "Id": "VortexGlass",
        "License": "CC-BY-SA-4.0",
        "Name": "Vortex Glass"
    }
}
""")
    # Look-and-feel preview
    prev = SHARE / "plasma/look-and-feel/org.vortexos.glass/contents/previews"
    prev.mkdir(parents=True, exist_ok=True)
    w = Image.open(base / "contents/images_dark/screenshot.jpg").convert("RGBA")
    layer = Image.new("RGBA", w.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    dr.rounded_rectangle([200, 318, 440, 352], radius=12, fill=(255, 255, 255, 120))
    dr.rounded_rectangle([140, 60, 500, 280], radius=10, fill=(255, 255, 255, 170))
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        dr.ellipse([150 + i * 14, 68, 160 + i * 14, 78], fill=c + (255,))
    out = Image.alpha_composite(w, layer).convert("RGB")
    out.save(prev / "preview.png")
    out.resize((320, 180)).save(prev / "fullscreenpreview.jpg", quality=85)


def write_splash():
    src = SHARE / "wallpapers/VortexGlass/contents/images_dark/3840x2160.jpg"
    im = Image.open(src).convert("RGB").resize((853, 480), Image.LANCZOS).crop((106, 0, 746, 480)) \
        if src.exists() else wallpaper(640, 480, True)
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 40)
    except OSError:
        font = ImageFont.load_default()
    dr.text((320, 200), "VortexOS", fill=(255, 255, 255), font=font, anchor="mm")
    (ROOT / "branding").mkdir(exist_ok=True)
    im.save(ROOT / "branding/splash.png")


# ------------------------------------------------- Aurorae window decoration
P, R, TE_T, TITLE, TE_B = 16, 11, 9, 18, 9       # shadow pad, radius, title edges/height
T = TE_T + TITLE + TE_B                          # title bar height (36)
OV = 12                                          # overlap hidden under the client


def decoration_svg(fill, fill_alpha, line, shadow):
    """9-slice frame. Left/right/bottom slices extend OV px under the client
    window (invisible) so the top corners can be fully rounded."""
    LW, TH, BH = P + OV, P + T, P + OV

    def grp(name, w, h, body):
        return f'<g id="{name}"><rect width="{w}" height="{h}" fill="none"/>{body}</g>'

    def corner_shadow(cx, cy):
        rr = R + P
        stop0 = R / rr
        return (f'<radialGradient id="cs{cx}{cy}" cx="{cx}" cy="{cy}" r="{rr}" gradientUnits="userSpaceOnUse">'
                f'<stop offset="0" stop-color="#000" stop-opacity="0"/>'
                f'<stop offset="{stop0:.3f}" stop-color="#000" stop-opacity="0"/>'
                f'<stop offset="{stop0 + 0.001:.3f}" stop-color="#000" stop-opacity="{shadow}"/>'
                f'<stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')

    defs = []
    # Each element is drawn in its own coordinate block, offset in a big canvas.
    blocks = []
    ox = 0

    def place(name, w, h, body, extra_defs=""):
        nonlocal ox
        defs.append(extra_defs)
        blocks.append(f'<g transform="translate({ox},0)">{grp(name, w, h, body)}</g>')
        ox += w + 20

    def vgrad(gid, opacity_top, opacity_bottom):
        return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="#000" stop-opacity="{opacity_top}"/>'
                f'<stop offset="1" stop-color="#000" stop-opacity="{opacity_bottom}"/></linearGradient>')

    def hgrad(gid, o_left, o_right):
        return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0">'
                f'<stop offset="0" stop-color="#000" stop-opacity="{o_left}"/>'
                f'<stop offset="1" stop-color="#000" stop-opacity="{o_right}"/></linearGradient>')

    glass = f'fill="{fill}" fill-opacity="{fill_alpha}"'
    hl = f'stroke="#ffffff" stroke-opacity="{line}" stroke-width="1" fill="none"'
    sep = 'stroke="#000000" stroke-opacity="0.08" stroke-width="1"'

    # top-left (LW x TH)
    cx, cy = P + R, P + R
    body = (f'<rect x="0" y="0" width="{cx}" height="{cy}" fill="url(#cs{cx}{cy})"/>'
            f'<rect x="{cx}" y="0" width="{LW - cx}" height="{P}" fill="url(#tT)"/>'
            f'<rect x="0" y="{cy}" width="{P}" height="{TH - cy}" fill="url(#tlL)"/>'
            f'<path d="M{P},{TH} L{P},{P + R} A{R},{R} 0 0 1 {P + R},{P} L{LW},{P} L{LW},{TH} Z" {glass}/>'
            f'<path d="M{P + 0.5},{TH} L{P + 0.5},{P + R} A{R - 0.5},{R - 0.5} 0 0 1 {P + R},{P + 0.5} L{LW},{P + 0.5}" {hl}/>'
            f'<line x1="{P}" y1="{TH - 0.5}" x2="{LW}" y2="{TH - 0.5}" {sep}/>')
    place("decoration-topleft", LW, TH, body, corner_shadow(cx, cy) + hgrad("tlL", 0, shadow))

    # top (stretched horizontally)
    body = (f'<rect x="0" y="0" width="10" height="{P}" fill="url(#tT)"/>'
            f'<rect x="0" y="{P}" width="10" height="{T}" {glass}/>'
            f'<line x1="0" y1="{P + 0.5}" x2="10" y2="{P + 0.5}" {hl}/>'
            f'<line x1="0" y1="{TH - 0.5}" x2="10" y2="{TH - 0.5}" {sep}/>')
    place("decoration-top", 10, TH, body, vgrad("tT", 0, shadow))

    # top-right (mirror of top-left)
    cx2, cy2 = LW - P - R, P + R   # curve centre (client's right edge is at x = OV)
    body = (f'<rect x="{cx2}" y="0" width="{LW - cx2}" height="{cy2}" fill="url(#cs{cx2}{cy2})"/>'
            f'<rect x="0" y="0" width="{cx2}" height="{P}" fill="url(#tT)"/>'
            f'<rect x="{LW - P}" y="{cy2}" width="{P}" height="{TH - cy2}" fill="url(#trR)"/>'
            f'<path d="M{LW - P},{TH} L{LW - P},{P + R} A{R},{R} 0 0 0 {LW - P - R},{P} L0,{P} L0,{TH} Z" {glass}/>'
            f'<path d="M{LW - P - 0.5},{TH} L{LW - P - 0.5},{P + R} A{R - 0.5},{R - 0.5} 0 0 0 {LW - P - R},{P + 0.5} L0,{P + 0.5}" {hl}/>'
            f'<line x1="0" y1="{TH - 0.5}" x2="{LW - P}" y2="{TH - 0.5}" {sep}/>')
    place("decoration-topright", LW, TH, body, corner_shadow(cx2, cy2) + hgrad("trR", shadow, 0))

    place("decoration-left", LW, 10, f'<rect x="0" y="0" width="{P}" height="10" fill="url(#lL)"/>', hgrad("lL", 0, shadow))
    place("decoration-center", 10, 10, "")
    place("decoration-right", LW, 10, f'<rect x="{OV}" y="0" width="{P}" height="10" fill="url(#rR)"/>', hgrad("rR", shadow, 0))

    # bottom row: client ends at y = OV inside these slices
    def bottom_corner(gid, cx):
        return (f'<radialGradient id="{gid}" cx="{cx}" cy="{OV}" r="{P}" gradientUnits="userSpaceOnUse">'
                f'<stop offset="0" stop-color="#000" stop-opacity="{shadow * 0.8}"/>'
                f'<stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')

    place("decoration-bottomleft", LW, BH,
          f'<rect x="0" y="0" width="{P}" height="{OV}" fill="url(#blL)"/>'
          f'<rect x="0" y="{OV}" width="{P}" height="{P}" fill="url(#blC)"/>'
          f'<rect x="{P}" y="{OV}" width="{LW - P}" height="{P}" fill="url(#blB)"/>',
          hgrad("blL", 0, shadow) + vgrad("blB", shadow * 0.8, 0) + bottom_corner("blC", P))
    place("decoration-bottom", 10, BH, f'<rect x="0" y="{OV}" width="10" height="{P}" fill="url(#bB)"/>',
          vgrad("bB", shadow * 0.8, 0))
    place("decoration-bottomright", LW, BH,
          f'<rect x="{OV}" y="0" width="{P}" height="{OV}" fill="url(#brR)"/>'
          f'<rect x="{OV}" y="{OV}" width="{P}" height="{P}" fill="url(#brC)"/>'
          f'<rect x="0" y="{OV}" width="{OV}" height="{P}" fill="url(#brB)"/>',
          hgrad("brR", shadow, 0) + vgrad("brB", shadow * 0.8, 0) + bottom_corner("brC", OV))
    return defs, blocks


def write_aurorae(name, active, inactive, text_active, text_inactive, inactive_btn):
    d = SHARE / "aurorae/themes" / name
    d.mkdir(parents=True, exist_ok=True)
    defs_a, blocks_a = decoration_svg(*active)
    defs_i, blocks_i = decoration_svg(*inactive)
    # rename inactive ids
    blocks_i = [b.replace('id="decoration-', 'id="decoration-inactive-') for b in blocks_i]
    defs_i = [x.replace('id="', 'id="i_').replace('url(#', 'url(#i_') for x in defs_i]
    blocks_i = [b.replace('url(#', 'url(#i_') for b in blocks_i]
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="900" height="200">'
           f'<defs>{"".join(defs_a)}{"".join(defs_i)}</defs>'
           f'<g>{"".join(blocks_a)}</g>'
           f'<g transform="translate(0,100)">{"".join(blocks_i)}</g></svg>')
    (d / "decoration.svg").write_text(svg)

    buttons = {"close": ("#ff5f57", "#e0443e", "M-2.6,-2.6 L2.6,2.6 M2.6,-2.6 L-2.6,2.6"),
               "minimize": ("#febc2e", "#dea123", "M-3,0 L3,0"),
               "maximize": ("#28c840", "#1aab29", "M-3,0 L3,0 M0,-3 L0,3"),
               "restore": ("#28c840", "#1aab29", "M-2.4,-2.4 L2.4,2.4")}
    for btn, (col, pressed, glyph) in buttons.items():
        parts = []
        for i, (state, c, show) in enumerate([("active", col, False), ("inactive", inactive_btn, False),
                                              ("hover", col, True), ("pressed", pressed, True),
                                              ("deactivated", inactive_btn, False)]):
            g = (f'<path d="{glyph}" transform="translate(7,7)" stroke="#000" stroke-opacity="0.55" '
                 f'stroke-width="1.3" stroke-linecap="round" fill="none"/>' if show else "")
            parts.append(f'<g id="{state}-center" transform="translate({i * 20},0)">'
                         f'<rect width="14" height="14" fill="none"/>'
                         f'<circle cx="7" cy="7" r="6" fill="{c}"/>'
                         f'<circle cx="7" cy="7" r="5.6" fill="none" stroke="#000" stroke-opacity="0.12" stroke-width="0.8"/>{g}</g>')
        (d / f"{btn}.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="14">'
                                      + "".join(parts) + "</svg>")

    (d / f"{name}rc").write_text(f"""[General]
ActiveTextColor={text_active}
InactiveTextColor={text_inactive}
TitleAlignment=Center
TitleVerticalAlignment=Center
Animation=120
UseTextShadow=false
Shadow=true
EnableBlurBehind=true

[Layout]
BorderLeft=0
BorderRight=0
BorderBottom=0
TitleEdgeTop={TE_T}
TitleEdgeBottom={TE_B}
TitleEdgeLeft=12
TitleEdgeRight=12
TitleBorderLeft=8
TitleBorderRight=8
TitleHeight={TITLE}
ButtonWidth=14
ButtonHeight=14
ButtonSpacing=8
ButtonMarginTop=2
ExplicitButtonSpacer=8
PaddingTop={P}
PaddingBottom={P}
PaddingLeft={P}
PaddingRight={P}
""")
    (d / "metadata.desktop").write_text(f"""[Desktop Entry]
Name={name.replace('VortexGlass', 'Vortex Glass ').strip()}
X-KDE-PluginInfo-Name={name}
X-KDE-PluginInfo-Author=VortexOS
X-KDE-PluginInfo-License=GPL-2.0-or-later
""")


if __name__ == "__main__":
    write_icons()
    write_wallpapers()
    write_splash()
    # (fill, alpha, highlight, shadow)
    write_aurorae("VortexGlass", ("#ffffff", 0.66, 0.85, 0.22), ("#faf8ff", 0.50, 0.6, 0.12),
                  "#1e1530", "#8b84a0", "#d9d2ea")
    write_aurorae("VortexGlassDark", ("#0c0914", 0.62, 0.22, 0.45), ("#0a0810", 0.48, 0.12, 0.28),
                  "#f3eeff", "#8e86a6", "#3b3350")
    print("assets written")
