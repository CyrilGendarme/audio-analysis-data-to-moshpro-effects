"""Shows the video layer on a screen: a preview window, or fullscreen on any monitor the
computer drives (HDMI/DisplayPort/USB-C output, projector, USB display adapter...).

Uses SDL2 through pygame-ce, on Windows and Linux. The frame is uploaded to a GPU
texture and scaled to the screen by SDL (aspect ratio kept, black bars if needed),
in vsync to avoid tearing on projectors. It runs in its own thread with the latest
frame only, so a slow screen or a blocked stream never delays the other.

Keys in the window: F / F11 or double-click = toggle fullscreen, Esc = windowed.
"""

import ctypes
import glob
import logging
import os
import threading
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


def _keep_fine_timer():
    """SDL adjusts the Windows timer resolution when its video/timer subsystems start and
    stop; re-request 1 ms so MIDI glides and envelopes (same process) stay on 2-4 ms ticks.
    Extra requests are harmless: Windows releases them when the process exits."""
    from ..app.init_utils import enable_high_resolution_timer

    enable_high_resolution_timer()


def _sdl_library():
    import pygame

    base = os.path.dirname(pygame.__file__)
    for pattern in ("SDL2.dll", "libSDL2-2.0*.so*", "libSDL2*.dylib",
                    os.path.join("..", "pygame_ce.libs", "libSDL2-2*"), os.path.join("..", "pygame.libs", "libSDL2-2*")):
        for path in glob.glob(os.path.join(base, pattern)):
            return ctypes.CDLL(path)
    return None


def list_displays() -> List[Dict]:
    """Monitors as [{"index", "name", "width", "height", "x", "y"}], index 0 = primary."""
    try:
        import pygame
    except ImportError:
        return []
    pygame.display.init()
    displays = []
    sdl = None
    try:
        sdl = _sdl_library()
    except OSError:
        pass
    if sdl is not None:
        class Rect(ctypes.Structure):
            _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]

        sdl.SDL_GetDisplayName.restype = ctypes.c_char_p
        for i in range(sdl.SDL_GetNumVideoDisplays()):
            rect = Rect()
            sdl.SDL_GetDisplayBounds(i, ctypes.byref(rect))
            name = (sdl.SDL_GetDisplayName(i) or b"").decode(errors="replace") or f"Display {i + 1}"
            displays.append({"index": i, "name": name, "width": rect.w, "height": rect.h, "x": rect.x, "y": rect.y})
    else:  # Sizes only
        for i, (w, h) in enumerate(pygame.display.get_desktop_sizes()):
            displays.append({"index": i, "name": f"Display {i + 1}", "width": w, "height": h, "x": 0, "y": 0})
    return displays


def _centered_on(display: int) -> int:
    return 0x2FFF0000 | display  # SDL_WINDOWPOS_CENTERED_DISPLAY(display)


class DisplayOutput:
    """Latest-frame sink that draws into an SDL window.

    ``display``: None = preview window on the main screen, N = monitor N (0 = primary).
    ``fullscreen``: start fullscreen (default for a monitor, not for the preview window).
    """

    def __init__(self, display: Optional[int] = None, fullscreen: Optional[bool] = None,
                 title: str = "Audio effects - video"):
        self.display = display
        self.fullscreen = (display is not None) if fullscreen is None else fullscreen
        self.title = title
        self.size = None
        self._frame = None
        self._cond = threading.Condition()
        self._stop = False
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self.error: Optional[BaseException] = None
        self.frames_shown = 0
        self.frames_skipped = 0

    def start(self, width: int, height: int):
        self.size = (width, height)
        self._thread = threading.Thread(target=self._run, name="video-display", daemon=True)
        self._thread.start()
        self._ready.wait(10)
        if self.error is not None:
            raise RuntimeError(f"Cannot open the video window: {self.error}") from self.error

    def put(self, frame: bytes):
        with self._cond:
            if self._frame is not None:
                self.frames_skipped += 1
            self._frame = frame
            self._cond.notify()

    def _run(self):
        try:
            import pygame
            from pygame._sdl2.video import Renderer, Texture, Window

            pygame.display.init()
            _keep_fine_timer()
            width, height = self.size
            if self.display is not None:
                count = pygame.display.get_num_displays()
                if not 0 <= self.display < count:
                    raise ValueError(f"display {self.display + 1} not found ({count} connected)")
                position = (_centered_on(self.display), _centered_on(self.display))
                window_size = (width // 2, height // 2)
            else:
                position = (_centered_on(0), _centered_on(0))
                window_size = (max(320, width // 2), max(180, height // 2))
            window = Window(self.title, size=window_size, position=position, resizable=True)
            renderer = Renderer(window, vsync=True)
            renderer.logical_size = (width, height)  # SDL scales + letterboxes to the window
            texture = Texture(renderer, (width, height), streaming=True)
            if self.fullscreen:
                self._enter_fullscreen(window)
        except BaseException as e:  # noqa: BLE001
            self.error = e
            self._ready.set()
            return
        self._ready.set()
        where = "preview window" if self.display is None else f"display {self.display + 1}"
        logger.info(f"Video: showing on {where}{' (fullscreen)' if self.fullscreen else ''}")

        last_click = 0
        try:
            while True:
                with self._cond:
                    self._cond.wait_for(lambda: self._frame is not None or self._stop, timeout=0.05)
                    if self._stop:
                        break
                    frame, self._frame = self._frame, None
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN and event.key in (pygame.K_f, pygame.K_F11):
                        self._toggle_fullscreen(window)
                    elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and self.fullscreen:
                        self._toggle_fullscreen(window)
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        now = pygame.time.get_ticks()
                        if now - last_click < 400:
                            self._toggle_fullscreen(window)
                        last_click = now
                    elif event.type == pygame.QUIT or (event.type == pygame.WINDOWCLOSE):
                        window.hide()  # The app keeps running; restart it to show the window again
                if frame is None:
                    continue
                texture.update(pygame.image.frombuffer(frame, (width, height), "RGB"))
                renderer.clear()
                texture.draw()
                renderer.present()  # Waits for vsync
                self.frames_shown += 1
        except BaseException as e:  # noqa: BLE001
            self.error = e
            logger.exception("Video window stopped")
        finally:
            try:
                window.destroy()
                pygame.display.quit()
            except Exception:  # noqa: BLE001
                pass
            _keep_fine_timer()

    def _toggle_fullscreen(self, window):
        import pygame

        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self._enter_fullscreen(window)
        else:
            window.always_on_top = False
            window.set_windowed()
            pygame.mouse.set_visible(True)

    @staticmethod
    def _enter_fullscreen(window):
        """Borderless fullscreen on the window's monitor, above the taskbar and other windows
        (Windows keeps the taskbar over an unfocused fullscreen window otherwise)."""
        import pygame

        window.set_fullscreen(desktop=True)
        window.always_on_top = True
        window.focus()
        pygame.mouse.set_visible(False)

    def stop(self):
        with self._cond:
            self._stop = True
            self._cond.notify()
        if self._thread is not None:
            self._thread.join(3)
            self._thread = None
