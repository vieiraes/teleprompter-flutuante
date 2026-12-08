"""Teleprompter Flutuante — faixa de texto sempre no topo, logo abaixo da webcam.

Lê um arquivo .txt comum e rola o texto sozinho (ou fica parado). Feito para lives
e entrevistas no Linux (X11): o botão "Esconder do compartilhamento" cria uma tela
virtual sem a faixa do teleprompter. Ao compartilhar a tela no Meet, escolha essa tela
e quem assiste não vê o texto.

Formato do .txt:
  # Título da parte ....... aparece pequeno, em amarelo (não é para ler)
  linha em branco ......... separa parágrafos
  qualquer outra linha .... texto para ler

Atalhos globais (funcionam com qualquer janela em foco):
  Ctrl+Alt+Espaço ........... rolar / pausar
  Ctrl+Alt+↑ / ↓ ............ mais rápido / mais devagar
  Ctrl+Alt+← / → ............ voltar / avançar um pouco
  Ctrl+Alt+PgUp / PgDn ...... parte anterior / próxima parte
  Ctrl+Alt+Home ............. voltar ao início
  Ctrl+Alt+H ................ mostrar / esconder a faixa
"""

import json
import os
import shutil
import subprocess
import sys
import threading

from PySide6.QtCore import (
    QElapsedTimer, QFileSystemWatcher, QObject, QPointF, QRectF, QStandardPaths, Qt, QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction, QActionGroup, QColor, QFont, QFontMetricsF, QIcon, QImage, QLinearGradient,
    QPainter, QPen, QPixmap, QTextLayout, QTextOption,
)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QDialogButtonBox, QFileDialog, QGridLayout, QLabel,
    QMenu, QMessageBox, QRadioButton, QSlider, QSystemTrayIcon, QVBoxLayout, QWidget,
)

APP_NAME = "Teleprompter Flutuante"
APP_VERSION = "1.0.0"
APP_ID = "teleprompter-flutuante"
LIVE_MONITOR = "TELA-DA-LIVE"
ACCENT = QColor("#ffc53d")
TEXT_COLORS = {
    "Branco": "#f4f4f5",
    "Cinza claro": "#c9c9cf",
    "Cinza": "#9b9ba3",
    "Creme": "#efe4cc",
    "Amarelo suave": "#f0d895",
}
MIN_W, MIN_H, GRIP = 320, 110, 22
MIN_BG = 0.0        # 0 = sem fundo, só o texto
MIN_TEXT = 0.15
SPEED_MIN, SPEED_MAX = 1, 40
FONT_MIN, FONT_MAX = 18, 120

DEFAULTS = {
    "file": None,
    "x": None, "y": None, "w": None, "h": None,
    "font_size": 40,
    "speed": 8,             # 1–40; em px/s vira speed × font_size × 0,05
    "bg_opacity": 0.8,      # fundo da faixa: 1.0 = preto sólido, 0 = sem fundo
    "text_opacity": 1.0,    # letra: 1.0 = sólida
    "text_color": "Branco",
    "align": "centro",      # "centro" | "esquerda"
    "guide": 0.4,           # altura da linha de leitura (fração da faixa)
    "locked": False,
    "hide_from_share": False,
}

HOTKEYS = [  # (keysym do X11, ação)
    ("space", "play"), ("Up", "faster"), ("Down", "slower"), ("Left", "back"),
    ("Right", "forward"), ("Prior", "prev_section"), ("Next", "next_section"),
    ("Home", "start"), ("h", "toggle_visible"),
]

HELP_TEXT = """<b>Atalhos globais</b> (funcionam com qualquer janela em foco)<br>
Ctrl+Alt+Espaço — rolar / pausar<br>
Ctrl+Alt+↑ / ↓ — mais rápido / mais devagar<br>
Ctrl+Alt+← / → — voltar / avançar um pouco<br>
Ctrl+Alt+PgUp / PgDn — parte anterior / próxima parte<br>
Ctrl+Alt+Home — voltar ao início<br>
Ctrl+Alt+H — mostrar / esconder a faixa<br><br>
<b>Com o mouse em cima da faixa</b><br>
Arrastar — mover · alça no canto inferior direito — redimensionar<br>
Roda — rolar o texto · Ctrl+roda — tamanho da letra<br>
Shift+roda — transparência do fundo · Alt+roda — transparência do texto<br>
Menu → Aparência… — fundo, texto, cor e letra com controles deslizantes<br>
Duplo clique — rolar / pausar · botão direito — menu<br><br>
<b>No arquivo .txt</b><br>
Linha começando com # — título da parte (pequeno, em amarelo)<br>
Linha em branco — separa parágrafos"""


# ---------------------------------------------------------------- config
def config_path():
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)
    return os.path.join(base, APP_ID, "config.json")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(config_path(), encoding="utf-8") as f:
            cfg.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    try:
        cfg["font_size"] = int(clamp(int(cfg["font_size"]), FONT_MIN, FONT_MAX))
        cfg["speed"] = int(clamp(int(cfg["speed"]), SPEED_MIN, SPEED_MAX))
        cfg["bg_opacity"] = round(clamp(float(cfg["bg_opacity"]), MIN_BG, 1.0), 2)
        cfg["text_opacity"] = round(clamp(float(cfg["text_opacity"]), MIN_TEXT, 1.0), 2)
        cfg["guide"] = clamp(float(cfg["guide"]), 0.2, 0.6)
    except (TypeError, ValueError):
        for k in ("font_size", "speed", "bg_opacity", "text_opacity", "guide"):
            cfg[k] = DEFAULTS[k]
    if cfg["text_color"] not in TEXT_COLORS:
        cfg["text_color"] = DEFAULTS["text_color"]
    if cfg["align"] not in ("centro", "esquerda"):
        cfg["align"] = DEFAULTS["align"]
    return cfg


def save_config(cfg):
    path = config_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError as e:
        print(f"[{APP_ID}] não consegui salvar a configuração: {e}", file=sys.stderr)


# ---------------------------------------------------------------- texto
def read_text(path):
    """Lê o .txt aceitando UTF-8 (com ou sem BOM) e o padrão do Windows (cp1252)."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


def parse_blocks(text):
    """Divide o texto em blocos: ("heading", t), ("para", t) e ("gap", "")."""
    blocks = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = line.strip()
        if not s:
            if blocks and blocks[-1][0] != "gap":
                blocks.append(("gap", ""))
        elif s.startswith("#"):
            blocks.append(("heading", s.lstrip("#").strip()))
        else:
            blocks.append(("para", s))
    while blocks and blocks[0][0] == "gap":
        blocks.pop(0)
    while blocks and blocks[-1][0] == "gap":
        blocks.pop()
    return blocks


def wrap(text, font, width):
    layout = QTextLayout(text, font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WordWrap)
    layout.setTextOption(opt)
    lines = []
    layout.beginLayout()
    while True:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        lines.append(text[line.textStart():line.textStart() + line.textLength()].strip())
    layout.endLayout()
    return [t for t in lines if t] or [text]


# ---------------------------------------------------------------- tela virtual (X11)
class LiveMonitor:
    """Cria/remove, via xrandr, uma tela virtual que cobre tudo menos a faixa do teleprompter.

    O GNOME ignora essa tela; ela só aparece para quem lista as telas para capturar
    (Chrome/Meet, OBS). O monitor de verdade continua igual.
    """

    @staticmethod
    def available():
        return QApplication.platformName() == "xcb" and shutil.which("xrandr") is not None

    @staticmethod
    def _run(*args):
        r = subprocess.run(["xrandr", *args], capture_output=True, text=True, timeout=10)
        return r.returncode == 0, (r.stderr or r.stdout).strip()

    @classmethod
    def exists(cls):
        ok, out = cls._run("--listmonitors")
        return ok and LIVE_MONITOR in out

    @classmethod
    def remove(cls):
        if cls.exists():
            cls._run("--delmonitor", LIVE_MONITOR)

    @classmethod
    def create(cls, x, y, w, h, mm_w, mm_h):
        cls.remove()
        geom = f"{w}/{max(1, mm_w)}x{h}/{max(1, mm_h)}+{x}+{y}"
        return cls._run("--setmonitor", LIVE_MONITOR, geom, "none")


# ---------------------------------------------------------------- atalhos globais (X11)
class GlobalHotkeys(QObject):
    triggered = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active = False
        if QApplication.platformName() != "xcb":
            return
        try:
            from Xlib import display  # noqa: F401
        except ImportError:
            return
        self.active = True
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        from Xlib import X, XK, display, error
        try:
            d = display.Display()
        except Exception as e:  # sem acesso ao servidor X
            self.failed.emit(f"Atalhos globais desligados: {e}")
            return
        root = d.screen().root
        base = X.ControlMask | X.Mod1Mask
        # NumLock (Mod2) e CapsLock (Lock) ligados não podem impedir o atalho.
        extras = (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask)
        keymap, busy = {}, []
        for name, action in HOTKEYS:
            kc = d.keysym_to_keycode(XK.string_to_keysym(name))
            if not kc:
                continue
            catch = error.CatchError(error.BadAccess)
            for e in extras:
                root.grab_key(kc, base | e, True, X.GrabModeAsync, X.GrabModeAsync, onerror=catch)
            d.sync()
            if catch.get_error():
                busy.append(name)
            else:
                keymap[kc] = action
        if busy:
            self.failed.emit("Atalhos já usados por outro programa: Ctrl+Alt+" + ", Ctrl+Alt+".join(busy))
        while True:
            ev = d.next_event()
            if ev.type == X.KeyPress and (ev.state & base) == base and not ev.state & X.ShiftMask:
                action = keymap.get(ev.detail)
                if action:
                    self.triggered.emit(action)


def app_icon():
    """Ícone desenhado em código (sem arquivos externos)."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(24, 24, 30))
    p.drawRoundedRect(QRectF(4, 10, 56, 44), 9, 9)
    p.setBrush(ACCENT)
    p.drawPolygon([QPointF(8, 27), QPointF(14, 32), QPointF(8, 37)])
    p.setBrush(QColor("white"))
    for y, w in ((20, 34), (30, 40), (40, 28)):
        p.drawRoundedRect(QRectF(18, y, w, 4), 2, 2)
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------- aparência
class AppearanceDialog(QDialog):
    """Controles deslizantes que mudam a faixa na hora."""

    def __init__(self, tp):
        super().__init__(tp, Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint)
        self.tp = tp
        self.setWindowTitle("Aparência")
        self.setMinimumWidth(380)
        grid = QGridLayout()
        self.sliders = {}
        rows = [
            ("bg", "Fundo", 0, 100, lambda v: tp.set_bg(v / 100), "%"),
            ("text", "Texto", round(MIN_TEXT * 100), 100, lambda v: tp.set_text_opacity(v / 100), "%"),
            ("font", "Letra", FONT_MIN, FONT_MAX, tp.set_font_size, " px"),
        ]
        for r, (key, label, lo, hi, apply, unit) in enumerate(rows):
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(lo, hi)
            value = QLabel()
            value.setMinimumWidth(56)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            def on_change(v, apply=apply, value=value, unit=unit, key=key):
                value.setText("sem fundo" if key == "bg" and v == 0 else f"{v}{unit}")
                apply(v)

            s.valueChanged.connect(on_change)
            grid.addWidget(QLabel(label), r, 0)
            grid.addWidget(s, r, 1)
            grid.addWidget(value, r, 2)
            self.sliders[key] = (s, value)

        grid.addWidget(QLabel("Cor do texto"), len(rows), 0, Qt.AlignmentFlag.AlignTop)
        colors = QVBoxLayout()
        self.color_group = QButtonGroup(self)
        for name in TEXT_COLORS:
            b = QRadioButton(name)
            b.toggled.connect(lambda on, n=name: on and tp.set_text_color(n))
            self.color_group.addButton(b)
            colors.addWidget(b)
        grid.addLayout(colors, len(rows), 1, 1, 2)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close
                                   | QDialogButtonBox.StandardButton.RestoreDefaults)
        buttons.rejected.connect(self.close)
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).setText("Padrão")
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self.restore)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")

        lay = QVBoxLayout(self)
        lay.addLayout(grid)
        hint = QLabel("As mudanças aparecem na faixa na hora e ficam salvas.")
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        lay.addWidget(buttons)

    def sync(self):
        cfg = self.tp.cfg
        for key, v in (("bg", round(cfg["bg_opacity"] * 100)),
                       ("text", round(cfg["text_opacity"] * 100)),
                       ("font", cfg["font_size"])):
            s, value = self.sliders[key]
            s.setValue(v)
            s.valueChanged.emit(s.value())     # atualiza o rótulo mesmo sem mudança
        for b in self.color_group.buttons():
            b.setChecked(b.text() == cfg["text_color"])

    def restore(self):
        for key in ("bg_opacity", "text_opacity", "text_color", "font_size"):
            self.tp.cfg[key] = DEFAULTS[key]
        self.tp.relayout()
        self.tp.schedule_save()
        self.sync()


# ---------------------------------------------------------------- janela
class Teleprompter(QWidget):
    def __init__(self, file_arg=None):
        super().__init__(None)
        self.cfg = load_config()
        self.text_error = None
        self.blocks = []
        self.lines = []           # (tipo, texto, y, altura)
        self.sections = []        # offsets do início de cada parte
        self.max_offset = 0.0
        self.offset = 0.0
        self.target = None        # rolagem suave até este offset
        self.playing = False
        self.hover = False
        self.badge = None
        self._press = None
        self._resizing = None
        self._manual_drag = None
        self._layout_width = None
        self._appearance = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)

        self._save_timer = QTimer(self, singleShot=True, interval=600)
        self._save_timer.timeout.connect(lambda: save_config(self.cfg))
        self._badge_timer = QTimer(self, singleShot=True, interval=1300)
        self._badge_timer.timeout.connect(self._clear_badge)
        self.clock = QElapsedTimer()
        self.anim = QTimer(self, interval=16)
        self.anim.setTimerType(Qt.TimerType.PreciseTimer)
        self.anim.timeout.connect(self.tick)

        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(lambda _p: self._reload_timer.start())
        self._reload_timer = QTimer(self, singleShot=True, interval=300)
        self._reload_timer.timeout.connect(self.reload)

        self.hotkeys = GlobalHotkeys(self)
        self.hotkeys.triggered.connect(self.on_hotkey)
        self.hotkeys.failed.connect(self.notify)

        self.apply_geometry_initial()
        self.setup_tray()

        path = file_arg or self.cfg["file"]
        if path:
            self.load_file(path, quiet=not file_arg)
        if self.cfg["hide_from_share"]:
            QTimer.singleShot(500, lambda: self.set_hide_from_share(True, quiet=True))

    # ---------- geometria ----------
    def screen_rect(self):
        scr = self.screen() or QApplication.primaryScreen()
        return scr.availableGeometry()

    def default_rect(self):
        geo = self.screen_rect()
        w = int(geo.width() * 0.5)
        h = 210
        return geo.center().x() - w // 2, geo.top(), w, h

    def apply_geometry_initial(self):
        c = self.cfg
        if None in (c["x"], c["y"], c["w"], c["h"]):
            x, y, w, h = self.default_rect()
        else:
            x, y, w, h = c["x"], c["y"], max(MIN_W, c["w"]), max(MIN_H, c["h"])
            if not any(s.geometry().contains(x + w // 2, y + h // 2) for s in QApplication.screens()):
                x, y, w, h = self.default_rect()
        self.setGeometry(x, y, w, h)

    def dock_top(self):
        geo = self.screen_rect()
        self.move(geo.center().x() - self.width() // 2, geo.top())

    def moveEvent(self, ev):
        self.cfg["x"], self.cfg["y"] = self.x(), self.y()
        self.schedule_save()
        super().moveEvent(ev)

    def resizeEvent(self, ev):
        self.cfg["w"], self.cfg["h"] = self.width(), self.height()
        self.schedule_save()
        self.relayout()
        super().resizeEvent(ev)

    # ---------- arquivo ----------
    def load_file(self, path, quiet=False):
        path = os.path.abspath(os.path.expanduser(path))
        try:
            text = read_text(path)
        except OSError as e:
            self.text_error = f"Não consegui abrir o arquivo:\n{os.path.basename(path)}"
            if not quiet:
                self.notify(f"Não consegui abrir {path}: {e.strerror}")
            self.blocks = []
            self.relayout()
            return
        old = self.cfg["file"]
        if self.watcher.files():
            self.watcher.removePaths(self.watcher.files())
        self.watcher.addPath(path)
        self.cfg["file"] = path
        self.text_error = None
        self.blocks = parse_blocks(text)
        self.relayout()
        if old != path:
            self.go_start(animate=False)
            self.playing = False
        self.schedule_save()
        self.update()

    def reload(self):
        path = self.cfg["file"]
        if not path:
            return
        # Editores salvam trocando o arquivo; o watcher perde o caminho e precisa voltar.
        if path not in self.watcher.files() and os.path.exists(path):
            self.watcher.addPath(path)
        try:
            self.blocks = parse_blocks(read_text(path))
            self.text_error = None
        except OSError:
            return
        self.relayout()
        self.show_badge("Texto atualizado")

    def open_dialog(self):
        start = os.path.dirname(self.cfg["file"]) if self.cfg["file"] else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir texto", start, "Texto (*.txt *.md);;Todos os arquivos (*)")
        if path:
            self.load_file(path)

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        urls = [u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.load_file(urls[0])

    # ---------- layout do texto ----------
    def body_font(self):
        f = QFont()
        f.setPixelSize(self.cfg["font_size"])
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def head_font(self):
        f = QFont()
        f.setPixelSize(max(12, int(self.cfg["font_size"] * 0.45)))
        f.setWeight(QFont.Weight.Bold)
        f.setCapitalization(QFont.Capitalization.AllUppercase)
        f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 108)
        return f

    def pad(self):
        return max(24, int(self.width() * 0.04))

    def line_h(self):
        return QFontMetricsF(self.body_font()).lineSpacing() * 1.12

    def relayout(self):
        # Mantém a mesma frase na linha de leitura quando muda largura ou letra:
        # conta quantos caracteres já passaram e procura esse ponto no layout novo.
        anchor = None
        if self.lines:
            anchor = sum(len(t) + 1 for _k, t, y, lh in self.lines if y + lh / 2 <= self.offset + 0.5)
        width = max(60, self.width() - 2 * self.pad())
        body, head = self.body_font(), self.head_font()
        lh_b = self.line_h()
        lh_h = QFontMetricsF(head).lineSpacing() * 1.5
        y, lines, sections, pending = 0.0, [], [], False
        for kind, text in self.blocks:
            if kind == "gap":
                y += lh_b * 0.55
                continue
            if kind == "heading":
                for t in wrap(text, head, width):
                    lines.append((kind, t, y, lh_h))
                    y += lh_h
                pending = True
                continue
            if pending:
                sections.append(y)   # para na primeira linha falada da parte
                pending = False
            for t in wrap(text, body, width):
                lines.append((kind, t, y, lh_b))
                y += lh_b
        self.lines, self.sections = lines, sections
        self.max_offset = lines[-1][2] if lines else 0.0
        if anchor is not None:
            seen, new_offset = 0, self.max_offset
            for _k, t, y, _lh in lines:
                if seen >= anchor:
                    new_offset = y
                    break
                seen += len(t) + 1
            self.offset = new_offset
            self.target = None
        self.offset = clamp(self.offset, 0.0, self.max_offset)
        self.update()

    # ---------- rolagem ----------
    def speed_px(self):
        return self.cfg["speed"] * self.cfg["font_size"] * 0.05

    def ensure_ticking(self):
        if not self.anim.isActive():
            self.clock.restart()
            self.anim.start()

    def tick(self):
        dt = min(0.1, self.clock.restart() / 1000.0)
        if self.target is not None:
            self.offset += (self.target - self.offset) * min(1.0, dt * 10)
            if abs(self.target - self.offset) < 0.5:
                self.offset, self.target = self.target, None
        elif self.playing:
            self.offset += self.speed_px() * dt
        if self.offset >= self.max_offset:
            self.offset = self.max_offset
            if self.playing and self.target is None:
                self.playing = False
                self.show_badge("Fim do texto")
        self.offset = max(0.0, self.offset)
        if not self.playing and self.target is None:
            self.anim.stop()
        self.update()

    def scroll_to(self, value, animate=True):
        value = clamp(value, 0.0, self.max_offset)
        if animate:
            self.target = value
            self.ensure_ticking()
        else:
            self.offset, self.target = value, None
            self.update()

    def scroll_by(self, delta):
        base = self.target if self.target is not None else self.offset
        self.scroll_to(base + delta)

    def start_offset(self):
        # Se o texto abre com um título, a primeira frase (e não o título) fica na linha de leitura.
        if self.sections and self.blocks and self.blocks[0][0] == "heading":
            return self.sections[0]
        return 0.0

    def go_start(self, animate=True):
        self.scroll_to(self.start_offset(), animate)

    def toggle_play(self):
        if not self.lines:
            return
        if not self.playing and self.offset >= self.max_offset - 0.5:
            self.go_start(animate=False)       # chegou ao fim: recomeça
        self.playing = not self.playing
        self.show_badge("Rolando" if self.playing else "Pausado")
        if self.playing:
            self.ensure_ticking()

    def jump_section(self, step):
        if not self.sections:
            return
        cur = self.target if self.target is not None else self.offset
        if step > 0:
            nxt = [s for s in self.sections if s > cur + 1]
            if nxt:
                self.scroll_to(nxt[0])
        else:
            prev = [s for s in self.sections if s < cur - self.line_h() * 0.5]
            self.scroll_to(prev[-1] if prev else self.start_offset())

    def change_speed(self, step):
        self.cfg["speed"] = int(clamp(self.cfg["speed"] + step, SPEED_MIN, SPEED_MAX))
        self.show_badge(f"Velocidade {self.cfg['speed']}")
        self.schedule_save()

    def set_speed(self, v):
        self.cfg["speed"] = int(v)
        self.schedule_save()

    def change_font(self, step):
        self.set_font_size(self.cfg["font_size"] + step)
        self.show_badge(f"Letra {self.cfg['font_size']}")

    def set_font_size(self, v):
        self.cfg["font_size"] = int(clamp(v, FONT_MIN, FONT_MAX))
        self.relayout()
        self.schedule_save()

    def set_bg(self, v, hint=False):
        self.cfg["bg_opacity"] = round(clamp(v, MIN_BG, 1.0), 2)
        if hint:
            self.show_badge(f"Fundo {round(self.cfg['bg_opacity'] * 100)}%")
        self.update()
        self.schedule_save()

    def set_text_opacity(self, v, hint=False):
        self.cfg["text_opacity"] = round(clamp(v, MIN_TEXT, 1.0), 2)
        if hint:
            self.show_badge(f"Texto {round(self.cfg['text_opacity'] * 100)}%")
        self.update()
        self.schedule_save()

    def set_text_color(self, name):
        self.cfg["text_color"] = name
        self.update()
        self.schedule_save()

    def open_appearance(self):
        if self._appearance is None:
            self._appearance = AppearanceDialog(self)
        self._appearance.sync()
        self._appearance.show()
        self._appearance.raise_()
        self._appearance.activateWindow()

    def set_align(self, v):
        self.cfg["align"] = v
        self.update()
        self.schedule_save()

    def set_guide(self, v):
        self.cfg["guide"] = v
        self.update()
        self.schedule_save()

    def on_hotkey(self, action):
        {
            "play": self.toggle_play,
            "faster": lambda: self.change_speed(+1),
            "slower": lambda: self.change_speed(-1),
            "back": lambda: self.scroll_by(-2 * self.line_h()),
            "forward": lambda: self.scroll_by(2 * self.line_h()),
            "prev_section": lambda: self.jump_section(-1),
            "next_section": lambda: self.jump_section(+1),
            "start": self.go_start,
            "toggle_visible": self.toggle_visible,
        }[action]()

    # ---------- esconder do compartilhamento ----------
    def live_area(self):
        """Retângulo (em pixels reais) da tela sem a faixa do teleprompter."""
        scr = self.screen() or QApplication.primaryScreen()
        dpr = scr.devicePixelRatio()
        sg = scr.geometry()
        cut = self.geometry().bottom() + 1 - sg.top()
        x, y = round(sg.left() * dpr), round((sg.top() + cut) * dpr)
        w, h = round(sg.width() * dpr), round((sg.height() - cut) * dpr)
        phys = scr.physicalSize()
        mm_w = round(phys.width() * w / (sg.width() * dpr)) if phys.width() else w // 4
        mm_h = round(phys.height() * h / (sg.height() * dpr)) if phys.height() else h // 4
        return x, y, w, h, mm_w, mm_h, round(cut * dpr)

    def set_hide_from_share(self, on, quiet=False):
        if on:
            if not LiveMonitor.available():
                self.notify("Esconder do compartilhamento só funciona no Linux com X11 e xrandr.")
                self.cfg["hide_from_share"] = False
                return
            scr_h = (self.screen() or QApplication.primaryScreen()).geometry().height()
            if self.geometry().bottom() > scr_h * 0.45:
                if not quiet:
                    QMessageBox.warning(
                        self, APP_NAME,
                        "Coloque a faixa no alto da tela antes (menu → Encaixar no alto).\n"
                        "Tudo que está acima do fim da faixa fica de fora do compartilhamento.")
                self.cfg["hide_from_share"] = False
                return
            x, y, w, h, mm_w, mm_h, _cut = self.live_area()
            ok, err = LiveMonitor.create(x, y, w, h, mm_w, mm_h)
            if not ok:
                self.notify(f"Não consegui criar a {LIVE_MONITOR}: {err}")
                self.cfg["hide_from_share"] = False
                return
            self.cfg["hide_from_share"] = True
            self.cfg["locked"] = True      # mexer na faixa deixaria a tela da live errada
            if not quiet:
                self.show_share_help()
        else:
            LiveMonitor.remove()
            self.cfg["hide_from_share"] = False
            if not quiet:
                self.show_badge("Compartilhamento normal")
        self.update()
        self.schedule_save()

    def show_share_help(self):
        *_, cut = self.live_area()
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Icon.Information)
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(
            f"<b>Pronto: a {LIVE_MONITOR} foi criada.</b><br>"
            "Ela é a sua tela inteira sem a faixa do teleprompter. Enquanto essa opção "
            "estiver ligada, a faixa fica travada no lugar.<br><br>"
            "<b>No Google Meet</b><br>"
            "1. Clique em <b>Apresentar</b> (ícone de tela com seta).<br>"
            "2. Escolha a aba <b>Tela inteira</b>.<br>"
            "3. Vão aparecer duas telas. Clique na que <b>não mostra</b> a faixa do teleprompter "
            "na miniatura (a mais baixa).<br>"
            "4. Clique em <b>Compartilhar</b>.<br><br>"
            "<b>No OBS</b> (se a TELA-DA-LIVE não aparecer na lista)<br>"
            "Na fonte <b>Captura de tela</b>: botão direito → <b>Filtros</b> → <b>+</b> → "
            f"<b>Recortar/Preencher</b> → <b>Topo = {cut}</b>.<br><br>"
            "<b>Antes de começar, confira:</b> o que aparece para os outros é o que está "
            "na miniatura. Se a faixa aparecer nela, é a tela errada.")
        box.exec()

    # ---------- desenho ----------
    def paintEvent(self, _ev):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        radius = 14.0
        full = QRectF(0, 0, w, h)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 12, 16, int(255 * self.cfg["bg_opacity"])))
        p.drawRoundedRect(full, radius, radius)

        guide_y = h * self.cfg["guide"]
        lh = self.line_h()

        if self.lines:
            # faixa de leitura
            p.setBrush(QColor(255, 255, 255, 22))
            p.drawRect(QRectF(0, guide_y - lh / 2, w, lh))
            p.drawImage(0, 0, self.render_text(w, h, guide_y, lh))
            # marcadores da linha de leitura
            p.setBrush(ACCENT)
            s = max(6.0, lh * 0.16)
            p.drawPolygon([QPointF(4, guide_y - s), QPointF(4 + s * 1.2, guide_y), QPointF(4, guide_y + s)])
            p.drawPolygon([QPointF(w - 4, guide_y - s), QPointF(w - 4 - s * 1.2, guide_y),
                           QPointF(w - 4, guide_y + s)])
            # progresso
            if self.max_offset > 0:
                p.setBrush(QColor(255, 197, 61, 150))
                p.drawRect(QRectF(radius, h - 3, (w - 2 * radius) * self.offset / self.max_offset, 3))
        else:
            msg = self.text_error or "Botão direito → Abrir texto…\nou arraste um arquivo .txt para cá"
            p.setPen(QColor(220, 220, 228))
            f = QFont()
            f.setPixelSize(int(clamp(h / 9, 13, 22)))
            p.setFont(f)
            p.drawText(full, Qt.AlignmentFlag.AlignCenter, msg)

        self.draw_status(p, w, h)
        p.end()

    def render_text(self, w, h, guide_y, lh):
        dpr = self.devicePixelRatioF()
        img = QImage(int(w * dpr), int(h * dpr), QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        pad = self.pad()
        align = Qt.AlignmentFlag.AlignVCenter | (
            Qt.AlignmentFlag.AlignHCenter if self.cfg["align"] == "centro" else Qt.AlignmentFlag.AlignLeft)
        body, head = self.body_font(), self.head_font()
        alpha = self.cfg["text_opacity"]
        head_color = QColor(ACCENT)
        head_color.setAlphaF(alpha)
        text_color = QColor(TEXT_COLORS[self.cfg["text_color"]])
        top0 = guide_y - lh / 2 - self.offset
        for kind, text, y, line_h in self.lines:
            top = top0 + y
            if top > h:
                break
            if top + line_h < 0:
                continue
            if kind == "heading":
                p.setFont(head)
                p.setPen(head_color)
            else:
                p.setFont(body)
                read = y + line_h <= self.offset + 1      # já passou da linha de leitura
                c = QColor(text_color)
                c.setAlphaF(alpha * (0.47 if read else 1.0))
                p.setPen(c)
            p.drawText(QRectF(pad, top, w - 2 * pad, line_h), align, text)
        # esmaece em cima e embaixo
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.0, QColor(0, 0, 0, 0))
        g.setColorAt(min(0.18, self.cfg["guide"] * 0.5), QColor(0, 0, 0, 255))
        g.setColorAt(0.82, QColor(0, 0, 0, 255))
        g.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        p.fillRect(QRectF(0, 0, w, h), g)
        p.end()
        return img

    def draw_status(self, p, w, h):
        chips = []
        if self.lines and not self.playing:
            chips.append("❚❚")
        if self.cfg["hide_from_share"]:
            chips.append("oculto na live")
        if self.badge:
            chips.insert(0, self.badge)
        f = QFont()
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        x = w - 12
        for text in reversed(chips):          # da direita para a esquerda
            tw = p.fontMetrics().horizontalAdvance(text) + 14
            r = QRectF(x - tw, 8, tw, 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 170))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(ACCENT if text in ("❚❚", "oculto na live") else QColor("white"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
            x -= tw + 6
        if self.hover and not self.cfg["locked"]:
            c = QPointF(w - 8, h - 8)
            for color, width in ((QColor(0, 0, 0, 90), 4), (QColor(255, 255, 255, 200), 2)):
                p.setPen(QPen(color, width))
                for d in (6, 11, 16):
                    p.drawLine(QPointF(c.x() - d, c.y()), QPointF(c.x(), c.y() - d))

    def show_badge(self, text):
        self.badge = text
        self._badge_timer.start()
        self.update()

    def _clear_badge(self):
        self.badge = None
        self.update()

    # ---------- mouse / teclado ----------
    def in_grip(self, pos):
        return pos.x() > self.width() - GRIP and pos.y() > self.height() - GRIP

    def enterEvent(self, _ev):
        self.hover = True
        self.update()

    def leaveEvent(self, _ev):
        self.hover = False
        self.update()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            if self.cfg["locked"]:
                return
            if self.in_grip(ev.position()):
                self._resizing = (ev.globalPosition(), self.width(), self.height())
            else:
                self._press = ev.globalPosition()
        elif ev.button() == Qt.MouseButton.RightButton:
            self.build_menu().exec(ev.globalPosition().toPoint())

    def mouseMoveEvent(self, ev):
        left = ev.buttons() & Qt.MouseButton.LeftButton
        if self._resizing and left:
            start, sw, sh = self._resizing
            d = ev.globalPosition() - start
            self.resize(int(max(MIN_W, sw + d.x())), int(max(MIN_H, sh + d.y())))
            return
        if self._manual_drag is not None and left:
            self.move((ev.globalPosition() - self._manual_drag).toPoint())
            return
        if self._press is not None and left:
            if (ev.globalPosition() - self._press).manhattanLength() > 4:
                self._press = None
                handle = self.windowHandle()
                if not (handle and handle.startSystemMove()):
                    self._manual_drag = ev.globalPosition() - QPointF(self.pos())
            return
        if self.cfg["locked"]:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if self.in_grip(ev.position())
                           else Qt.CursorShape.OpenHandCursor)

    def mouseReleaseEvent(self, _ev):
        self._press = self._resizing = self._manual_drag = None

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._press = None
            self.toggle_play()

    def wheelEvent(self, ev):
        dy = ev.angleDelta().y() or ev.angleDelta().x()
        if not dy:
            return
        up = dy > 0
        mods = ev.modifiers()
        if mods & Qt.KeyboardModifier.ControlModifier:
            self.change_font(+2 if up else -2)
        elif mods & Qt.KeyboardModifier.ShiftModifier:
            self.set_bg(self.cfg["bg_opacity"] + (0.05 if up else -0.05), hint=True)
        elif mods & Qt.KeyboardModifier.AltModifier:
            self.set_text_opacity(self.cfg["text_opacity"] + (0.05 if up else -0.05), hint=True)
        else:
            self.scroll_by(-self.line_h() * dy / 120)

    def keyPressEvent(self, ev):
        k, t = ev.key(), ev.text().lower()
        ctrl = ev.modifiers() & Qt.KeyboardModifier.ControlModifier
        if k == Qt.Key.Key_Q and ctrl:
            self.quit()
        elif k == Qt.Key.Key_O and ctrl:
            self.open_dialog()
        elif k == Qt.Key.Key_Space:
            self.toggle_play()
        elif k == Qt.Key.Key_Up:
            self.change_speed(+1)
        elif k == Qt.Key.Key_Down:
            self.change_speed(-1)
        elif k == Qt.Key.Key_Left:
            self.scroll_by(-2 * self.line_h())
        elif k == Qt.Key.Key_Right:
            self.scroll_by(2 * self.line_h())
        elif k == Qt.Key.Key_PageUp:
            self.jump_section(-1)
        elif k == Qt.Key.Key_PageDown:
            self.jump_section(+1)
        elif k == Qt.Key.Key_Home:
            self.go_start()
        elif t in ("+", "="):
            self.change_font(+2)
        elif t == "-":
            self.change_font(-2)
        elif k == Qt.Key.Key_BracketLeft:
            self.set_bg(self.cfg["bg_opacity"] - 0.1, hint=True)
        elif k == Qt.Key.Key_BracketRight:
            self.set_bg(self.cfg["bg_opacity"] + 0.1, hint=True)
        elif k == Qt.Key.Key_Escape and self.playing:
            self.toggle_play()
        else:
            super().keyPressEvent(ev)

    # ---------- ações ----------
    def schedule_save(self):
        self._save_timer.start()

    def toggle_lock(self):
        if self.cfg["hide_from_share"] and self.cfg["locked"]:
            QMessageBox.information(
                self, APP_NAME,
                "Desligue \"Esconder do compartilhamento\" antes de destravar: "
                "mexer na faixa deixaria a tela da live errada.")
            return
        self.cfg["locked"] = not self.cfg["locked"]
        self.show_badge("Travada" if self.cfg["locked"] else "Destravada")
        self.schedule_save()

    def toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    def notify(self, text):
        print(f"[{APP_ID}] {text}", file=sys.stderr)
        if self.tray:
            self.tray.showMessage(APP_NAME, text, QSystemTrayIcon.MessageIcon.Warning, 6000)

    def quit(self):
        self._save_timer.stop()
        save_config(self.cfg)
        if self.cfg["hide_from_share"] and LiveMonitor.available():
            LiveMonitor.remove()      # a configuração lembra; recria ao abrir de novo
        QApplication.quit()

    # ---------- menus ----------
    def build_menu(self, parent=None):
        menu = QMenu(parent or self)

        def radio_submenu(title, options, current, on_pick):
            sub = menu.addMenu(title)
            group = QActionGroup(sub)
            for label, value in options:
                act = QAction(label, sub, checkable=True, checked=(value == current))
                act.triggered.connect(lambda _=False, v=value: on_pick(v))
                group.addAction(act)
                sub.addAction(act)
            return sub

        menu.addAction("Pausar" if self.playing else "Rolar", self.toggle_play).setEnabled(bool(self.lines))
        menu.addAction("Voltar ao início", self.go_start).setEnabled(bool(self.lines))
        menu.addSeparator()
        menu.addAction("Abrir texto…", self.open_dialog)
        menu.addAction("Recarregar texto", self.reload).setEnabled(bool(self.cfg["file"]))
        menu.addSeparator()

        speeds = sorted({1, 3, 5, 8, 10, 12, 15, 20, 25, 30, 40, self.cfg["speed"]})
        radio_submenu("Velocidade", [(str(s), s) for s in speeds], self.cfg["speed"], self.set_speed)
        sizes = sorted({28, 34, 40, 48, 56, 64, 80, self.cfg["font_size"]})
        radio_submenu("Tamanho da letra", [(str(s), s) for s in sizes],
                      self.cfg["font_size"], self.set_font_size)
        menu.addAction("Aparência… (fundo, texto, cor, letra)", self.open_appearance)
        radio_submenu("Fundo", [("Sem fundo" if p == 0 else f"{p}%", p / 100)
                                for p in (100, 90, 80, 70, 60, 50, 40, 30, 20, 10, 0)],
                      round(self.cfg["bg_opacity"], 1), self.set_bg)
        radio_submenu("Transparência do texto", [(f"{p}%", p / 100) for p in (100, 90, 80, 70, 60, 50, 40, 30)],
                      round(self.cfg["text_opacity"], 1), self.set_text_opacity)
        radio_submenu("Cor do texto", [(n, n) for n in TEXT_COLORS],
                      self.cfg["text_color"], self.set_text_color)
        radio_submenu("Alinhamento", [("Centro", "centro"), ("Esquerda", "esquerda")],
                      self.cfg["align"], self.set_align)
        radio_submenu("Linha de leitura", [("Mais no alto", 0.3), ("Padrão", 0.4), ("No meio", 0.5)],
                      round(self.cfg["guide"], 1), self.set_guide)
        menu.addSeparator()

        act = menu.addAction("Encaixar no alto, abaixo da webcam", self.dock_top)
        act.setEnabled(not self.cfg["locked"])
        act = menu.addAction("Travar posição e tamanho", self.toggle_lock)
        act.setCheckable(True)
        act.setChecked(self.cfg["locked"])
        if LiveMonitor.available():
            act = menu.addAction("Esconder do compartilhamento (Meet/OBS)",
                                 lambda: self.set_hide_from_share(not self.cfg["hide_from_share"]))
            act.setCheckable(True)
            act.setChecked(self.cfg["hide_from_share"])
            if self.cfg["hide_from_share"]:
                menu.addAction("Como compartilhar sem a faixa…", self.show_share_help)
        menu.addSeparator()
        menu.addAction("Atalhos e ajuda", lambda: QMessageBox.information(
            self, f"{APP_NAME} {APP_VERSION}", HELP_TEXT))
        menu.addAction("Sair", self.quit)
        return menu

    def setup_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        tray_menu = QMenu()
        tray_menu.aboutToShow.connect(lambda: self._fill_tray(tray_menu))
        self._tray_menu = tray_menu
        self.tray.setContextMenu(tray_menu)
        self.tray.activated.connect(
            lambda r: self.toggle_visible()
            if r == QSystemTrayIcon.ActivationReason.Trigger else None
        )
        self.tray.show()

    def _fill_tray(self, tray_menu):
        tray_menu.clear()
        tray_menu.addAction("Mostrar / esconder", self.toggle_visible)
        tray_menu.addAction("Pausar" if self.playing else "Rolar", self.toggle_play)
        tray_menu.addAction("Abrir texto…", self.open_dialog)
        tray_menu.addSeparator()
        tray_menu.addAction("Sair", self.quit)


def main():
    QApplication.setApplicationName(APP_ID)
    QApplication.setApplicationDisplayName(APP_NAME)
    QApplication.setDesktopFileName(APP_ID)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())
    file_arg = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
    win = Teleprompter(file_arg)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
