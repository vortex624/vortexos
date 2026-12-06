#!/usr/bin/env python3
"""Vortex Setup - the VortexOS setup manager.

Customizes the Vortex Glass desktop (light/dark, accent, glass blur and
transparency, fonts, icons, window buttons, dock, menu bar, effects), adds
Windows / Android / Linux app support and Office suites, saves and loads
customization profiles, and installs VortexOS to disk from the live session.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog,
    QFileDialog, QFontComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QScrollArea,
    QSlider, QSpinBox, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

try:
    from PySide6.QtDBus import QDBusConnection, QDBusInterface
except ImportError:  # pragma: no cover
    QDBusConnection = QDBusInterface = None

VERSION = "1.0"
HOME = Path.home()
CFG_DIR = HOME / ".config" / "vortexos"
PROFILE_FILE = CFG_DIR / "profile.json"
IS_LIVE = Path("/run/archiso").is_dir()
WALL_PKG = "/usr/share/wallpapers/VortexGlass"
TASKS = "/usr/local/bin/vortex-tasks"
INSTALLER = "/usr/local/bin/vortex-install"

DEFAULTS = {
    "mode": "light",
    "accent": "#3b82f6",
    "blur": 11,
    "noise": 3,
    "window_transparency": 22,
    "menu_transparency": 18,
    "wallpaper": WALL_PKG,
    "font": "Inter",
    "font_size": 10,
    "icon_theme": "breeze",
    "buttons": "left",
    "dock_position": "bottom",
    "dock_size": 58,
    "dock_hiding": "dodgewindows",
    "dock_floating": True,
    "global_menu": True,
    "genie": True,
    "wobbly": False,
}

ACCENTS = [("Blue", "#3b82f6"), ("Purple", "#8b5cf6"), ("Pink", "#ec4899"), ("Red", "#ef4444"),
           ("Orange", "#f97316"), ("Yellow", "#eab308"), ("Green", "#22c55e"), ("Graphite", "#6b7280")]


# --------------------------------------------------------------------- helpers
def have(cmd):
    return shutil.which(cmd) is not None


def run(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def kwrite(file, groups, key, value):
    tool = "kwriteconfig6" if have("kwriteconfig6") else "kwriteconfig5"
    cmd = [tool, "--file", file]
    for g in groups:
        cmd += ["--group", g]
    if isinstance(value, bool):
        cmd += ["--type", "bool"]
        value = "true" if value else "false"
    cmd += ["--key", key, str(value)]
    run(cmd)


def dbus_call(service, path, iface, method, *args):
    if QDBusInterface is not None:
        i = QDBusInterface(service, path, iface, QDBusConnection.sessionBus())
        if i.isValid():
            try:
                reply = i.call(method, *args)
                vals = reply.arguments()
                return vals[0] if vals else ""
            except (TypeError, RuntimeError):
                pass
    if have("qdbus6"):
        r = run(["qdbus6", service, path, f"{iface}.{method}", *[str(a) for a in args]])
        return r.stdout.strip() if r and r.returncode == 0 else None
    return None


def plasma_script(js):
    return dbus_call("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript", js)


def kwin_reconfigure():
    if dbus_call("org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure") is None:
        run(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.KWin", "/KWin",
             "org.kde.KWin.reconfigure"])


def load_profile():
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(PROFILE_FILE.read_text()))
    except (OSError, ValueError):
        pass
    return s


def save_profile(s, path=PROFILE_FILE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(s, indent=2))


# ------------------------------------------------------------ customization
class Customizer:
    """Applies a settings dict to the running Plasma session."""

    @staticmethod
    def scheme(s):
        return "VortexGlassDark" if s["mode"] == "dark" else "VortexGlass"

    def appearance(self, s):
        scheme = self.scheme(s)
        run(["plasma-apply-colorscheme", scheme])
        run(["plasma-apply-colorscheme", "--accent-color", s["accent"]])
        kwrite("kwinrc", ["org.kde.kdecoration2"], "library", "org.kde.kwin.aurorae")
        kwrite("kwinrc", ["org.kde.kdecoration2"], "theme", f"__aurorae__svg__{scheme}")
        if s["buttons"] == "left":
            kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnLeft", "XIA")
            kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnRight", "")
        else:
            kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnLeft", "M")
            kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnRight", "IAX")
        kwrite("kwinrc", ["Plugins"], "blurEnabled", s["blur"] > 0)
        kwrite("kwinrc", ["Effect-blur"], "BlurStrength", max(1, s["blur"]))
        kwrite("kwinrc", ["Effect-blur"], "NoiseStrength", s["noise"])
        self.kvantum(s, scheme)
        f = f'{s["font"]},{s["font_size"]},-1,5,400,0,0,0,0,0,0,0,0,0,0,1'
        for key in ("font", "menuFont"):
            kwrite("kdeglobals", ["General"], key, f)
        kwrite("kdeglobals", ["General"], "toolBarFont",
               f'{s["font"]},{max(7, s["font_size"] - 1)},-1,5,400,0,0,0,0,0,0,0,0,0,0,1')
        if Path("/usr/lib/plasma-changeicons").exists():
            run(["/usr/lib/plasma-changeicons", s["icon_theme"]])
        else:
            kwrite("kdeglobals", ["Icons"], "Theme", s["icon_theme"])
        self.wallpaper(s["wallpaper"])
        kwin_reconfigure()

    @staticmethod
    def kvantum(s, theme):
        src = Path("/usr/share/Kvantum") / theme / f"{theme}.kvconfig"
        if not src.exists():
            return
        text = src.read_text()
        subs = {
            "reduce_window_opacity": s["window_transparency"],
            "reduce_menu_opacity": s["menu_transparency"],
            "translucent_windows": "true" if s["window_transparency"] > 0 else "false",
            "blurring": "true" if s["blur"] > 0 else "false",
            "popup_blurring": "true" if s["blur"] > 0 else "false",
            "highlight.color": s["accent"],
            "inactive.highlight.color": s["accent"] + "90",
        }
        for k, v in subs.items():
            text = re.sub(rf"^{re.escape(k)}=.*$", f"{k}={v}", text, flags=re.M)
        dst = HOME / ".config" / "Kvantum" / theme
        dst.mkdir(parents=True, exist_ok=True)
        (dst / f"{theme}.kvconfig").write_text(text)
        (HOME / ".config" / "Kvantum" / "kvantum.kvconfig").write_text(f"[General]\ntheme={theme}\n")
        kwrite("kdeglobals", ["KDE"], "widgetStyle", "kvantum")

    @staticmethod
    def wallpaper(path):
        if path and Path(path).exists():
            run(["plasma-apply-wallpaperimage", path])

    def dock(self, s):
        js = """
var LOC=%s, H=%d, HIDE=%s, FLOAT=%s;
panels().forEach(function(p){
  var w=p.widgets(), dock=false;
  for (var i=0;i<w.length;i++) if (w[i].type=="org.kde.plasma.icontasks") dock=true;
  if (!dock || p.location=="top") return;
  p.location=LOC; p.height=H; p.hiding=HIDE; p.floating=FLOAT;
  p.lengthMode="fit"; p.alignment="center";
});
""" % (json.dumps(s["dock_position"]), int(s["dock_size"]), json.dumps(s["dock_hiding"]),
       "true" if s["dock_floating"] else "false")
        plasma_script(js)
        has_menu = plasma_script(
            'var n=0;panels().forEach(function(p){if(p.location=="top")n+=p.widgets("org.kde.plasma.appmenu").length});print(n)')
        if not s["global_menu"]:
            plasma_script('panels().forEach(function(p){if(p.location=="top")'
                          'p.widgets("org.kde.plasma.appmenu").forEach(function(w){w.remove()})})')
        elif has_menu is not None and str(has_menu).strip() == "0":
            self.reset_layout()
            QTimer.singleShot(2500, lambda: plasma_script(js))
        kwrite("kwinrc", ["Plugins"], "magiclampEnabled", s["genie"])
        kwrite("kwinrc", ["Plugins"], "wobblywindowsEnabled", s["wobbly"])
        kwin_reconfigure()

    @staticmethod
    def reset_layout():
        run(["plasma-apply-lookandfeel", "-a", "org.vortexos.glass", "--resetLayout"], timeout=90)

    def all(self, s):
        self.appearance(s)
        self.dock(s)


# --------------------------------------------------------------- task runner
class TaskDialog(QDialog):
    """Runs a queue of commands, showing their output and progress."""
    finished_ok = Signal(bool)

    def __init__(self, parent, title, steps):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(720, 460)
        self.steps = list(steps)
        lay = QVBoxLayout(self)
        self.label = QLabel(title)
        self.label.setObjectName("h2")
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setFont(QFont("monospace", 9))
        self.close_btn = QPushButton("Close")
        self.close_btn.setEnabled(False)
        self.close_btn.clicked.connect(self.accept)
        lay.addWidget(self.label)
        lay.addWidget(self.bar)
        lay.addWidget(self.log, 1)
        lay.addWidget(self.close_btn, alignment=Qt.AlignRight)
        self.proc = None
        self.ok = True
        QTimer.singleShot(100, self.next_step)

    def next_step(self):
        if not self.steps:
            return self.done_all()
        prog, args, stdin = self.steps.pop(0)
        self.log.appendPlainText(f"$ {prog} {' '.join(a for a in args)}\n")
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read_output)
        self.proc.finished.connect(self.step_finished)
        self.proc.errorOccurred.connect(lambda e: self.log.appendPlainText(f"Could not start {prog}: {e}"))
        self.proc.start(prog, args)
        if stdin is not None:
            self.proc.waitForStarted(5000)
            self.proc.write(stdin.encode())
            self.proc.closeWriteChannel()

    def read_output(self):
        data = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        for line in re.split(r"[\r\n]+", data):
            if not line:
                continue
            m = re.match(r"##PROGRESS (\d+) (.*)", line)
            if m:
                self.bar.setRange(0, 100)
                self.bar.setValue(int(m.group(1)))
                self.label.setText(m.group(2))
                if "Copying files" in line:
                    continue
            elif line.startswith("##ERROR"):
                self.label.setText("Error: " + line[8:])
            self.log.appendPlainText(line)

    def step_finished(self, code, _status):
        if code != 0:
            self.ok = False
            self.log.appendPlainText(f"\n✗ Step failed (exit code {code}).")
            return self.done_all()
        self.next_step()

    def done_all(self):
        self.bar.setRange(0, 100)
        self.bar.setValue(100 if self.ok else self.bar.value())
        if self.ok:
            self.log.appendPlainText("\n✓ Finished.")
            if not self.label.text().startswith("VortexOS is installed"):
                self.label.setText("Finished")
        self.close_btn.setEnabled(True)
        self.finished_ok.emit(self.ok)

    def closeEvent(self, e):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            e.ignore()
        else:
            super().closeEvent(e)


def root_step(*args):
    return ("pkexec", [TASKS, *args], None)


def user_step(*args):
    return (TASKS, list(args), None)


# ------------------------------------------------------------------ widgets
def card(title, text=None):
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(18, 16, 18, 16)
    t = QLabel(title)
    t.setObjectName("cardTitle")
    lay.addWidget(t)
    if text:
        d = QLabel(text)
        d.setWordWrap(True)
        d.setObjectName("muted")
        lay.addWidget(d)
    return f, lay


def page(title, subtitle):
    outer = QScrollArea()
    outer.setWidgetResizable(True)
    outer.setFrameShape(QFrame.NoFrame)
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(32, 28, 32, 28)
    lay.setSpacing(14)
    h = QLabel(title)
    h.setObjectName("h1")
    s = QLabel(subtitle)
    s.setObjectName("muted")
    s.setWordWrap(True)
    lay.addWidget(h)
    lay.addWidget(s)
    outer.setWidget(w)
    return outer, lay


def slider_row(lo, hi, value, suffix=""):
    row = QHBoxLayout()
    sl = QSlider(Qt.Horizontal)
    sl.setRange(lo, hi)
    sl.setValue(value)
    lab = QLabel(f"{value}{suffix}")
    lab.setMinimumWidth(42)
    sl.valueChanged.connect(lambda v: lab.setText(f"{v}{suffix}"))
    row.addWidget(sl, 1)
    row.addWidget(lab)
    return row, sl


# --------------------------------------------------------------- main window
class SetupWindow(QMainWindow):
    PAGES = [("welcome", "Welcome", "vortexos-logo"),
             ("appearance", "Appearance", "preferences-desktop-theme"),
             ("dock", "Dock & Menu Bar", "preferences-desktop"),
             ("apps", "App Support", "applications-other"),
             ("office", "Office", "applications-office"),
             ("install", "Install VortexOS", "drive-harddisk"),
             ("system", "Profiles & System", "preferences-system")]

    def __init__(self, start_page="welcome"):
        super().__init__()
        self.s = load_profile()
        self.cz = Customizer()
        self.status = {}
        self.setWindowTitle("Vortex Setup")
        self.setWindowIcon(QIcon.fromTheme("vortexos-logo"))
        self.resize(1040, 700)

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFixedWidth(230)
        self.nav.setIconSize(QSize(22, 22))
        self.stack = QStackedWidget()
        h.addWidget(self.nav)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.page_index = {}
        for key, label, icon in self.PAGES:
            if key == "install" and not IS_LIVE:
                label = "Installation"
            item = QListWidgetItem(QIcon.fromTheme(icon), label)
            self.nav.addItem(item)
            self.page_index[key] = self.stack.count()
            self.stack.addWidget(getattr(self, f"build_{key}")())
        self.nav.currentRowChanged.connect(self.on_page)
        self.nav.setCurrentRow(self.page_index.get(start_page, 0))

    def on_page(self, i):
        self.stack.setCurrentIndex(i)
        if i == self.page_index["apps"] or i == self.page_index["office"]:
            QTimer.singleShot(50, self.refresh_status)

    def go(self, key):
        self.nav.setCurrentRow(self.page_index[key])

    # ------------------------------------------------------------- welcome
    def build_welcome(self):
        w, lay = page("Welcome to VortexOS",
                      "Linux, Windows and Android apps side by side on one glass desktop. "
                      "Pick where to start. Everything here can be changed again later.")
        logo = QLabel()
        logo.setPixmap(QIcon.fromTheme("vortexos-logo").pixmap(96, 96))
        lay.insertWidget(0, logo)
        grid = QGridLayout()
        grid.setSpacing(14)
        items = [("Make it yours", "Light or dark, accent colour, glass blur, transparency, fonts and wallpaper.",
                  "appearance", "Customize"),
                 ("Dock & menu bar", "Dock size, position and auto-hide, global menu, genie and wobbly effects.",
                  "dock", "Arrange"),
                 ("Windows & Android apps", "Add Wine + Bottles for .exe programs and Waydroid for Android apps.",
                  "apps", "Add support"),
                 ("Office", "Microsoft 365 web apps, ONLYOFFICE or LibreOffice.", "office", "Choose")]
        if IS_LIVE:
            items.insert(0, ("Install VortexOS", "You are running the live system. Install it to your disk "
                             "when you're ready; your customizations come with you.", "install", "Install…"))
        for i, (t, d, key, btn) in enumerate(items):
            f, cl = card(t, d)
            b = QPushButton(btn)
            b.setObjectName("primary" if key == "install" else "")
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            cl.addStretch(1)
            cl.addWidget(b, alignment=Qt.AlignLeft)
            grid.addWidget(f, i // 2, i % 2)
        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    # ---------------------------------------------------------- appearance
    def build_appearance(self):
        w, lay = page("Appearance", "Colours, glass and type. Press Apply to see the changes. "
                                    "Apps you open after applying pick up the new glass settings.")
        s = self.s

        f, cl = card("Style")
        row = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        for i, (label, val) in enumerate((("☀  Light", "light"), ("☾  Dark", "dark"))):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setObjectName("segment")
            b.setChecked(s["mode"] == val)
            b.setProperty("val", val)
            self.mode_group.addButton(b, i)
            row.addWidget(b)
        row.addStretch(1)
        cl.addLayout(row)
        cl.addWidget(QLabel("Accent colour"))
        arow = QHBoxLayout()
        self.accent_btns = []
        for name, col in ACCENTS:
            b = QToolButton()
            b.setToolTip(name)
            b.setCheckable(True)
            b.setFixedSize(30, 30)
            b.setStyleSheet(f"QToolButton{{background:{col};border-radius:15px;border:2px solid transparent}}"
                            f"QToolButton:checked{{border:3px solid palette(text)}}")
            b.setChecked(col.lower() == s["accent"].lower())
            b.clicked.connect(lambda _=False, c=col: self.set_accent(c))
            self.accent_btns.append((b, col))
            arow.addWidget(b)
        custom = QPushButton("Custom…")
        custom.clicked.connect(self.pick_accent)
        arow.addWidget(custom)
        arow.addStretch(1)
        cl.addLayout(arow)
        lay.addWidget(f)

        f, cl = card("Liquid glass", "How strongly the desktop behind panels, menus and windows is blurred, "
                                     "and how see-through windows and menus are.")
        form = QFormLayout()
        r, self.blur_sl = slider_row(0, 15, s["blur"])
        form.addRow("Blur strength", r)
        r, self.noise_sl = slider_row(0, 10, s["noise"])
        form.addRow("Frost / grain", r)
        r, self.win_tr_sl = slider_row(0, 60, s["window_transparency"], "%")
        form.addRow("Window transparency", r)
        r, self.menu_tr_sl = slider_row(0, 60, s["menu_transparency"], "%")
        form.addRow("Menu transparency", r)
        cl.addLayout(form)
        lay.addWidget(f)

        f, cl = card("Wallpaper")
        wr = QHBoxLayout()
        self.wall_combo = QComboBox()
        for name, path in self.find_wallpapers():
            self.wall_combo.addItem(name, path)
        self.select_combo_data(self.wall_combo, s["wallpaper"], add_if_missing=True)
        browse = QPushButton("Choose image…")
        browse.clicked.connect(self.browse_wallpaper)
        wr.addWidget(self.wall_combo, 1)
        wr.addWidget(browse)
        cl.addLayout(wr)
        lay.addWidget(f)

        f, cl = card("Text, icons & windows")
        form = QFormLayout()
        fr = QHBoxLayout()
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont(s["font"]))
        self.font_size = QSpinBox()
        self.font_size.setRange(7, 18)
        self.font_size.setValue(s["font_size"])
        fr.addWidget(self.font_combo, 1)
        fr.addWidget(self.font_size)
        form.addRow("Font", fr)
        self.icon_combo = QComboBox()
        for t in self.find_icon_themes():
            self.icon_combo.addItem(t, t)
        self.select_combo_data(self.icon_combo, s["icon_theme"], add_if_missing=True)
        form.addRow("Icons", self.icon_combo)
        br = QHBoxLayout()
        self.btn_left = QRadioButton("Left, coloured (macOS style)")
        self.btn_right = QRadioButton("Right (Windows style)")
        (self.btn_left if s["buttons"] == "left" else self.btn_right).setChecked(True)
        br.addWidget(self.btn_left)
        br.addWidget(self.btn_right)
        br.addStretch(1)
        form.addRow("Window buttons", br)
        cl.addLayout(form)
        lay.addWidget(f)

        apply = QPushButton("Apply")
        apply.setObjectName("primary")
        apply.clicked.connect(self.apply_appearance)
        lay.addWidget(apply, alignment=Qt.AlignRight)
        lay.addStretch(1)
        return w

    def set_accent(self, col):
        self.s["accent"] = col
        for b, c in self.accent_btns:
            b.setChecked(c == col)

    def pick_accent(self):
        c = QColorDialog.getColor(QColor(self.s["accent"]), self, "Accent colour")
        if c.isValid():
            self.set_accent(c.name())

    def browse_wallpaper(self):
        p, _ = QFileDialog.getOpenFileName(self, "Choose wallpaper", str(HOME / "Pictures"),
                                           "Images (*.png *.jpg *.jpeg *.webp *.svg)")
        if p:
            self.wall_combo.addItem(Path(p).name, p)
            self.wall_combo.setCurrentIndex(self.wall_combo.count() - 1)

    @staticmethod
    def find_wallpapers():
        out = []
        for base in (Path("/usr/share/wallpapers"), HOME / ".local/share/wallpapers"):
            if base.is_dir():
                for d in sorted(base.iterdir()):
                    if (d / "contents").is_dir():
                        name = d.name
                        try:
                            name = json.loads((d / "metadata.json").read_text())["KPlugin"]["Name"]
                        except (OSError, ValueError, KeyError):
                            pass
                        out.append((name, str(d)))
        out.sort(key=lambda x: (x[1] != WALL_PKG, x[0].lower()))
        return out

    @staticmethod
    def find_icon_themes():
        themes = set()
        for base in (Path("/usr/share/icons"), HOME / ".local/share/icons"):
            if base.is_dir():
                for d in base.iterdir():
                    idx = d / "index.theme"
                    if idx.is_file() and d.name not in ("default", "hicolor", "locolor"):
                        try:
                            txt = idx.read_text(errors="ignore")
                        except OSError:
                            continue
                        if "Directories=" in txt and not (d / "cursors").is_dir():
                            themes.add(d.name)
        return sorted(themes or {"breeze", "breeze-dark"})

    @staticmethod
    def select_combo_data(combo, value, add_if_missing=False):
        i = combo.findData(value)
        if i < 0 and add_if_missing and value:
            combo.addItem(Path(str(value)).name, value)
            i = combo.count() - 1
        if i >= 0:
            combo.setCurrentIndex(i)

    def collect_appearance(self):
        b = self.mode_group.checkedButton()
        self.s.update(mode=b.property("val") if b else "light",
                      blur=self.blur_sl.value(), noise=self.noise_sl.value(),
                      window_transparency=self.win_tr_sl.value(), menu_transparency=self.menu_tr_sl.value(),
                      wallpaper=self.wall_combo.currentData(), font=self.font_combo.currentFont().family(),
                      font_size=self.font_size.value(), icon_theme=self.icon_combo.currentData(),
                      buttons="left" if self.btn_left.isChecked() else "right")

    def apply_appearance(self):
        self.collect_appearance()
        self.busy(lambda: self.cz.appearance(self.s))
        save_profile(self.s)

    # ---------------------------------------------------------------- dock
    def build_dock(self):
        w, lay = page("Dock & Menu Bar", "Arrange the dock and the menu bar, and choose window effects.")
        s = self.s
        f, cl = card("Dock")
        form = QFormLayout()
        self.dock_pos = QComboBox()
        for label, val in (("Bottom", "bottom"), ("Left", "left"), ("Right", "right")):
            self.dock_pos.addItem(label, val)
        self.select_combo_data(self.dock_pos, s["dock_position"])
        form.addRow("Position", self.dock_pos)
        r, self.dock_size = slider_row(32, 110, s["dock_size"], " px")
        form.addRow("Size", r)
        self.dock_hide = QComboBox()
        for label, val in (("Always visible", "none"), ("Hide when a window covers it", "dodgewindows"),
                           ("Auto-hide", "autohide"), ("Windows go below", "windowsgobelow")):
            self.dock_hide.addItem(label, val)
        self.select_combo_data(self.dock_hide, s["dock_hiding"])
        form.addRow("Visibility", self.dock_hide)
        self.dock_float = QCheckBox("Floating glass dock (gap from screen edge)")
        self.dock_float.setChecked(s["dock_floating"])
        form.addRow("", self.dock_float)
        cl.addLayout(form)
        lay.addWidget(f)

        f, cl = card("Menu bar")
        self.global_menu = QCheckBox("Show the active app's menus (File, Edit, View…) in the top menu bar")
        self.global_menu.setChecked(s["global_menu"])
        cl.addWidget(self.global_menu)
        lay.addWidget(f)

        f, cl = card("Effects")
        self.genie = QCheckBox("Genie effect when minimizing windows")
        self.genie.setChecked(s["genie"])
        self.wobbly = QCheckBox("Wobbly windows while dragging")
        self.wobbly.setChecked(s["wobbly"])
        cl.addWidget(self.genie)
        cl.addWidget(self.wobbly)
        lay.addWidget(f)

        row = QHBoxLayout()
        reset = QPushButton("Reset menu bar && dock")
        reset.clicked.connect(self.reset_layout)
        apply = QPushButton("Apply")
        apply.setObjectName("primary")
        apply.clicked.connect(self.apply_dock)
        row.addWidget(reset)
        row.addStretch(1)
        row.addWidget(apply)
        lay.addLayout(row)
        lay.addStretch(1)
        return w

    def collect_dock(self):
        self.s.update(dock_position=self.dock_pos.currentData(), dock_size=self.dock_size.value(),
                      dock_hiding=self.dock_hide.currentData(), dock_floating=self.dock_float.isChecked(),
                      global_menu=self.global_menu.isChecked(), genie=self.genie.isChecked(),
                      wobbly=self.wobbly.isChecked())

    def apply_dock(self):
        self.collect_dock()
        self.busy(lambda: self.cz.dock(self.s))
        save_profile(self.s)

    def reset_layout(self):
        if QMessageBox.question(self, "Reset layout",
                                "Put the menu bar and dock back to the VortexOS default? "
                                "Widgets you added to panels will be removed.") == QMessageBox.Yes:
            self.busy(self.cz.reset_layout)

    # ---------------------------------------------------------------- apps
    def build_apps(self):
        w, lay = page("App Support", "Run Linux, Windows and Android apps at the same time, each in its own "
                                     "window on this desktop. Most of these need an internet connection.")

        def add(key, title, text, controls):
            f, cl = card(title, text)
            st = QLabel("Checking…")
            st.setObjectName("status")
            self.status[key] = st
            row = QHBoxLayout()
            row.addWidget(st)
            row.addStretch(1)
            for c in controls:
                row.addWidget(c)
            cl.addLayout(row)
            lay.addWidget(f)

        b = QPushButton("Install")
        b.clicked.connect(lambda: self.run_tasks("Windows app support", [root_step("windows")]))
        add("windows", "Windows apps — Wine + Bottles",
            "Double-click .exe and .msi files to run them. Bottles keeps each Windows program in its own "
            "tidy environment and installs common runtimes for you. Most desktop programs and many games "
            "work; programs with kernel anti-cheat or drivers do not.", [b])

        self.gapps = QCheckBox("Include Google Play")
        b = QPushButton("Install")
        b.clicked.connect(lambda: self.run_tasks(
            "Android app support", [root_step("android-gapps" if self.gapps.isChecked() else "android")]))
        add("android", "Android apps — Waydroid",
            "A full Android system runs in a container. Android apps get their own windows and launcher "
            "entries. Downloads about 1 GB. Needs Intel or AMD graphics (NVIDIA is not supported by Waydroid).",
            [self.gapps, b])

        self.distro = QComboBox()
        for label, val in (("Ubuntu 24.04", "ubuntu"), ("Fedora", "fedora"), ("Debian", "debian"),
                           ("Arch Linux", "arch")):
            self.distro.addItem(label, val)
        b = QPushButton("Create container")
        b.clicked.connect(lambda: self.run_tasks(
            "Linux container", [user_step(f"container-{self.distro.currentData()}")]))
        add("containers", "Apps from other Linux distros — Distrobox",
            "Install .deb or .rpm apps inside a container; they show up in your app launcher like native apps. "
            "Open it later with:  distrobox enter <name>", [self.distro, b])

        b = QPushButton("Enable")
        b.clicked.connect(lambda: self.run_tasks("Flathub", [root_step("flathub")]))
        add("flathub", "Flathub app store",
            "Thousands of Linux apps in the Discover app store (Spotify, Steam, Zoom, OBS…).", [b])

        b = QPushButton("Install in terminal")
        b.clicked.connect(lambda: QProcess.startDetached("konsole", ["--hold", "-e", TASKS, "aur"]))
        add("aur", "Arch User Repository — yay",
            "Community packages for almost anything else. Installs the yay helper (asks for your password).",
            [b])

        r = QPushButton("Refresh")
        r.clicked.connect(self.refresh_status)
        lay.addWidget(r, alignment=Qt.AlignRight)
        lay.addStretch(1)
        return w

    # -------------------------------------------------------------- office
    def build_office(self):
        w, lay = page("Office", "Choose one or more office suites. Microsoft's desktop Office can't be included "
                                "in an operating system image, so VortexOS offers the next-best options.")

        def add(key, title, text, label, steps):
            f, cl = card(title, text)
            st = QLabel("Checking…")
            st.setObjectName("status")
            self.status[key] = st
            b = QPushButton(label)
            b.clicked.connect(lambda: self.run_tasks(title, steps))
            row = QHBoxLayout()
            row.addWidget(st)
            row.addStretch(1)
            row.addWidget(b)
            cl.addLayout(row)
            lay.addWidget(f)

        add("ms365", "Microsoft 365 (web apps)",
            "Word, Excel, PowerPoint, Outlook, OneNote and Teams as apps in their own windows, with dock and "
            "launcher icons. Sign in with your Microsoft account; files sync with OneDrive. Installs Chromium "
            "if no Chromium-based browser is present.",
            "Add apps", [root_step("browser"), user_step("ms365")])
        add("onlyoffice", "ONLYOFFICE Desktop Editors",
            "Office-style interface with excellent .docx, .xlsx and .pptx compatibility. Works offline.",
            "Install", [root_step("onlyoffice")])
        add("libreoffice", "LibreOffice",
            "Full-featured open-source suite: Writer, Calc, Impress, Draw, Base. Works offline.",
            "Install", [root_step("libreoffice")])
        lay.addStretch(1)
        return w

    def refresh_status(self):
        def flat(app):
            r = run(["flatpak", "info", app], timeout=20)
            return bool(r and r.returncode == 0)

        def show(key, ok, yes, no):
            if key in self.status:
                self.status[key].setText(("✓ " + yes) if ok else ("○ " + no))
                self.status[key].setProperty("ok", ok)
                self.status[key].style().unpolish(self.status[key])
                self.status[key].style().polish(self.status[key])

        wine, bottles = have("wine"), flat("com.usebottles.bottles")
        show("windows", wine and bottles, "Installed",
             "Wine installed, Bottles not yet" if wine else "Not installed")
        wd = have("waydroid")
        show("android", wd and Path("/var/lib/waydroid/images").is_dir(), "Ready",
             "Installed, Android not downloaded yet" if wd else "Not installed")
        boxes = ""
        if have("distrobox"):
            r = run(["distrobox", "list", "--no-color"], timeout=30)
            if r and r.returncode == 0:
                names = [l.split("|")[1].strip() for l in r.stdout.splitlines()[1:] if "|" in l]
                boxes = ", ".join(names)
        show("containers", bool(boxes), f"Containers: {boxes}", "No containers yet")
        r = run(["flatpak", "remotes"], timeout=20)
        show("flathub", bool(r and "flathub" in r.stdout), "Enabled", "Not enabled")
        show("aur", have("yay") or have("paru"), "Installed", "Not installed")
        show("ms365", (HOME / ".local/share/applications/vortex-word.desktop").exists(), "Added", "Not added")
        show("onlyoffice", flat("org.onlyoffice.desktopeditors"), "Installed", "Not installed")
        show("libreoffice", have("libreoffice"), "Installed", "Not installed")

    def run_tasks(self, title, steps):
        dlg = TaskDialog(self, title, steps)
        dlg.finished_ok.connect(lambda _ok: self.refresh_status())
        dlg.exec()

    # ------------------------------------------------------------- install
    def build_install(self):
        if not IS_LIVE:
            w, lay = page("Installation", "VortexOS is installed on this computer.")
            f, cl = card("Keep it fresh", "Update VortexOS and all installed apps.")
            b = QPushButton("Update now")
            b.clicked.connect(lambda: self.run_tasks("System update", [root_step("update")]))
            cl.addWidget(b, alignment=Qt.AlignLeft)
            lay.addWidget(f)
            lay.addStretch(1)
            return w

        w, lay = page("Install VortexOS", "Installs VortexOS to a whole disk. Everything on the chosen disk "
                                          "is erased. Takes about 10–20 minutes.")
        f, cl = card("Disk")
        form = QFormLayout()
        self.disk = QComboBox()
        self.fill_disks()
        rb = QPushButton("Rescan")
        rb.clicked.connect(self.fill_disks)
        dr = QHBoxLayout()
        dr.addWidget(self.disk, 1)
        dr.addWidget(rb)
        form.addRow("Install on", dr)
        self.fs = QComboBox()
        self.fs.addItem("Btrfs — compressed, snapshot-ready (recommended)", "btrfs")
        self.fs.addItem("ext4 — classic", "ext4")
        form.addRow("Filesystem", self.fs)
        cl.addLayout(form)
        lay.addWidget(f)

        f, cl = card("You")
        form = QFormLayout()
        self.fullname = QLineEdit(placeholderText="Your name")
        self.username = QLineEdit(placeholderText="lowercase, no spaces")
        self.fullname.textEdited.connect(self.suggest_username)
        self.pw1 = QLineEdit(echoMode=QLineEdit.Password)
        self.pw2 = QLineEdit(echoMode=QLineEdit.Password)
        self.hostname = QLineEdit("vortexos")
        form.addRow("Full name", self.fullname)
        form.addRow("Username", self.username)
        form.addRow("Password", self.pw1)
        form.addRow("Confirm password", self.pw2)
        form.addRow("Computer name", self.hostname)
        cl.addLayout(form)
        lay.addWidget(f)

        f, cl = card("Region")
        form = QFormLayout()
        self.tz = QComboBox(editable=True)
        self.tz.addItems(self.list_timezones())
        cur = run(["timedatectl", "show", "-p", "Timezone", "--value"])
        self.tz.setCurrentText(cur.stdout.strip() if cur and cur.stdout.strip() else "UTC")
        self.locale = QComboBox(editable=True)
        self.locale.addItems(self.list_locales())
        self.locale.setCurrentText("en_US.UTF-8")
        self.keymap = QComboBox(editable=True)
        self.keymap.addItems(self.list_keymaps())
        self.keymap.setCurrentText("us")
        form.addRow("Time zone", self.tz)
        form.addRow("Language", self.locale)
        form.addRow("Keyboard", self.keymap)
        cl.addLayout(form)
        lay.addWidget(f)

        self.carry = QCheckBox("Bring the customizations I made in this live session")
        self.carry.setChecked(True)
        lay.addWidget(self.carry)
        b = QPushButton("Erase disk and install")
        b.setObjectName("danger")
        b.clicked.connect(self.start_install)
        lay.addWidget(b, alignment=Qt.AlignRight)
        lay.addStretch(1)
        return w

    def fill_disks(self):
        self.disk.clear()
        boot = ""
        src = run(["findmnt", "-no", "SOURCE", "/run/archiso/bootmnt"])
        if src and src.stdout.strip():
            pk = run(["lsblk", "-no", "PKNAME", src.stdout.strip()])
            boot = "/dev/" + pk.stdout.split()[0] if pk and pk.stdout.split() else ""
        r = run(["lsblk", "-J", "-b", "-d", "-o", "NAME,PATH,SIZE,MODEL,TYPE,RO,TRAN"])
        try:
            devs = json.loads(r.stdout)["blockdevices"] if r else []
        except ValueError:
            devs = []
        for d in devs:
            if d.get("type") != "disk" or d.get("ro") in (True, "1") or d["path"] == boot:
                continue
            if d["name"].startswith(("zram", "loop", "sr")):
                continue
            size = int(d.get("size") or 0)
            label = f'{d["path"]}  —  {(d.get("model") or "Disk").strip()}  ({size / 1e9:.0f} GB' \
                    f'{", " + d["tran"].upper() if d.get("tran") else ""})'
            if size < 20e9:
                label += "  — too small (needs 20 GB)"
            self.disk.addItem(label, d["path"] if size >= 20e9 else None)
        if self.disk.count() == 0:
            self.disk.addItem("No suitable disk found", None)

    def suggest_username(self, text):
        if not self.username.isModified():
            u = re.sub(r"[^a-z0-9_-]", "", text.split(" ")[0].lower())[:32]
            self.username.setText(u)

    @staticmethod
    def list_timezones():
        r = run(["timedatectl", "list-timezones", "--no-pager"])
        return r.stdout.split() if r and r.returncode == 0 and r.stdout else ["UTC"]

    @staticmethod
    def list_locales():
        try:
            lines = Path("/usr/share/i18n/SUPPORTED").read_text().splitlines()
            return sorted({l.split()[0] for l in lines if l.endswith("UTF-8")})
        except OSError:
            return ["en_US.UTF-8"]

    @staticmethod
    def list_keymaps():
        r = run(["localectl", "list-keymaps", "--no-pager"])
        return r.stdout.split() if r and r.returncode == 0 and r.stdout else ["us", "uk", "de", "fr", "es"]

    def start_install(self):
        disk = self.disk.currentData()
        user = self.username.text().strip()
        problems = []
        if not disk:
            problems.append("Choose a disk.")
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
            problems.append("Username: lowercase letters, digits, - and _ only.")
        if not self.pw1.text():
            problems.append("Enter a password.")
        elif self.pw1.text() != self.pw2.text():
            problems.append("The passwords don't match.")
        if not re.fullmatch(r"[A-Za-z0-9-]{1,63}", self.hostname.text().strip()):
            problems.append("Computer name: letters, digits and - only.")
        if problems:
            QMessageBox.warning(self, "Check your details", "\n".join(problems))
            return
        if QMessageBox.warning(
                self, "Erase disk?",
                f"Everything on {self.disk.currentText()} will be permanently erased.\n\nInstall VortexOS?",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return
        if self.carry.isChecked():
            self.collect_appearance()
            self.collect_dock()
            save_profile(self.s)
        args = [INSTALLER, "--disk", disk, "--user", user, "--fullname", self.fullname.text().strip() or user,
                "--hostname", self.hostname.text().strip(), "--timezone", self.tz.currentText().strip(),
                "--locale", self.locale.currentText().strip(), "--keymap", self.keymap.currentText().strip(),
                "--fs", self.fs.currentData()]
        if self.carry.isChecked():
            args += ["--copy-config-from", str(HOME)]
        dlg = TaskDialog(self, "Installing VortexOS", [("pkexec", args, self.pw1.text() + "\n")])
        dlg.finished_ok.connect(self.install_done)
        dlg.exec()

    def install_done(self, ok):
        if ok and QMessageBox.question(self, "Installed", "VortexOS is installed. Restart now?") \
                == QMessageBox.Yes:
            run(["systemctl", "reboot"])

    # -------------------------------------------------------------- system
    def build_system(self):
        w, lay = page("Profiles & System", "Save your whole setup as a profile, share it, or load someone "
                                           "else's. A profile holds every setting from Appearance and Dock.")
        f, cl = card("Customization profiles")
        row = QHBoxLayout()
        for label, fn in (("Export…", self.export_profile), ("Import…", self.import_profile),
                          ("Reset to defaults", self.reset_defaults)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        cl.addLayout(row)
        lay.addWidget(f)

        f, cl = card("System")
        row = QHBoxLayout()
        b = QPushButton("Update everything")
        b.clicked.connect(lambda: self.run_tasks("System update", [root_step("update")]))
        b2 = QPushButton("System Settings")
        b2.clicked.connect(lambda: QProcess.startDetached("systemsettings", []))
        b3 = QPushButton("Discover app store")
        b3.clicked.connect(lambda: QProcess.startDetached("plasma-discover", []))
        for x in (b, b2, b3):
            row.addWidget(x)
        row.addStretch(1)
        cl.addLayout(row)
        lay.addWidget(f)

        about = QLabel(f"Vortex Setup {VERSION} · VortexOS is built on Arch Linux and KDE Plasma.")
        about.setObjectName("muted")
        lay.addWidget(about)
        lay.addStretch(1)
        return w

    def export_profile(self):
        self.collect_appearance()
        self.collect_dock()
        p, _ = QFileDialog.getSaveFileName(self, "Export profile", str(HOME / "vortex-profile.json"),
                                           "VortexOS profile (*.json)")
        if p:
            save_profile(self.s, p)

    def import_profile(self):
        p, _ = QFileDialog.getOpenFileName(self, "Import profile", str(HOME), "VortexOS profile (*.json)")
        if not p:
            return
        try:
            data = json.loads(Path(p).read_text())
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Import failed", str(e))
            return
        self.s = dict(DEFAULTS)
        self.s.update({k: v for k, v in data.items() if k in DEFAULTS})
        self.apply_all_and_rebuild()

    def reset_defaults(self):
        if QMessageBox.question(self, "Reset", "Return every VortexOS setting to its default?") \
                == QMessageBox.Yes:
            self.s = dict(DEFAULTS)
            self.apply_all_and_rebuild()

    def apply_all_and_rebuild(self):
        save_profile(self.s)
        self.busy(lambda: self.cz.all(self.s))
        cur = self.nav.currentRow()
        for key in ("appearance", "dock"):
            i = self.page_index[key]
            old = self.stack.widget(i)
            self.stack.removeWidget(old)
            old.deleteLater()
            self.stack.insertWidget(i, getattr(self, f"build_{key}")())
        self.nav.setCurrentRow(cur)
        self.stack.setCurrentIndex(cur)

    # ---------------------------------------------------------------- misc
    def busy(self, fn):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            fn()
        finally:
            QApplication.restoreOverrideCursor()


STYLE = """
* { font-size: 10.5pt; }
QLabel#h1 { font-size: 22pt; font-weight: 600; }
QLabel#h2 { font-size: 13pt; font-weight: 600; }
QLabel#cardTitle { font-size: 12pt; font-weight: 600; }
QLabel#muted { color: palette(placeholder-text); }
QLabel#status { color: palette(placeholder-text); }
QLabel#status[ok="true"] { color: #22a447; }
QFrame#card { background: palette(base); border: 1px solid rgba(128,128,128,0.18); border-radius: 14px; }
QListWidget#nav { background: transparent; border: none; border-right: 1px solid rgba(128,128,128,0.18);
                  padding: 14px 10px; outline: none; }
QListWidget#nav::item { padding: 8px 10px; border-radius: 8px; margin: 1px 0; }
QListWidget#nav::item:selected { background: palette(highlight); color: palette(highlighted-text); }
QPushButton { padding: 6px 14px; border-radius: 8px; }
QPushButton#primary { background: palette(highlight); color: palette(highlighted-text); border: none;
                      font-weight: 600; padding: 7px 20px; }
QPushButton#danger { background: #e5484d; color: white; border: none; font-weight: 600; padding: 7px 20px; }
QPushButton#segment { padding: 8px 22px; }
QPushButton#segment:checked { background: palette(highlight); color: palette(highlighted-text); }
"""


def ensure_layout_and_profile():
    """First login: make sure the menu bar + dock exist, re-apply a carried-over profile."""
    n = plasma_script('print(panels().filter(function(p){return p.location=="top"}).length)')
    if n is not None and str(n).strip() == "0":
        Customizer.reset_layout()
    if PROFILE_FILE.exists():
        QTimer.singleShot(2000, lambda: Customizer().all(load_profile()))


def main():
    ap = argparse.ArgumentParser(description="VortexOS setup manager")
    ap.add_argument("--page", default="welcome", help="welcome|appearance|dock|apps|office|install|system")
    ap.add_argument("--welcome", action="store_true")
    ap.add_argument("--firstlogin", action="store_true")
    ap.add_argument("--apply-profile", metavar="FILE", help="apply a profile without showing the window")
    args = ap.parse_args()

    app = QApplication(sys.argv)
    app.setApplicationName("Vortex Setup")
    app.setDesktopFileName("vortex-setup")
    app.setStyleSheet(STYLE)

    if args.apply_profile:
        s = dict(DEFAULTS)
        s.update(json.loads(Path(args.apply_profile).read_text()))
        Customizer().all(s)
        save_profile(s)
        return 0

    if args.firstlogin:
        ensure_layout_and_profile()
    win = SetupWindow("welcome" if args.welcome else args.page)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
