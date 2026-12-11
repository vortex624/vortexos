#!/usr/bin/env python3
"""Writes the Vortex Glass colour schemes (Plasma) and Kvantum widget themes.
Light = white + purple, Dark = black + purple. Re-run after editing PALETTES."""
from pathlib import Path

SHARE = Path(__file__).resolve().parent.parent / "profile/airootfs/usr/share"

PALETTES = {
    "VortexGlass": dict(
        title="Vortex Glass (Light)", dark=False,
        window="250,248,255", view="255,255,255", alt="245,241,255", button="255,255,255",
        header="246,242,255", tooltip="255,255,255", text="30,21,48", inactive="128,118,150",
        accent="124,58,237", accent_alt="109,40,217", link="124,58,237", visited="168,85,247",
        negative="220,38,38", positive="22,163,74", neutral="202,138,4",
        kv=dict(window="#faf8ffc4", base="#ffffffd8", alt="#f5f1ffd8", button="#ffffffa8", light="#ffffff",
                midlight="#f3eeff", dark="#c9bfe0", mid="#e4dcf5", text="#1e1530", dis="#a59cbc",
                highlight="#7c3aed")),
    "VortexGlassDark": dict(
        title="Vortex Glass (Dark)", dark=True,
        window="12,10,18", view="8,7,13", alt="20,16,30", button="30,24,44",
        header="16,13,24", tooltip="24,19,36", text="243,238,255", inactive="142,134,166",
        accent="139,92,246", accent_alt="124,58,237", link="167,139,250", visited="216,180,254",
        negative="248,113,113", positive="74,222,128", neutral="250,204,21",
        kv=dict(window="#0c0912c8", base="#08070dd8", alt="#141020d8", button="#1e182cb0", light="#3a3050",
                midlight="#2a2240", dark="#030205", mid="#1a1526", text="#f3eeff", dis="#7d7594",
                highlight="#8b5cf6")),
}


def colors_file(name, p):
    def block(bg, alt, fg):
        return (f"BackgroundAlternate={alt}\nBackgroundNormal={bg}\nDecorationFocus={p['accent']}\n"
                f"DecorationHover={p['accent']}\nForegroundActive={p['accent']}\n"
                f"ForegroundInactive={p['inactive']}\nForegroundLink={p['link']}\n"
                f"ForegroundNegative={p['negative']}\nForegroundNeutral={p['neutral']}\n"
                f"ForegroundNormal={fg}\nForegroundPositive={p['positive']}\n"
                f"ForegroundVisited={p['visited']}\n")
    comp_bg = "10,8,16" if p["dark"] else "24,18,38"
    return f"""[ColorEffects:Disabled]
Color=56,56,56
ColorAmount=0
ColorEffect=0
ContrastAmount=0.65
ContrastEffect=1
IntensityAmount=0.1
IntensityEffect=2

[ColorEffects:Inactive]
ChangeSelectionColor=true
Color=112,111,110
ColorAmount=0.025
ColorEffect=2
ContrastAmount=0.1
ContrastEffect=2
Enable=false
IntensityAmount=0
IntensityEffect=0

[Colors:Button]
{block(p['button'], p['alt'], p['text'])}
[Colors:Complementary]
{block(comp_bg, '30,24,44', '243,238,255')}
[Colors:Header]
{block(p['header'], p['alt'], p['text'])}
[Colors:Header][Inactive]
{block(p['window'], p['alt'], p['text'])}
[Colors:Selection]
{block(p['accent'], p['accent_alt'], '255,255,255')}
[Colors:Tooltip]
{block(p['tooltip'], p['alt'], p['text'])}
[Colors:View]
{block(p['view'], p['alt'], p['text'])}
[Colors:Window]
{block(p['window'], p['alt'], p['text'])}
[General]
ColorScheme={name}
Name={p['title']}
shadeSortColumn=true
AccentColor={p['accent']}

[KDE]
contrast=4

[WM]
activeBackground={p['header']}
activeBlend={p['text']}
activeForeground={p['text']}
inactiveBackground={p['window']}
inactiveBlend={p['inactive']}
inactiveForeground={p['inactive']}
"""


def kvconfig(name, p):
    c = p["kv"]
    return f"""[%General]
author=VortexOS
comment=Vortex Glass - translucent, blurred widgets ({'black' if p['dark'] else 'white'} + purple)
x11drag=menubar_and_primary_toolbar
alt_mnemonic=true
left_tabs=false
attach_active_tab=false
mirror_doc_tabs=true
group_toolbar_buttons=false
toolbar_item_spacing=1
toolbar_interior_spacing=3
spread_progressbar=true
composite=true
menu_shadow_depth=7
tooltip_shadow_depth=6
splitter_width=1
scroll_width=9
scroll_arrows=false
scroll_min_extent=36
transient_scrollbar=true
slider_width=4
slider_handle_width=20
slider_handle_length=20
check_size=16
progressbar_thickness=5
menubar_mouse_tracking=true
toolbutton_style=0
translucent_windows=true
blurring=true
popup_blurring=true
reduce_window_opacity=24
reduce_menu_opacity=20
contrast=1.00
intensity=1.00
saturation=1.15
respect_DE=true
dark_titlebar={'true' if p['dark'] else 'false'}
menu_separator_height=7
spin_button_width=16
fill_rubberband=false
merge_menubar_with_toolbar=true
small_icon_size=16
large_icon_size=32
button_icon_size=16
toolbar_icon_size=22
combo_as_lineedit=true
animate_states=true
no_inactiveness=false
no_window_pattern=true
popup_shadow_depth=8
layout_spacing=6
layout_margin=9
submenu_overlap=0
tree_branch_line=false
click_behavior=1
opaque=kaffeine,kmplayer,subtitlecomposer,kdenlive,vlc,smplayer,smplayer2,avidemux,kamoso,QtCreator,VirtualBox,VirtualBoxVM,trojita,dragon,digikam,lyx,obs,wine,wine64,waydroid,libreoffice,soffice,firefox,chromium

[GeneralColors]
window.color={c['window']}
base.color={c['base']}
alt.base.color={c['alt']}
button.color={c['button']}
light.color={c['light']}
mid.light.color={c['midlight']}
dark.color={c['dark']}
mid.color={c['mid']}
highlight.color={c['highlight']}
inactive.highlight.color={c['highlight']}90
text.color={c['text']}
window.text.color={c['text']}
button.text.color={c['text']}
disabled.text.color={c['dis']}
tooltip.text.color={c['text']}
highlight.text.color=#ffffff
link.color={c['highlight']}
link.visited.color=#a855f7
progress.indicator.text.color={c['text']}

[Hacks]
transparent_dolphin_view=true
blur_translucent=true
transparent_ktitle_label=true
transparent_menutitle=true
respect_darkness=true
kcapacitybar_as_progressbar=true
iconless_pushbutton=true
disabled_icon_opacity=70
normal_default_pushbutton=true
single_top_toolbar=true
tint_on_mouseover=0
no_selection_tint=true
transparent_arrow_button=true
middle_click_scroll=true
scroll_jump_workaround=true
kinetic_scrolling=false
"""


if __name__ == "__main__":
    for name, p in PALETTES.items():
        (SHARE / "color-schemes" / f"{name}.colors").write_text(colors_file(name, p))
        d = SHARE / "Kvantum" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.kvconfig").write_text(kvconfig(name, p))
    print("themes written")
