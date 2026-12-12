#!/usr/bin/env python3
"""Vortex Setup - the VortexOS setup manager.

Full-screen, liquid-glass setup manager. Customizes the Vortex Glass desktop
(light/dark, accent, Liquid Glass refraction, blur and transparency, wallpaper,
fonts, icons, window buttons, dock, effects), adds Windows / Android / Linux app
support and Office suites, saves and loads customization profiles, and installs
VortexOS to disk from the live session.
"""
import argparse
import glob
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QProcess, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QIcon, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPalette,
    QPen, QPixmap, QShortcut,
)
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

VERSION = "2.0"
HOME = Path.home()
CFG_DIR = HOME / ".config" / "vortexos"
PROFILE_FILE = CFG_DIR / "profile.json"
IS_LIVE = Path("/run/archiso").is_dir()
WALL_PKG = "/usr/share/wallpapers/VortexGlass"
TASKS = "/usr/local/bin/vortex-tasks"
INSTALLER = "/usr/local/bin/vortex-install"

DEFAULTS = {
    "mode": "dark",
    "accent": "#8b5cf6",
    "liquid_glass": True,
    "blur": 11,
    "noise": 2,
    "window_transparency": 24,
    "menu_transparency": 20,
    "wallpaper": WALL_PKG,
    "font": "Inter",
    "font_size": 10,
    "icon_theme": "auto",
    "buttons": "left",
    "dock_position": "bottom",
    "dock_size": 58,
    "dock_hiding": "none",
    "dock_floating": True,
    "genie": True,
    "wobbly": False,
}

ACCENTS = [("Purple", "#8b5cf6"), ("Violet", "#7c3aed"), ("Lavender", "#a78bfa"), ("Magenta", "#d946ef"),
           ("Pink", "#ec4899"), ("Blue", "#3b82f6"), ("Teal", "#14b8a6"), ("Graphite", "#6b7280")]

THEME = {
    "dark": dict(text="#f3eeff", muted="#b3a9cc", tint=QColor(10, 8, 18, 150), base=QColor(12, 10, 18),
                 edge=QColor(255, 255, 255, 120), field="rgba(255,255,255,0.08)", field_b="rgba(255,255,255,0.14)",
                 hover="rgba(255,255,255,0.10)", dim=QColor(0, 0, 0, 70)),
    "light": dict(text="#1e1530", muted="#5f5675", tint=QColor(255, 255, 255, 120), base=QColor(250, 248, 255),
                  edge=QColor(255, 255, 255, 230), field="rgba(255,255,255,0.55)", field_b="rgba(124,58,237,0.18)",
                  hover="rgba(124,58,237,0.08)", dim=QColor(255, 255, 255, 40)),
}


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
                vals = i.call(method, *args).arguments()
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


def glass_effect_installed():
    return bool(glob.glob("/usr/lib/qt6/plugins/kwin/effects/plugins/*glass*"))


def load_profile():
    s = dict(DEFAULTS)
    try:
        s.update({k: v for k, v in json.loads(PROFILE_FILE.read_text()).items() if k in DEFAULTS})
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

    def mode(self, s):
        """Fast path for the light/dark switch."""
        scheme = self.scheme(s)
        run(["plasma-apply-colorscheme", scheme])
        run(["plasma-apply-colorscheme", "--accent-color", s["accent"]])
        kwrite("kwinrc", ["org.kde.kdecoration2"], "theme", f"__aurorae__svg__{scheme}")
        self.kvantum(s, scheme)
        self.icons(s)
        kwin_reconfigure()

    @staticmethod
    def icons(s):
        theme = s["icon_theme"]
        if theme in ("auto", "breeze", "breeze-dark"):
            theme = "breeze-dark" if s["mode"] == "dark" else "breeze"
        if Path("/usr/lib/plasma-changeicons").exists():
            run(["/usr/lib/plasma-changeicons", theme])
        else:
            kwrite("kdeglobals", ["Icons"], "Theme", theme)

    def appearance(self, s):
        scheme = self.scheme(s)
        run(["plasma-apply-colorscheme", scheme])
        run(["plasma-apply-colorscheme", "--accent-color", s["accent"]])
        kwrite("kwinrc", ["org.kde.kdecoration2"], "library", "org.kde.kwin.aurorae")
        kwrite("kwinrc", ["org.kde.kdecoration2"], "theme", f"__aurorae__svg__{scheme}")
        left = s["buttons"] == "left"
        kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnLeft", "XIA" if left else "M")
        kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnRight", "" if left else "IAX")
        glass = s["liquid_glass"] and glass_effect_installed()
        kwrite("kwinrc", ["Plugins"], "glassEnabled", glass and s["blur"] > 0)
        kwrite("kwinrc", ["Plugins"], "blurEnabled", (not glass) and s["blur"] > 0)
        for grp in ("Effect-blur", "Effect-glass"):
            kwrite("kwinrc", [grp], "BlurStrength", max(1, s["blur"]))
            kwrite("kwinrc", [grp], "NoiseStrength", s["noise"])
        self.kvantum(s, scheme)
        f = f'{s["font"]},{s["font_size"]},-1,5,400,0,0,0,0,0,0,0,0,0,0,1'
        for key in ("font", "menuFont"):
            kwrite("kdeglobals", ["General"], key, f)
        kwrite("kdeglobals", ["General"], "toolBarFont",
               f'{s["font"]},{max(7, s["font_size"] - 1)},-1,5,400,0,0,0,0,0,0,0,0,0,0,1')
        self.icons(s)
        if s["wallpaper"] and Path(s["wallpaper"]).exists():
            run(["plasma-apply-wallpaperimage", s["wallpaper"]])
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
            "link.color": s["accent"],
        }
        for k, v in subs.items():
            text = re.sub(rf"^{re.escape(k)}=.*$", f"{k}={v}", text, flags=re.M)
        dst = HOME / ".config" / "Kvantum" / theme
        dst.mkdir(parents=True, exist_ok=True)
        (dst / f"{theme}.kvconfig").write_text(text)
        (HOME / ".config" / "Kvantum" / "kvantum.kvconfig").write_text(f"[General]\ntheme={theme}\n")
        kwrite("kdeglobals", ["KDE"], "widgetStyle", "kvantum")

    def dock(self, s):
        js = """
var LOC=%s, H=%d, HIDE=%s, FLOAT=%s;
panels().forEach(function(p){
  var w=p.widgets(), dock=false;
  for (var i=0;i<w.length;i++) if (w[i].type=="org.kde.plasma.icontasks") dock=true;
  if (!dock) return;
  p.location=LOC; p.height=H; p.hiding=HIDE; p.floating=FLOAT;
  p.lengthMode="fit"; p.alignment="center";
});
""" % (json.dumps(s["dock_position"]), int(s["dock_size"]), json.dumps(s["dock_hiding"]),
       "true" if s["dock_floating"] else "false")
        plasma_script(js)
        kwrite("kwinrc", ["Plugins"], "magiclampEnabled", s["genie"])
        kwrite("kwinrc", ["Plugins"], "wobblywindowsEnabled", s["wobbly"])
        kwin_reconfigure()

    @staticmethod
    def reset_layout():
        run(["plasma-apply-lookandfeel", "-a", "org.vortexos.glass", "--resetLayout"], timeout=90)

    def all(self, s):
        self.appearance(s)
        self.dock(s)


# ------------------------------------------------------------- liquid glass
class Backdrop(QWidget):
    """Full-screen wallpaper behind everything; supplies a blurred copy that the
    glass panels refract."""

    def __init__(self):
        super().__init__()
        self.mode = "dark"
        self.custom = None
        self._src = QPixmap()
        self._scaled = QPixmap()
        self._blur = QPixmap()

    def set_wallpaper(self, mode, custom=None):
        self.mode, self.custom = mode, custom
        path = None
        if custom and Path(custom).is_file():
            path = custom
        else:
            sub = "images_dark" if mode == "dark" else "images"
            cands = sorted(glob.glob(f"{WALL_PKG}/contents/{sub}/*.jpg")) + \
                sorted(glob.glob(f"{WALL_PKG}/contents/{sub}/*.png"))
            cands = [c for c in cands if "screenshot" not in c]
            path = cands[-1] if cands else None
        self._src = QPixmap(path) if path else QPixmap()
        self._rebuild()
        self.update()
        for w in self.findChildren(Glass):
            w.update()

    def _rebuild(self):
        size = self.size()
        if size.isEmpty():
            return
        if self._src.isNull():
            pm = QPixmap(size)
            pm.fill(THEME[self.mode]["base"])
        else:
            pm = self._src.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x, y = (pm.width() - size.width()) // 2, (pm.height() - size.height()) // 2
            pm = pm.copy(x, y, size.width(), size.height())
        self._scaled = pm
        # cheap, smooth blur: shrink hard, grow back twice
        small = pm.scaled(max(1, size.width() // 14), max(1, size.height() // 14),
                          Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        mid = small.scaled(max(1, size.width() // 4), max(1, size.height() // 4),
                           Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self._blur = mid.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    def blurred(self):
        return self._blur

    def resizeEvent(self, e):
        self._rebuild()
        super().resizeEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        if not self._scaled.isNull():
            p.drawPixmap(0, 0, self._scaled)
        p.fillRect(self.rect(), THEME[self.mode]["dim"])


class Glass(QFrame):
    """A Liquid Glass panel: refracts (lenses) the blurred wallpaper at its edges,
    tints it, and adds a specular rim highlight."""

    def __init__(self, radius=22, edge=18, lens=0.10, parent=None):
        super().__init__(parent)
        self.radius, self.edge, self.lens = radius, edge, lens
        self.setAttribute(Qt.WA_TranslucentBackground)

    def _backdrop(self):
        w = self.parentWidget()
        while w is not None and not isinstance(w, Backdrop):
            w = w.parentWidget()
        return w

    def paintEvent(self, _e):
        bd = self._backdrop()
        if bd is None:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        off = self.mapTo(bd, QPoint(0, 0))
        src = QRectF(off.x(), off.y(), r.width(), r.height())
        blur = bd.blurred()
        theme = THEME[bd.mode]

        outer = QPainterPath()
        outer.addRoundedRect(r, self.radius, self.radius)
        p.setClipPath(outer)
        # Refraction: rings from the rim inwards sample an enlarged area of the
        # backdrop, so content from beyond the edge bends into the glass.
        steps = 6
        for i in range(steps, -1, -1):
            t = i / steps                       # 1 at the rim, 0 inside
            inset = self.edge * (1 - t)
            k = self.lens * (t ** 2.2)
            ring = QPainterPath()
            ring.addRoundedRect(r.adjusted(inset, inset, -inset, -inset),
                                max(2.0, self.radius - inset), max(2.0, self.radius - inset))
            p.save()
            p.setClipPath(ring, Qt.IntersectClip)
            dx, dy = src.width() * k / 2, src.height() * k / 2
            p.drawPixmap(r, blur, src.adjusted(-dx, -dy, dx, dy))
            p.restore()
        p.fillPath(outer, theme["tint"])
        # soft top sheen
        sheen = QLinearGradient(r.topLeft(), QPointF(r.left(), r.top() + min(80.0, r.height() * 0.45)))
        sheen.setColorAt(0, QColor(255, 255, 255, 46 if bd.mode == "dark" else 90))
        sheen.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(outer, sheen)
        p.setClipping(False)
        # specular rim: bright top-left, fading, faint bottom-right
        rim = QLinearGradient(r.topLeft(), r.bottomRight())
        c = theme["edge"]
        rim.setColorAt(0.0, c)
        rim.setColorAt(0.35, QColor(c.red(), c.green(), c.blue(), 20))
        rim.setColorAt(0.7, QColor(c.red(), c.green(), c.blue(), 10))
        rim.setColorAt(1.0, QColor(c.red(), c.green(), c.blue(), int(c.alpha() * 0.55)))
        p.setPen(QPen(rim, 1.4))
        p.drawPath(outer)
        inner = QPainterPath()
        inner.addRoundedRect(r.adjusted(1.5, 1.5, -1.5, -1.5), self.radius - 1.5, self.radius - 1.5)
        p.setPen(QPen(QColor(255, 255, 255, 28), 1))
        p.drawPath(inner)


# --------------------------------------------------------------- task runner
class TaskDialog(QDialog):
    """Runs a queue of commands, showing their output and progress."""
    finished_ok = Signal(bool)

    def __init__(self, parent, title, steps):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 480)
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
        shown = [a for a in args]
        self.log.appendPlainText(f"$ {prog} {' '.join(shown)}\n")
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
        if self.ok:
            self.bar.setValue(100)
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
    f = Glass(radius=20, edge=18, lens=0.16)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(22, 18, 22, 18)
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
    outer.viewport().setAutoFillBackground(False)
    # glass samples the fixed wallpaper, so repaint fully instead of blitting
    outer.verticalScrollBar().valueChanged.connect(lambda _v: outer.viewport().update())
    w = QWidget()
    w.setObjectName("pageBody")
    lay = QVBoxLayout(w)
    lay.setContentsMargins(8, 4, 18, 28)
    lay.setSpacing(16)
    hero = Glass(radius=20, edge=14, lens=0.12)
    hl = QVBoxLayout(hero)
    hl.setContentsMargins(22, 16, 22, 16)
    h = QLabel(title)
    h.setObjectName("h1")
    s = QLabel(subtitle)
    s.setObjectName("muted")
    s.setWordWrap(True)
    hl.addWidget(h)
    hl.addWidget(s)
    lay.addWidget(hero)
    outer.setWidget(w)
    return outer, lay


def slider_row(lo, hi, value, suffix=""):
    row = QHBoxLayout()
    sl = QSlider(Qt.Horizontal)
    sl.setRange(lo, hi)
    sl.setValue(value)
    lab = QLabel(f"{value}{suffix}")
    lab.setMinimumWidth(48)
    sl.valueChanged.connect(lambda v: lab.setText(f"{v}{suffix}"))
    row.addWidget(sl, 1)
    row.addWidget(lab)
    return row, sl


# --------------------------------------------------------------- main window
class SetupWindow(QMainWindow):
    PAGES = [("welcome", "Welcome", "vortexos-logo"),
             ("appearance", "Appearance", "preferences-desktop-theme"),
             ("dock", "Dock & Effects", "preferences-desktop"),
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

        self.backdrop = Backdrop()
        self.setCentralWidget(self.backdrop)
        outer = QHBoxLayout(self.backdrop)
        outer.setContentsMargins(28, 28, 28, 28)
        outer.setSpacing(22)

        # sidebar
        side = Glass(radius=28, edge=26, lens=0.20)
        side.setFixedWidth(270)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 22, 16, 18)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon.fromTheme("vortexos-logo").pixmap(40, 40))
        name = QLabel("Vortex Setup")
        name.setObjectName("brand")
        brand.addWidget(logo)
        brand.addWidget(name, 1)
        sl.addLayout(brand)
        sl.addSpacing(14)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setIconSize(QSize(22, 22))
        sl.addWidget(self.nav, 1)
        ver = QLabel(f"VortexOS · Setup {VERSION}")
        ver.setObjectName("muted")
        sl.addWidget(ver)
        outer.addWidget(side)

        # right column: header bar + pages
        right = QVBoxLayout()
        right.setSpacing(18)
        header = Glass(radius=24, edge=18, lens=0.18)
        header.setFixedHeight(68)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(22, 10, 14, 10)
        self.page_title = QLabel("")
        self.page_title.setObjectName("h2")
        hl.addWidget(self.page_title, 1)
        # always-visible light/dark switch
        self.mode_group = QButtonGroup(self)
        pill = QFrame()
        pill.setObjectName("pill")
        pl = QHBoxLayout(pill)
        pl.setContentsMargins(4, 4, 4, 4)
        pl.setSpacing(4)
        for i, (label, val) in enumerate((("☀  Light", "light"), ("☾  Dark", "dark"))):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setObjectName("seg")
            b.setProperty("val", val)
            b.setCursor(Qt.PointingHandCursor)
            self.mode_group.addButton(b, i)
            pl.addWidget(b)
        self.mode_group.button(0 if self.s["mode"] == "light" else 1).setChecked(True)
        self.mode_group.idClicked.connect(self.toggle_mode)
        hl.addWidget(pill)
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setToolTip("Close Vortex Setup (Esc)")
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close)
        hl.addWidget(close)
        right.addWidget(header)

        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        outer.addLayout(right, 1)

        self.page_index = {}
        for key, label, icon in self.PAGES:
            if key == "install" and not IS_LIVE:
                label = "Installation"
            self.nav.addItem(QListWidgetItem(QIcon.fromTheme(icon), label))
            self.page_index[key] = self.stack.count()
            self.stack.addWidget(getattr(self, f"build_{key}")())
        self.nav.currentRowChanged.connect(self.on_page)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.close)
        QShortcut(QKeySequence("Ctrl+Q"), self, activated=self.close)

        self.apply_app_theme()
        self.nav.setCurrentRow(self.page_index.get(start_page, 0))

    # ------------------------------------------------------------ theming
    def apply_app_theme(self):
        mode = self.s["mode"]
        t = THEME[mode]
        accent = QColor(self.s["accent"])
        pal = QPalette()
        text = QColor(t["text"])
        for role, col in ((QPalette.Window, t["base"]), (QPalette.Base, t["base"]),
                          (QPalette.AlternateBase, t["base"]), (QPalette.Button, t["base"]),
                          (QPalette.WindowText, text), (QPalette.Text, text), (QPalette.ButtonText, text),
                          (QPalette.ToolTipText, text), (QPalette.ToolTipBase, t["base"]),
                          (QPalette.Highlight, accent), (QPalette.HighlightedText, QColor("white")),
                          (QPalette.PlaceholderText, QColor(t["muted"])), (QPalette.Link, accent)):
            pal.setColor(role, col)
        QApplication.instance().setPalette(pal)
        QApplication.instance().setStyleSheet(style_sheet(mode, self.s["accent"]))
        custom = self.s["wallpaper"] if self.s["wallpaper"] and Path(self.s["wallpaper"]).is_file() else None
        self.backdrop.set_wallpaper(mode, custom)

    def toggle_mode(self, idx):
        mode = "light" if idx == 0 else "dark"
        if mode == self.s["mode"]:
            return
        self.s["mode"] = mode
        self.apply_app_theme()
        save_profile(self.s)
        QTimer.singleShot(30, lambda: self.busy(lambda: self.cz.mode(self.s)))

    def on_page(self, i):
        self.stack.setCurrentIndex(i)
        self.page_title.setText(self.nav.item(i).text())
        if i in (self.page_index["apps"], self.page_index["office"]):
            QTimer.singleShot(50, self.refresh_status)

    def go(self, key):
        self.nav.setCurrentRow(self.page_index[key])

    # ------------------------------------------------------------- welcome
    def build_welcome(self):
        w, lay = page("Welcome to VortexOS",
                      "Linux, Windows and Android apps side by side on one liquid-glass desktop. "
                      "Use the switch at the top right to flip between light and dark at any time.")
        grid = QGridLayout()
        grid.setSpacing(16)
        items = [("Make it yours", "Accent colour, Liquid Glass strength, transparency, fonts and wallpaper.",
                  "appearance", "Customize"),
                 ("Dock & effects", "Dock size, position and auto-hide; genie and wobbly window effects.",
                  "dock", "Arrange"),
                 ("Windows & Android apps", "Add Wine + Bottles for .exe programs and Waydroid for Android apps.",
                  "apps", "Add support"),
                 ("Office", "Microsoft 365 web apps, ONLYOFFICE or LibreOffice.", "office", "Choose")]
        if IS_LIVE:
            items.insert(0, ("Install VortexOS", "You are running the live system. Install it next to Windows "
                             "or on its own disk; your customizations come with you.", "install", "Install…"))
        for i, (t, d, key, btn) in enumerate(items):
            f, cl = card(t, d)
            b = QPushButton(btn)
            b.setObjectName("primary" if key == "install" else "")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            cl.addStretch(1)
            cl.addWidget(b, alignment=Qt.AlignLeft)
            f.setMinimumHeight(170)
            grid.addWidget(f, i // 2, i % 2)
        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    # ---------------------------------------------------------- appearance
    def build_appearance(self):
        w, lay = page("Appearance", "Colours, glass and type. Press Apply to update the desktop. "
                                    "Apps you open afterwards pick up the new glass settings.")
        s = self.s

        f, cl = card("Accent colour")
        arow = QHBoxLayout()
        self.accent_btns = []
        for name, col in ACCENTS:
            b = QToolButton()
            b.setToolTip(name)
            b.setCheckable(True)
            b.setFixedSize(34, 34)
            b.setStyleSheet(f"QToolButton{{background:{col};border-radius:17px;border:2px solid transparent}}"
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

        gl = glass_effect_installed()
        f, cl = card("Liquid Glass",
                     "Real refraction: the desktop behind the dock, menus and windows bends at their edges "
                     "like light through glass." if gl else
                     "The refraction effect isn't installed on this system, so panels use frosted blur instead.")
        self.lg = QCheckBox("Liquid Glass refraction")
        self.lg.setChecked(s["liquid_glass"] and gl)
        self.lg.setEnabled(gl)
        cl.addWidget(self.lg)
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
        if gl:
            tune = QPushButton("Fine-tune refraction…")
            tune.clicked.connect(lambda: QProcess.startDetached("systemsettings", ["kcm_kwin_effects"]))
            cl.addWidget(tune, alignment=Qt.AlignLeft)
        lay.addWidget(f)

        f, cl = card("Wallpaper", "Vortex Glass uses the purple swirl, with a light version for light mode "
                                  "and a dark one for dark mode.")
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
        self.icon_combo.addItem("Automatic (follows light/dark)", "auto")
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
        self.apply_app_theme()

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
        self.s.update(liquid_glass=self.lg.isChecked() or not self.lg.isEnabled() and self.s["liquid_glass"],
                      blur=self.blur_sl.value(), noise=self.noise_sl.value(),
                      window_transparency=self.win_tr_sl.value(), menu_transparency=self.menu_tr_sl.value(),
                      wallpaper=self.wall_combo.currentData(), font=self.font_combo.currentFont().family(),
                      font_size=self.font_size.value(), icon_theme=self.icon_combo.currentData(),
                      buttons="left" if self.btn_left.isChecked() else "right")

    def apply_appearance(self):
        self.collect_appearance()
        self.apply_app_theme()
        self.busy(lambda: self.cz.appearance(self.s))
        save_profile(self.s)

    # ---------------------------------------------------------------- dock
    def build_dock(self):
        w, lay = page("Dock & Effects", "VortexOS has no top bar: the menu, apps, system tray and clock all "
                                        "live in one floating glass dock.")
        s = self.s
        f, cl = card("Dock")
        form = QFormLayout()
        self.dock_pos = QComboBox()
        for label, val in (("Bottom", "bottom"), ("Left", "left"), ("Right", "right"), ("Top", "top")):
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
        self.dock_float = QCheckBox("Floating (gap from the screen edge)")
        self.dock_float.setChecked(s["dock_floating"])
        form.addRow("", self.dock_float)
        cl.addLayout(form)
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
        reset = QPushButton("Reset dock")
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
                      genie=self.genie.isChecked(), wobbly=self.wobbly.isChecked())

    def apply_dock(self):
        self.collect_dock()
        self.busy(lambda: self.cz.dock(self.s))
        save_profile(self.s)

    def reset_layout(self):
        if QMessageBox.question(self, "Reset dock",
                                "Put the dock back to the VortexOS default? "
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

        b1 = QPushButton("Set up")
        b1.clicked.connect(lambda: self.run_tasks("Windows Engine", [root_step("windows-engine")]))
        b2 = QPushButton("Open WinBoat")
        b2.clicked.connect(lambda: QProcess.startDetached("winboat", []))
        add("engine", "Windows Engine — for apps Wine can't run",
            "Runs a real, hidden copy of Windows in the background (WinBoat). Heavy Windows programs such as "
            "Adobe apps or Office desktop then open in their own windows on this desktop, next to Linux and "
            "Android apps. Needs virtualization turned on in the BIOS, 8 GB RAM recommended, 32 GB of disk "
            "space and a Windows licence. Windows itself is downloaded from Microsoft during setup.", [b1, b2])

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
                lab = self.status[key]
                lab.setText(("✓ " + yes) if ok else ("○ " + no))
                lab.setProperty("ok", ok)
                lab.style().unpolish(lab)
                lab.style().polish(lab)

        wine, bottles = have("wine"), flat("com.usebottles.bottles")
        show("windows", wine and bottles, "Installed",
             "Wine installed, Bottles not yet" if wine else "Not installed")
        kvm = Path("/dev/kvm").exists()
        wb = have("winboat")
        grp = run(["id", "-nG"])
        in_docker = bool(grp and "docker" in grp.stdout.split())
        if not kvm:
            show("engine", False, "", "Virtualization is off: enable VT-x / AMD-V in your BIOS first")
        elif not wb:
            show("engine", False, "", "WinBoat isn't installed")
        else:
            show("engine", in_docker, "Ready: open WinBoat", "Not set up yet")
        wd = have("waydroid")
        show("android", wd and Path("/var/lib/waydroid/images").is_dir(), "Ready",
             "Installed, Android not downloaded yet" if wd else "Not installed")
        boxes = ""
        if have("distrobox"):
            r = run(["distrobox", "list", "--no-color"], timeout=30)
            if r and r.returncode == 0:
                names = [ln.split("|")[1].strip() for ln in r.stdout.splitlines()[1:] if "|" in ln]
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

        w, lay = page("Install VortexOS", "Install next to Windows (choose which one at startup), into free "
                                          "space, or over a whole disk. Takes about 10–20 minutes.")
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
        self.disk.currentIndexChanged.connect(lambda _i: QTimer.singleShot(50, self.probe_disk))
        self.fs = QComboBox()
        self.fs.addItem("Btrfs — compressed, snapshot-ready (recommended)", "btrfs")
        self.fs.addItem("ext4 — classic", "ext4")
        form.addRow("Filesystem", self.fs)
        cl.addLayout(form)
        lay.addWidget(f)

        f, cl = card("Installation type")
        self.mode_btns = QButtonGroup(self)
        self.rb_along = QRadioButton("Install alongside Windows: keep Windows and choose at startup")
        self.rb_free = QRadioButton("Use free (unallocated) space on this disk")
        self.rb_erase = QRadioButton("Erase the whole disk and install VortexOS")
        for i, rb in enumerate((self.rb_along, self.rb_free, self.rb_erase)):
            self.mode_btns.addButton(rb, i)
            cl.addWidget(rb)
        srow = QHBoxLayout()
        self.shrink_lab = QLabel("Space for VortexOS")
        self.shrink_sl = QSlider(Qt.Horizontal)
        self.shrink_sl.setRange(25, 100)
        self.shrink_sl.setValue(60)
        self.shrink_val = QLabel("60 GB")
        self.shrink_val.setMinimumWidth(170)
        self.shrink_sl.valueChanged.connect(self.update_shrink_label)
        srow.addWidget(self.shrink_lab)
        srow.addWidget(self.shrink_sl, 1)
        srow.addWidget(self.shrink_val)
        cl.addLayout(srow)
        self.disk_info = QLabel("Checking the disk…")
        self.disk_info.setWordWrap(True)
        self.disk_info.setObjectName("muted")
        cl.addWidget(self.disk_info)
        self.mode_btns.idClicked.connect(lambda _i: self.update_mode_ui())
        lay.addWidget(f)
        self.probe = {}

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
        self.install_btn = b
        lay.addWidget(b, alignment=Qt.AlignRight)
        QTimer.singleShot(300, self.probe_disk)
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

    def probe_disk(self):
        disk = self.disk.currentData() if hasattr(self, "disk") else None
        self.probe = {}
        if disk:
            r = run(["sudo", "-n", INSTALLER, "--probe", "--disk", disk], timeout=60)
            try:
                self.probe = json.loads(r.stdout.strip().splitlines()[-1]) if r and r.returncode == 0 else {}
            except (ValueError, IndexError):
                self.probe = {}
        pr = self.probe
        win_ok = bool(pr.get("windows")) and not pr.get("bitlocker") and pr.get("windows_min_gb") is not None
        can_give = int(pr.get("windows_gb", 0)) - int(pr.get("windows_min_gb") or 0) - 10
        win_ok = win_ok and can_give >= 25
        free_ok = int(pr.get("free_gb", 0)) >= 25
        self.rb_along.setEnabled(win_ok)
        self.rb_free.setEnabled(free_ok)
        if win_ok:
            self.shrink_sl.setRange(25, max(25, can_give))
            self.shrink_sl.setValue(min(max(60, 25), can_give))
        lines = []
        if not pr:
            lines.append("Couldn't read this disk's layout. Erasing the whole disk is still possible.")
        else:
            if pr.get("windows"):
                lines.append(f"Windows found ({pr['windows_gb']} GB partition"
                             + (f", at least {pr['windows_min_gb']} GB in use)." if pr.get("windows_min_gb") else ")."))
            if pr.get("bitlocker"):
                lines.append("⚠ BitLocker is on. To install alongside Windows, first turn it off in Windows "
                             "(Settings › Privacy & security › Device encryption).")
            elif pr.get("resize_problem"):
                lines.append("⚠ " + pr["resize_problem"])
            elif pr.get("windows") and can_give < 25:
                lines.append("⚠ Windows doesn't have 35 GB free to share. Free up space in Windows first.")
            if pr.get("free_gb"):
                lines.append(f"{pr['free_gb']} GB of unallocated space.")
            if win_ok:
                lines.append("Back up important files first. Shrinking a drive is safe in normal cases, "
                             "but a power cut during it can lose data.")
        self.disk_info.setText("\n".join(lines))
        for rb in ((self.rb_along if win_ok else None), (self.rb_free if free_ok else None), self.rb_erase):
            if rb is not None:
                rb.setChecked(True)
                break
        self.update_mode_ui()

    def update_shrink_label(self, v):
        pr = self.probe
        if pr.get("windows_gb"):
            self.shrink_val.setText(f"{v} GB  (Windows keeps {pr['windows_gb'] - v} GB)")
        else:
            self.shrink_val.setText(f"{v} GB")

    def update_mode_ui(self):
        along = self.rb_along.isChecked()
        for w in (self.shrink_lab, self.shrink_sl, self.shrink_val):
            w.setVisible(along)
        self.update_shrink_label(self.shrink_sl.value())
        if hasattr(self, "install_btn"):
            self.install_btn.setText("Erase disk and install" if self.rb_erase.isChecked() else "Install VortexOS")
            self.install_btn.setObjectName("danger" if self.rb_erase.isChecked() else "primary")
            self.install_btn.style().unpolish(self.install_btn)
            self.install_btn.style().polish(self.install_btn)

    def install_mode(self):
        if self.rb_along.isChecked():
            return "alongside"
        if self.rb_free.isChecked():
            return "freespace"
        return "erase"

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
            return sorted({ln.split()[0] for ln in lines if ln.endswith("UTF-8")})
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
        mode = self.install_mode()
        if mode == "erase":
            title, msg = "Erase disk?", f"Everything on {self.disk.currentText()} will be permanently erased."
        elif mode == "alongside":
            title = "Shrink Windows?"
            msg = (f"Windows will be shrunk by {self.shrink_sl.value()} GB and VortexOS installed in that space. "
                   "Windows and your files stay; at startup you choose VortexOS or Windows.\n\n"
                   "Make sure you have a backup and the computer is plugged in.")
        else:
            title = "Install in free space?"
            msg = "VortexOS will be installed in the unallocated space. Existing partitions are not touched."
        if QMessageBox.warning(self, title, msg + "\n\nInstall VortexOS?",
                               QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return
        if self.carry.isChecked():
            self.collect_appearance()
            self.collect_dock()
            save_profile(self.s)
        args = [INSTALLER, "--disk", disk, "--user", user, "--fullname", self.fullname.text().strip() or user,
                "--hostname", self.hostname.text().strip(), "--timezone", self.tz.currentText().strip(),
                "--locale", self.locale.currentText().strip(), "--keymap", self.keymap.currentText().strip(),
                "--fs", self.fs.currentData(), "--mode", mode]
        if mode == "alongside":
            args += ["--shrink-gb", str(self.shrink_sl.value())]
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
        self.apply_app_theme()
        self.mode_group.button(0 if self.s["mode"] == "light" else 1).setChecked(True)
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


def style_sheet(mode, accent):
    t = THEME[mode]
    acc = QColor(accent)
    acc_hover = acc.lighter(115).name()
    return f"""
* {{ font-size: 10.5pt; color: {t['text']}; }}
QLabel#h1 {{ font-size: 24pt; font-weight: 700; }}
QLabel#h2 {{ font-size: 15pt; font-weight: 600; }}
QLabel#brand {{ font-size: 15pt; font-weight: 700; }}
QLabel#cardTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#muted, QLabel#status {{ color: {t['muted']}; }}
QLabel#status[ok="true"] {{ color: {'#4ade80' if mode == 'dark' else '#15803d'}; }}
QScrollArea, QWidget#pageBody, QStackedWidget {{ background: transparent; }}
QListWidget#nav {{ background: transparent; border: none; outline: none; }}
QListWidget#nav::item {{ padding: 10px 12px; border-radius: 12px; margin: 2px 0; }}
QListWidget#nav::item:hover {{ background: {t['hover']}; }}
QListWidget#nav::item:selected {{ background: {accent}; color: white; }}
QPushButton {{ padding: 8px 16px; border-radius: 12px; background: {t['field']};
              border: 1px solid {t['field_b']}; }}
QPushButton:hover {{ background: {t['hover']}; border-color: {accent}; }}
QPushButton#primary {{ background: {accent}; color: white; border: none; font-weight: 600; padding: 9px 26px; }}
QPushButton#primary:hover {{ background: {acc_hover}; }}
QPushButton#danger {{ background: #e5484d; color: white; border: none; font-weight: 600; padding: 9px 26px; }}
QFrame#pill {{ background: {t['field']}; border: 1px solid {t['field_b']}; border-radius: 18px; }}
QPushButton#seg {{ border: none; background: transparent; border-radius: 14px; padding: 7px 18px; }}
QPushButton#seg:checked {{ background: {accent}; color: white; font-weight: 600; }}
QPushButton#close {{ border-radius: 18px; min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px;
                    padding: 0; font-size: 12pt; }}
QPushButton#close:hover {{ background: #e5484d; color: white; border: none; }}
QLineEdit, QComboBox, QSpinBox, QFontComboBox {{ background: {t['field']}; border: 1px solid {t['field_b']};
              border-radius: 10px; padding: 6px 10px; }}
QComboBox QAbstractItemView {{ background: {t['base'].name()}; selection-background-color: {accent}; }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {t['field_b']}; }}
QSlider::sub-page:horizontal {{ height: 6px; border-radius: 3px; background: {accent}; }}
QSlider::handle:horizontal {{ width: 20px; height: 20px; margin: -7px 0; border-radius: 10px;
              background: white; border: 1px solid rgba(0,0,0,0.15); }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 18px; height: 18px; background: {t['field']};
              border: 1.5px solid {t['muted']}; }}
QCheckBox::indicator {{ border-radius: 6px; }}
QRadioButton::indicator {{ border-radius: 10px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {accent}; border-color: {accent}; }}
QCheckBox::indicator:disabled {{ background: transparent; border-color: {t['field_b']}; }}
QDialog, QMessageBox {{ background: {t['base'].name()}; }}
QPlainTextEdit {{ background: {t['field']}; border-radius: 10px; }}
QProgressBar {{ border-radius: 6px; background: {t['field_b']}; height: 12px; text-align: center; }}
QProgressBar::chunk {{ border-radius: 6px; background: {accent}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {t['field_b']}; border-radius: 5px; min-height: 40px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""


def ensure_layout_and_profile():
    """First login: make sure the dock exists, re-apply a carried-over profile."""
    n = plasma_script('var n=0;panels().forEach(function(p){p.widgets().forEach(function(w){'
                      'if(w.type=="org.kde.plasma.icontasks")n++})});print(n)')
    if n is not None and str(n).strip() == "0":
        Customizer.reset_layout()
    if PROFILE_FILE.exists():
        QTimer.singleShot(2000, lambda: Customizer().all(load_profile()))


def main():
    ap = argparse.ArgumentParser(description="VortexOS setup manager")
    ap.add_argument("--page", default="welcome", help="welcome|appearance|dock|apps|office|install|system")
    ap.add_argument("--welcome", action="store_true")
    ap.add_argument("--firstlogin", action="store_true")
    ap.add_argument("--windowed", action="store_true", help="open in a window instead of full screen")
    ap.add_argument("--apply-profile", metavar="FILE", help="apply a profile without showing the window")
    args = ap.parse_args()

    app = QApplication(sys.argv)
    app.setApplicationName("Vortex Setup")
    app.setDesktopFileName("vortex-setup")
    app.setStyle("Fusion")   # predictable base for the glass styling

    if args.apply_profile:
        s = dict(DEFAULTS)
        s.update(json.loads(Path(args.apply_profile).read_text()))
        Customizer().all(s)
        save_profile(s)
        return 0

    if args.firstlogin:
        ensure_layout_and_profile()
    win = SetupWindow("welcome" if args.welcome else args.page)
    if args.windowed:
        win.resize(1200, 800)
        win.show()
    else:
        win.showFullScreen()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
