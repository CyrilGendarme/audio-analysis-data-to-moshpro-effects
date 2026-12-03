"""
Launcher: pick a scenario / outputs, then start and stop the app with one click.

    python launcher.py

Runs main.py as a child process with the chosen settings (environment variables,
see README), shows its log, and remembers your choices in .launcher.json.
"""

import json
import os
import queue
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import traceback
import uuid
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# Shared UI kit lives in the libs/tkinter-ui-kit git submodule. Make it importable
# even when it was not pip-installed (pip install -e libs/tkinter-ui-kit).
_UI_KIT_DIR = ROOT / "libs" / "tkinter-ui-kit"
if _UI_KIT_DIR.is_dir() and str(_UI_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(_UI_KIT_DIR))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor  # noqa: E402
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox,  # noqa: E402
                             QFileDialog, QGridLayout, QGroupBox, QHBoxLayout,
                             QLabel, QLineEdit, QMainWindow, QMessageBox,
                             QPushButton, QRadioButton, QSpinBox, QVBoxLayout,
                             QWidget)
from qt_ui_kit import LogView, apply_theme, call_later, dim_label, set_variant  # noqa: E402
from qt_ui_kit.theme import (DANGER, FG_DIM, SPACE_MD, SPACE_SM, SPACE_XS,  # noqa: E402
                             SUCCESS, WARNING)

from src.app.child_process import bind_to_this_process, child_popen_kwargs  # noqa: E402
SETTINGS_FILE = ROOT / ".launcher.json"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

SCENARIOS = {
    "MoshPro only": (True, False, False),
    "MoshPro + video stream": (True, True, False),
    "Video + lights (no MoshPro)": (False, True, True),
    "Everything": (True, True, True),
}
CUSTOM = "Custom"

DESTINATIONS = {
    "SRT: OBS/ffmpeg connect to this PC (port)": "srt",
    "UDP: send to an address (host:port)": "udp",
    "Record to a file": "file",
    "Custom ffmpeg URL": "url",
    "No stream (screen only)": "none",
}

SCREEN_OFF, SCREEN_WINDOW = "Off", "Preview window (this screen)"

# Log colour for lines from the Pi agent: the kit has no blue/cyan "source" token.
PI_LOG_COLOUR = "#66CCFF"

DEFAULTS = {
    "scenario": "MoshPro only", "midi": True, "video": False, "lights": False,
    "effects_config": "configA", "tonality_config": "config_1",
    "api_host": "127.0.0.1", "api_port": "8768",
    "video_source": "plasma", "video_image": "", "video_renderer": "auto", "video_size": "auto",
    "video_fps": "auto", "video_destination": "SRT: OBS/ffmpeg connect to this PC (port)",
    "video_target": "9000",
    "video_screen": SCREEN_OFF, "video_screen_fullscreen": True,
    "lights_host": "", "lights_count": "60", "lights_simulate": False,
}


def list_dirs(path: Path):
    return sorted(d.name for d in path.iterdir() if d.is_dir() and not d.name.startswith(("_", "."))) if path.exists() else []


def list_py(path: Path):
    return sorted(f.stem for f in path.glob("*.py") if not f.name.startswith("_")) if path.exists() else []


class _Field:
    """get()/set() access to one setting's widget (stands in for the Tk variable)."""

    def __init__(self, getter, setter):
        self.get, self.set = getter, setter


def _tone(label: QLabel, colour: str):
    """Colour-only label tone with a theme token (kit roles also change the font)."""
    label.setStyleSheet(f"color: {colour};")


def _chars(widget: QWidget, n: int):
    """Fixed width of about `n` characters, like the Tk `width=` option."""
    widget.setFixedWidth(widget.fontMetrics().averageCharWidth() * n + 32)
    return widget


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # No packet is sent; picks the LAN interface
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class Launcher(QMainWindow):
    LOG_MAX_LINES = 3000

    def __init__(self):
        super().__init__()
        self.root = self  # the main window (was the Tk root)
        self.setWindowTitle("Audio Analysis → Effects")
        self.setMinimumSize(760, 640)
        self.proc = None
        self.agent = None
        self.stop_file = str(Path(tempfile.gettempdir()) / f"audio-effects-stop-{uuid.uuid4().hex}")
        self.log_queue = queue.Queue()
        self.vars = {}
        self._settings = {**DEFAULTS, **self._load_settings()}
        self._applying_scenario = False
        self._build()
        self._on_scenario()
        self._refresh_visibility()
        call_later(100, self._drain_log)
        call_later(500, self._check_api)

    # ------------------------------------------------------------------ UI

    def _line_edit(self, key, width):
        entry = _chars(QLineEdit(str(self._settings[key])), width)
        self.vars[key] = _Field(entry.text, lambda v: entry.setText(str(v)))
        return entry

    def _combobox(self, key, values, width, editable=True):
        combo = QComboBox()
        combo.setEditable(editable)
        if editable:
            combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.addItems(values)
        _chars(combo, width)
        if editable:
            setter = combo.setEditText
        else:
            def setter(v, combo=combo):
                index = combo.findText(str(v))
                if index < 0:  # a readonly Tk combobox could still show any value
                    combo.addItem(str(v))
                    index = combo.count() - 1
                combo.setCurrentIndex(index)
        self.vars[key] = _Field(combo.currentText, setter)
        setter(str(self._settings[key]))
        return combo

    def _checkbox(self, key, text):
        box = QCheckBox(text)
        box.setChecked(bool(self._settings[key]))
        self.vars[key] = _Field(box.isChecked, lambda v: box.setChecked(bool(v)))
        return box

    @staticmethod
    def _hrow(*widgets, spacing=SPACE_XS):
        row = QHBoxLayout()
        row.setSpacing(spacing)
        for widget in widgets:
            if isinstance(widget, int):
                row.addSpacing(widget)
            else:
                row.addWidget(widget)
        row.addStretch(1)
        return row

    @staticmethod
    def _grid(box):
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(SPACE_MD)
        grid.setVerticalSpacing(SPACE_XS)
        return grid

    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        main = QVBoxLayout(central)
        main.setContentsMargins(SPACE_MD + SPACE_SM, SPACE_MD, SPACE_MD + SPACE_SM, SPACE_MD)
        main.setSpacing(SPACE_SM)

        # Scenario
        box = QGroupBox("Scenario")
        main.addWidget(box)
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        self._scenario_group = QButtonGroup(box)
        self._scenario_buttons = {}
        radios = []
        for name in list(SCENARIOS) + [CUSTOM]:
            radio = QRadioButton(name)
            self._scenario_group.addButton(radio)
            self._scenario_buttons[name] = radio
            radios.append(radio)
        layout.addLayout(self._hrow(*radios, spacing=SPACE_MD))

        def get_scenario():
            return next((n for n, b in self._scenario_buttons.items() if b.isChecked()), "")

        def set_scenario(name):
            if name in self._scenario_buttons:
                self._scenario_buttons[name].setChecked(True)

        self.vars["scenario"] = _Field(get_scenario, set_scenario)
        set_scenario(self._settings["scenario"])
        self._scenario_group.buttonClicked.connect(lambda _b: self._on_scenario())  # user clicks only
        outputs = []
        for key, label in (("midi", "MoshPro (MIDI)"), ("video", "Video"), ("lights", "LED lights")):
            check = self._checkbox(key, label)
            check.clicked.connect(lambda _checked=False: self._on_output_toggle())  # user clicks only
            outputs.append(check)
        layout.addLayout(self._hrow(*outputs, spacing=SPACE_MD))

        # General
        box = QGroupBox("Mappings && analysis app")  # "&&": a single "&" is a Qt mnemonic
        main.addWidget(box)
        grid = self._grid(box)
        self._combo(grid, 0, "Effects config", "effects_config", list_dirs(ROOT / "visual_effects_configs"))
        self._combo(grid, 1, "Tonality config", "tonality_config", list_py(ROOT / "tonality_configs"))
        grid.addWidget(QLabel("Analysis API"), 2, 0)
        self.api_status = QLabel("●  checking…")
        _tone(self.api_status, FG_DIM)
        api = self._hrow(self._line_edit("api_host", 16), QLabel(":"), self._line_edit("api_port", 6))
        api.insertSpacing(3, SPACE_MD)
        api.insertWidget(4, self.api_status)
        grid.addLayout(api, 2, 1)
        grid.setColumnStretch(1, 1)

        # Video
        self.video_box = box = QGroupBox("Video")
        main.addWidget(box)
        grid = self._grid(box)
        grid.setColumnStretch(1, 1)
        grid.addWidget(QLabel("Source"), 0, 0)
        browse = QPushButton("Browse…")
        browse.clicked.connect(lambda _checked=False: self._pick_image())
        grid.addLayout(self._hrow(self._combobox("video_source", ["plasma", "gradient", "image"], 10, editable=False),
                                  self._line_edit("video_image", 38), browse), 0, 1)
        self._combo(grid, 1, "Renderer", "video_renderer", ["auto", "gpu", "cpu"], width=10)
        grid.addWidget(QLabel("Size / fps"), 2, 0)
        grid.addLayout(self._hrow(
            self._combobox("video_size", ["auto", "1280x720", "1920x1080", "2560x1440", "3840x2160"], 11),
            self._combobox("video_fps", ["auto", "30", "50", "60"], 6),
            dim_label("(auto: GPU 1080p60, CPU 720p30)")), 2, 1)
        grid.addWidget(QLabel("Destination"), 3, 0)
        destination = self._combobox("video_destination", list(DESTINATIONS), 40, editable=False)
        target = self._line_edit("video_target", 26)
        pick = _chars(QPushButton("…"), 3)
        pick.clicked.connect(lambda _checked=False: self._pick_record_file())
        grid.addLayout(self._hrow(destination, target, pick), 3, 1)
        self.video_hint = QLabel("")
        _tone(self.video_hint, SUCCESS)
        grid.addWidget(self.video_hint, 4, 1)
        grid.addWidget(QLabel("Show on screen"), 5, 0)
        self.screen_combo = self._combobox("video_screen", [], 40, editable=False)
        refresh = _chars(QPushButton("↻"), 3)
        refresh.clicked.connect(lambda _checked=False: self._refresh_screens())
        grid.addLayout(self._hrow(self.screen_combo, refresh,
                                  self._checkbox("video_screen_fullscreen", "Fullscreen on displays")), 5, 1)
        screens_help = dim_label("HDMI / USB-C / projector screens appear as Display 2, 3… (↻ after plugging one in)."
                                 "  In the video window: F = fullscreen, Esc = windowed.")
        screens_help.setWordWrap(True)
        grid.addWidget(screens_help, 6, 1)
        self._refresh_screens()
        destination.currentTextChanged.connect(lambda *_: self._update_hint())
        target.textChanged.connect(lambda *_: self._update_hint())

        # Lights
        self.lights_box = box = QGroupBox("LED lights (Raspberry Pi)")
        main.addWidget(box)
        grid = self._grid(box)
        count = _chars(QSpinBox(), 6)
        count.setRange(1, 2000)
        try:
            count.setValue(int(self._settings["lights_count"]))
        except (TypeError, ValueError):
            count.setValue(int(DEFAULTS["lights_count"]))
        self.vars["lights_count"] = _Field(lambda: str(count.value()), lambda v: count.setValue(int(v)))
        grid.addLayout(self._hrow(QLabel("Pi address"), self._line_edit("lights_host", 18), SPACE_MD,
                                  QLabel("LEDs"), count, SPACE_MD,
                                  self._checkbox("lights_simulate", "Simulate the Pi on this PC (no hardware)")), 0, 0)

        # Buttons
        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, SPACE_XS, 0, SPACE_XS)
        row.setSpacing(SPACE_SM)
        self.start_btn = QPushButton("▶  Start")
        set_variant(self.start_btn, "accent")
        self.start_btn.clicked.connect(lambda _checked=False: self.start())
        self.stop_btn = QPushButton("■  Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(lambda _checked=False: self.stop())
        self.preview_btn = QPushButton("Preview video")
        self.preview_btn.clicked.connect(lambda _checked=False: self.preview())
        self.status = QLabel("Stopped")
        _tone(self.status, FG_DIM)
        for widget in (self.start_btn, self.stop_btn, self.preview_btn):
            row.addWidget(widget)
        row.addStretch(1)
        row.addWidget(self.status)
        main.addWidget(self.buttons)

        # Log (kit LogView; `self.log` is the underlying read-only QPlainTextEdit)
        self.log_frame = LogView(height=14, wrap=False, max_lines=self.LOG_MAX_LINES)
        self.log = self.log_frame.text
        main.addWidget(self.log_frame, 1)

    def _combo(self, grid, row, label, key, values, width=20):
        grid.addWidget(QLabel(label), row, 0)
        grid.addLayout(self._hrow(self._combobox(key, values, width)), row, 1)

    def _refresh_visibility(self):
        self.video_box.setVisible(bool(self.vars["video"].get()))
        self.lights_box.setVisible(bool(self.vars["lights"].get()))
        self.preview_btn.setEnabled(bool(self.vars["video"].get()))
        self._update_hint()

    def _on_scenario(self):
        name = self.vars["scenario"].get()
        if name in SCENARIOS:
            self._applying_scenario = True
            for key, value in zip(("midi", "video", "lights"), SCENARIOS[name]):
                self.vars[key].set(value)
            self._applying_scenario = False
        self._refresh_visibility()

    def _on_output_toggle(self):
        current = tuple(self.vars[k].get() for k in ("midi", "video", "lights"))
        match = next((n for n, combo in SCENARIOS.items() if combo == current), CUSTOM)
        self.vars["scenario"].set(match)
        self._refresh_visibility()

    def _pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Base image", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff);;All files (*)")
        if path:
            self.vars["video_image"].set(path)
            self.vars["video_source"].set("image")

    def _refresh_screens(self):
        """List monitors (in a child process: keeps SDL out of the GUI process)."""
        choices = [SCREEN_OFF, SCREEN_WINDOW]
        try:
            out = subprocess.run(
                [sys.executable, "-c", "import json; from src.video.display import list_displays; "
                 "print(json.dumps(list_displays()))"],
                cwd=ROOT, capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW,
            ).stdout.strip().splitlines()
            for d in json.loads(out[-1]) if out else []:
                primary = ", main" if d["index"] == 0 else ""
                choices.append(f"Display {d['index'] + 1}: {d['name']} ({d['width']}x{d['height']}{primary})")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        current = self.vars["video_screen"].get()
        self.screen_combo.clear()
        self.screen_combo.addItems(choices)
        if current not in choices:
            # Keep the same display number if its name changed; else turn the screen output off
            number = current.split(":")[0]
            current = next((c for c in choices if c.split(":")[0] == number), SCREEN_OFF)
        self.vars["video_screen"].set(current)

    def _screen_setting(self) -> str:
        """VIDEO_DISPLAY value for the chosen screen: "", "window" or the display number."""
        choice = self.vars["video_screen"].get()
        if choice == SCREEN_WINDOW:
            return "window"
        if choice.startswith("Display "):
            return choice.split(":")[0].split()[1]
        return ""

    def _pick_record_file(self):
        if DESTINATIONS[self.vars["video_destination"].get()] == "file":
            path, _ = QFileDialog.getSaveFileName(self, "Record to", "", "MPEG-TS (*.ts);;MP4 (*.mp4);;MKV (*.mkv)")
            if path:
                if not Path(path).suffix:
                    path += ".ts"  # Tk defaultextension
                self.vars["video_target"].set(path)

    def _update_hint(self):
        try:
            url = self._video_url()
        except ValueError as e:
            self.video_hint.setText(str(e))
            _tone(self.video_hint, DANGER)
            return
        mode = DESTINATIONS[self.vars["video_destination"].get()]
        if mode == "none":
            self.video_hint.setText("No network stream: choose a screen below")
            _tone(self.video_hint, FG_DIM)
            return
        if mode == "srt":
            port = self.vars["video_target"].get().strip() or "9000"
            text = f"OBS Media Source / ffplay: srt://127.0.0.1:{port}  (other machines: srt://{local_ip()}:{port})"
        elif mode == "udp":
            text = f"Viewer reads: udp://@:{url.split(':')[-1].split('?')[0]}"
        else:
            text = f"→ {url}"
        self.video_hint.setText(text)
        _tone(self.video_hint, SUCCESS)

    # ------------------------------------------------------------------ settings → environment

    def _video_url(self) -> str:
        mode = DESTINATIONS[self.vars["video_destination"].get()]
        target = self.vars["video_target"].get().strip()
        if mode == "none":
            return "none"
        if mode == "srt":
            port = target or "9000"
            if not port.isdigit():
                raise ValueError("SRT: enter a port number, e.g. 9000")
            return f"srt://0.0.0.0:{port}?mode=listener&latency=50000&pkt_size=1316"
        if mode == "udp":
            if ":" not in target:
                raise ValueError("UDP: enter host:port, e.g. 192.168.1.30:9000")
            return f"udp://{target}?pkt_size=1316"
        if mode == "file":
            if not target:
                raise ValueError("Choose a file to record to (… button)")
            return target
        if not target:
            raise ValueError("Enter an ffmpeg output URL")
        return target

    def _environment(self) -> dict:
        v = {k: var.get() for k, var in self.vars.items()}
        if not (v["midi"] or v["video"] or v["lights"]):
            raise ValueError("Pick at least one output")
        env = dict(os.environ, PYTHONUNBUFFERED="1", STOP_FILE=self.stop_file,
                   EFFECTS_CONFIG=v["effects_config"], TONALITY_CONFIG=v["tonality_config"],
                   MOSHPRO_API_HOST=v["api_host"], MOSHPRO_API_PORT=v["api_port"],
                   MIDI_ENABLED="1" if v["midi"] else "0",
                   VIDEO_ENABLED="1" if v["video"] else "0",
                   LIGHTS_HOST="")
        for key in ("VIDEO_SIZE", "VIDEO_FPS", "VIDEO_DISPLAY", "VIDEO_DISPLAY_FULLSCREEN"):
            env.pop(key, None)
        if v["video"]:
            if v["video_source"] == "image":
                if not v["video_image"] or not Path(v["video_image"]).exists():
                    raise ValueError("Choose an image file for the video source")
                env["VIDEO_SOURCE"] = v["video_image"]
            else:
                env["VIDEO_SOURCE"] = v["video_source"]
            env["VIDEO_RENDERER"] = v["video_renderer"]
            env["VIDEO_OUTPUT"] = self._video_url()
            screen = self._screen_setting()
            if env["VIDEO_OUTPUT"] == "none" and not screen:
                raise ValueError("The video goes nowhere: choose a stream destination or a screen")
            if screen:
                env["VIDEO_DISPLAY"] = screen
                # The preview window opens as a window (F = fullscreen); monitors follow the checkbox
                fullscreen = v["video_screen_fullscreen"] and screen != "window"
                env["VIDEO_DISPLAY_FULLSCREEN"] = "1" if fullscreen else "0"
            if v["video_size"] not in ("", "auto"):
                env["VIDEO_SIZE"] = v["video_size"]
            if v["video_fps"] not in ("", "auto"):
                env["VIDEO_FPS"] = v["video_fps"]
        if v["lights"]:
            host = "127.0.0.1" if v["lights_simulate"] else v["lights_host"].strip()
            if not host:
                raise ValueError("Enter the Raspberry Pi's address (or tick Simulate)")
            env.update(LIGHTS_HOST=host, LIGHTS_COUNT=v["lights_count"])
        return env

    # ------------------------------------------------------------------ processes

    def start(self):
        if self.proc is not None:
            return
        try:
            env = self._environment()
        except ValueError as e:
            QMessageBox.warning(self, "Check the settings", str(e))
            return
        self._save_settings()
        self._clear_log()
        self._remove_stop_file()
        if self.vars["lights"].get() and self.vars["lights_simulate"].get():
            self.agent = self._spawn(
                [sys.executable, str(ROOT / "pi_agent" / "led_agent.py"), "--simulate", "--bind", "127.0.0.1",
                 "--leds", self.vars["lights_count"].get()], "pi", dict(os.environ, PYTHONUNBUFFERED="1"))
        self.proc = self._spawn([sys.executable, str(ROOT / "main.py")], "app", env)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status.setText("Running")
        _tone(self.status, SUCCESS)

    def _spawn(self, cmd, tag, env):
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                bufsize=1, creationflags=NO_WINDOW, **child_popen_kwargs())
        bind_to_this_process(proc)  # Closing/crashing the launcher never leaves the app running
        # The reader thread only queues lines; _drain_log shows them on the GUI thread
        threading.Thread(target=self._read_output, args=(proc, tag), daemon=True).start()
        return proc

    def _read_output(self, proc, tag):
        for line in proc.stdout:
            self.log_queue.put((tag, line.rstrip()))
        self.log_queue.put((tag, None))  # Exited

    def stop(self):
        """Graceful stop: the stop file makes main.py shut down cleanly; kill after 8 s."""
        proc = self.proc
        if proc is not None and proc.poll() is None:
            self.status.setText("Stopping…")
            _tone(self.status, WARNING)
            Path(self.stop_file).touch()
            call_later(8000, lambda: proc.poll() is None and proc.kill())
        if self.agent is not None and self.agent.poll() is None:
            call_later(1500, self.agent.terminate)  # Lets the blackout frame arrive first

    def preview(self):
        ffplay = shutil.which("ffplay")
        if not ffplay:
            QMessageBox.information(self, "Preview", "ffplay (part of ffmpeg) was not found on PATH.")
            return
        try:
            url = self._video_url()
        except ValueError as e:
            QMessageBox.warning(self, "Preview", str(e))
            return
        mode = DESTINATIONS[self.vars["video_destination"].get()]
        if mode == "none":
            QMessageBox.information(self, "Preview", "There's no stream to preview. Choose 'Preview window' in "
                                                     "'Show on screen' to see the video directly.")
            return
        if mode == "srt":
            url = url.replace("0.0.0.0", "127.0.0.1").replace("mode=listener", "mode=caller")
        elif mode == "udp":
            url = "udp://@:" + url.split(":")[-1].split("?")[0]
        subprocess.Popen([ffplay, "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer", "-flags", "low_delay",
                          "-window_title", "Video preview", url], creationflags=NO_WINDOW)

    # ------------------------------------------------------------------ log / status

    def _drain_log(self):
        try:
            while True:
                tag, line = self.log_queue.get_nowait()
                if line is None:
                    if tag == "app":
                        self._on_app_exit()
                    continue
                self._append(f"[pi] {line}" if tag == "pi" else line, tag)
        except queue.Empty:
            pass
        call_later(100, self._drain_log)

    def _append(self, line, tag):
        if tag == "pi":
            self._append_coloured(line, PI_LOG_COLOUR)
            return
        level = ("error" if (" ERROR " in line or "Traceback" in line) else
                 "warning" if " WARNING " in line else
                 "success" if ("Receiving" in line or "Video:" in line or "Lights:" in line or "Stats:" in line)
                 else None)
        self.log_frame.append(line, level)  # Oldest lines drop beyond LOG_MAX_LINES

    def _append_coloured(self, line, colour):
        """Log line in a colour the kit's LogView levels don't have (GUI thread only)."""
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(colour))
        document = self.log.document()
        cursor = QTextCursor(document)
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not document.isEmpty():
            cursor.insertBlock()
        cursor.insertText(line, fmt)
        bar = self.log.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _clear_log(self):
        self.log_frame.clear()

    def _remove_stop_file(self):
        try:
            os.remove(self.stop_file)
        except OSError:
            pass

    def _on_app_exit(self):
        code = self.proc.poll() if self.proc else None
        self.proc = None
        self._remove_stop_file()
        if self.agent is not None and self.agent.poll() is None:
            self.agent.terminate()
        self.agent = None
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status.setText(f"Stopped (exit {code})" if code else "Stopped")
        _tone(self.status, FG_DIM)

    def _check_api(self):
        """Probe /health in a thread; widgets are only touched here, on the GUI thread."""
        result = getattr(self, "_api_ok", None)
        if result is not None:
            self.api_status.setText("●  analysis app reachable" if result else "●  analysis app not running")
            _tone(self.api_status, SUCCESS if result else DANGER)
        host, port = self.vars["api_host"].get(), self.vars["api_port"].get()

        def probe():
            try:
                with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=1) as r:
                    self._api_ok = r.status == 200
            except Exception:
                self._api_ok = False

        threading.Thread(target=probe, daemon=True).start()
        call_later(1500, self._check_api)

    # ------------------------------------------------------------------ persistence

    def _load_settings(self) -> dict:
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_settings(self):
        try:
            SETTINGS_FILE.write_text(json.dumps({k: v.get() for k, v in self.vars.items()}, indent=2), encoding="utf-8")
        except OSError:
            pass

    def closeEvent(self, event):  # noqa: N802 (Qt API)
        if self._on_close():
            event.accept()
        else:
            event.ignore()

    def _on_close(self) -> bool:
        """Save, stop the children and allow closing; False keeps the window open."""
        self._save_settings()
        if self.proc is not None and self.proc.poll() is None:
            answer = QMessageBox.question(self, "Quit", "The app is running. Stop it and quit?",
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return False
            self.stop()
            try:
                self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.agent is not None and self.agent.poll() is None:
            self.agent.terminate()
        self._remove_stop_file()
        return True


def _print_exception(exc_type, exc, tb):
    """Print errors from button handlers and keep running (like Tk; PyQt would abort)."""
    traceback.print_exception(exc_type, exc, tb)


def main():
    sys.excepthook = _print_exception
    app = QApplication(sys.argv)
    apply_theme(app)
    launcher = Launcher()
    launcher.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)  # Freed while the QApplication exists
    launcher.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
