# qt_window.py — The desktop window on Linux.
#
# On Windows the window is a WebView2 inside the program.  Linux has nothing
# like it installed everywhere, so the build carries its own (Qt).  It runs as
# a process of its own, started by app_window.py: it shows the same pages the
# local server gives to OBS, but one to one, like the Windows window: the skin
# fills it, dragging its border resizes it, and Tab keeps it on top.
#
# "On top" on Linux: a full-screen game covers the windows that only ask the
# desktop to stay above, so the pinned window leaves the desktop's care (X11
# "override redirect"), which is what the games' own overlays do.  It has no
# title bar then; a small bar with the same uses shows when the mouse is on it.
#
# Talks to the program over its pipes: "ready" / "closed" on the output, "show"
# and "trim" (memory_saver.py) on the input; the end of the input means the program is gone, and it closes.

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

MIN_SIZE = (250, 100)
BAR_HEIGHT = 26
_RAISE_EVERY_MS = 1500
_BAR_HIDES_MS = 2200
_MOUSE_EVERY_MS = 150


def _say(word: str) -> None:
    try:
        sys.stdout.write(word + "\n")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def _prepare_environment(software: bool) -> None:
    # Only the program's own local pages are shown; the sandbox needs user
    # namespaces, which several distributions close, and then nothing opens.
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
    if not os.environ.get("QT_QPA_PLATFORM"):
        # Wayland lets no window put itself on top; through XWayland it can.
        names = (["xcb"] if os.environ.get("DISPLAY") else []) + \
                (["wayland"] if os.environ.get("WAYLAND_DISPLAY") else [])
        if names:
            os.environ["QT_QPA_PLATFORM"] = ";".join(names)
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if software:                          # app_window.py: the card's driver failed before
        os.environ["QT_QUICK_BACKEND"] = "software"
        flags += " --disable-gpu"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        flags + " --renderer-process-limit=1 --disable-background-timer-throttling"
                " --disable-renderer-backgrounding").strip()


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


_PAGE_SETUP = """
(function () {
  window.__danDesk = new Promise(function (ok) {
    new QWebChannel(qt.webChannelTransport, function (channel) { ok(channel.objects.desk); });
  });
})();
"""


def main(argv: list[str]) -> int:
    """argv: a JSON object with url, title, width, height, data (folder), icon, software."""
    opt = json.loads(argv[0])
    _prepare_environment(bool(opt.get("software")))
    import threading

    from PySide6.QtCore import QFile, QIODevice, QObject, QPoint, QRect, Qt, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QCursor, QGuiApplication, QIcon
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineScript
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QWidget

    data_dir = Path(opt["data"])
    data_dir.mkdir(parents=True, exist_ok=True)
    memory = data_dir / "window.json"

    QApplication.setApplicationName("DanOverlay")
    QGuiApplication.setDesktopFileName("danoverlay")
    app = QApplication(["DanOverlay"])
    app.setQuitOnLastWindowClosed(False)
    if opt.get("icon"):
        app.setWindowIcon(QIcon(opt["icon"]))
    on_x11 = app.platformName() == "xcb"

    class Page(QWebEnginePage):
        def javaScriptConsoleMessage(self, level, message, line, source):
            if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
                print("page: %s (%s:%s)" % (message, source, line), file=sys.stderr, flush=True)

    class Bar(QWidget):
        """The title bar of the pinned window: moves it, unpins it, closes it."""

        def __init__(self, window):
            super().__init__(window)
            self.window_ = window
            self._grab = None
            self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            self.setStyleSheet(
                "Bar, QWidget#bar { background: rgba(5,10,24,235); border-bottom: 1px solid rgba(246,239,232,40); }"
                "QLabel { color: #f6efe8; font: 600 11px 'Inter','Noto Sans','DejaVu Sans',sans-serif; background: transparent; }"
                "QPushButton { color: #f6efe8; background: rgba(255,255,255,18); border: 1px solid rgba(255,255,255,40);"
                " border-radius: 4px; padding: 1px 8px; font: 600 11px 'Inter','Noto Sans','DejaVu Sans',sans-serif; }"
                "QPushButton:hover { color: #ff6a3d; border-color: #ff6a3d; }")
            self.setObjectName("bar")
            row = QHBoxLayout(self)
            row.setContentsMargins(9, 0, 5, 0)
            row.setSpacing(5)
            row.addWidget(QLabel("DanOverlay", self))
            row.addStretch(1)
            unpin = QPushButton("Unpin", self)
            unpin.setToolTip("Back to a normal window")
            close = QPushButton("Close", self)
            for b, does in ((unpin, lambda: window.set_pinned(False)), (close, window.close)):
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                b.setFixedHeight(18)
                b.clicked.connect(does)
                row.addWidget(b)
            self.hide()

        def mousePressEvent(self, ev):
            if ev.button() == Qt.MouseButton.LeftButton:
                self._grab = ev.globalPosition().toPoint() - self.window_.content_place()

        def mouseMoveEvent(self, ev):
            if self._grab is not None:
                self.window_.put_content_at(ev.globalPosition().toPoint() - self._grab)

        def mouseReleaseEvent(self, _ev):
            self._grab = None
            self.window_.remember()

        @property
        def moving(self):
            return self._grab is not None

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(opt.get("title") or "DanOverlay")
            self.setMinimumSize(*MIN_SIZE)
            self.setStyleSheet("Window { background: #000; }")
            self.told_to_go = False
            self.pinned = False
            self.locked = False
            self.ratio = 0.0
            self._settled = None          # the size the ratio was last applied to
            self._own_resize = False

            self.profile = QWebEngineProfile("danoverlay", self)
            self.profile.setPersistentStoragePath(str(data_dir / "profile"))
            self.profile.setCachePath(str(data_dir / "cache"))
            self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
            self.view = QWebEngineView(self)
            self.page_ = Page(self.profile, self.view)
            self.page_.setBackgroundColor(Qt.GlobalColor.black)
            self.view.setPage(self.page_)
            self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            self._teach_page()
            self.view.loadFinished.connect(self._loaded)
            self.page_.renderProcessTerminated.connect(
                lambda *_: QTimer.singleShot(1000, self.view.reload))

            self.bar = Bar(self)
            self._bar_timer = QTimer(self, singleShot=True, interval=_BAR_HIDES_MS)
            self._bar_timer.timeout.connect(self._hide_bar)
            self._ratio_timer = QTimer(self, singleShot=True, interval=140)
            self._ratio_timer.timeout.connect(self._apply_ratio)
            self._raise_timer = QTimer(self, interval=_RAISE_EVERY_MS)
            self._raise_timer.timeout.connect(self.raise_)
            self._place_timer = QTimer(self, singleShot=True, interval=700)
            self._place_timer.timeout.connect(self.remember)
            self._mouse_at = QPoint(-1, -1)
            self._mouse_timer = QTimer(self, interval=_MOUSE_EVERY_MS)
            self._mouse_timer.timeout.connect(self._look_at_mouse)

        def _teach_page(self):
            code = ""
            f = QFile(":/qtwebchannel/qwebchannel.js")
            if f.open(QIODevice.OpenModeFlag.ReadOnly):
                code = bytes(f.readAll()).decode("utf-8")
                f.close()
            script = QWebEngineScript()
            script.setName("danoverlay-desk")
            script.setSourceCode(code + _PAGE_SETUP)
            script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            script.setRunsOnSubFrames(False)
            self.page_.scripts().insert(script)
            self.channel = QWebChannel(self)
            self.desk = Desk(self)
            self.channel.registerObject("desk", self.desk)
            self.page_.setWebChannel(self.channel)

        def _loaded(self, ok):
            if not ok:                    # the server is not answering yet
                QTimer.singleShot(1000, lambda: self.view.setUrl(QUrl(opt["url"])))

        # ── size ─────────────────────────────────────────────────────────

        def set_content_size(self, w, h):
            w = self.width() if w <= 0 else max(self.minimumWidth(), w)
            h = self.height() if h <= 0 else max(self.minimumHeight(), h)
            if self.isMaximized() or self.isFullScreen():
                self.showNormal()
            self._own_resize = True
            self._settled = (w, h)
            if self.locked:
                self.ratio = w / h
            self.resize(w, h)
            QTimer.singleShot(200, self._own_resize_done)

        def _own_resize_done(self):
            self._own_resize = False

        def set_mode(self, mode, ratio):
            self.locked = mode == "locked"
            self.ratio = float(ratio) if ratio and ratio > 0 else self.width() / max(1, self.height())
            self._settled = (self.width(), self.height())

        def resizeEvent(self, ev):
            self.view.setGeometry(self.rect())
            self.bar.setGeometry(0, 0, self.width(), BAR_HEIGHT)
            if self.locked and not self._own_resize:
                self._ratio_timer.start()
            super().resizeEvent(ev)

        def _apply_ratio(self):
            """Locked: once the border is let go, the side that followed is fitted."""
            now = (self.width(), self.height())
            if not self.locked or self.ratio <= 0 or now == self._settled \
                    or self.isMaximized() or self.isFullScreen():
                return
            was = self._settled or now
            if abs(now[0] - was[0]) * was[1] >= abs(now[1] - was[1]) * was[0]:
                w, h = now[0], round(now[0] / self.ratio)
            else:
                w, h = round(now[1] * self.ratio), now[1]
            # a tiling desktop refuses: it is asked once per size, not for ever
            self.set_content_size(w, h)

        # ── place and "on top" ───────────────────────────────────────────

        # Places are always the content's: the frame comes and goes with the
        # pin, and Qt remembers its margins for a while after it is gone.
        def content_place(self):
            handle = self.windowHandle()
            return handle.geometry().topLeft() if handle else self.geometry().topLeft()

        def put_content_at(self, place):
            handle = self.windowHandle()
            if handle and handle.geometry().topLeft() != place:
                handle.setGeometry(QRect(place, self.size()))

        def remember(self):
            if self.isVisible() and not (self.isMaximized() or self.isFullScreen()):
                p = self.content_place()
                try:
                    memory.write_text(json.dumps({"x": p.x(), "y": p.y(), "pinned": self.pinned}), encoding="utf-8")
                except OSError:
                    pass

        def moveEvent(self, ev):
            self._place_timer.start()
            super().moveEvent(ev)

        def set_pinned(self, on):
            on = bool(on)
            if on == self.pinned:
                return on
            place, size = self.content_place(), self.size()
            self.pinned = on
            self._show_as(on)
            self.setGeometry(QRect(place, size))
            self.show()
            self.raise_()
            for ms in (0, 80):            # again once the desktop has put its frame on
                QTimer.singleShot(ms, lambda: self.pinned == on and self.put_content_at(place))
            if on:
                self._watch(True)
                self._show_bar()
            else:
                self._watch(False)
                self._bar_timer.stop()
                self.bar.hide()
                self.activateWindow()
            self.remember()
            return on

        def _watch(self, on):
            for timer in (self._raise_timer, self._mouse_timer):
                timer.start() if on and on_x11 else timer.stop()

        def _show_as(self, pinned):
            flags = Qt.WindowType.Window
            if pinned:
                flags |= Qt.WindowType.WindowStaysOnTopHint
                if on_x11:
                    flags |= Qt.WindowType.FramelessWindowHint | Qt.WindowType.X11BypassWindowManagerHint
            self.setWindowFlags(flags)

        def open_(self):
            w, h = int(opt.get("width") or 700), int(opt.get("height") or 320)
            saved = _read(memory)
            self.pinned = bool(saved.get("pinned"))
            self._show_as(self.pinned)
            self.set_content_size(w, h)
            try:
                p = QPoint(int(saved["x"]), int(saved["y"]))
                if app.screenAt(p + QPoint(60, 15)):
                    self.setGeometry(QRect(p, self.size()))
            except (KeyError, TypeError, ValueError):
                pass
            self.view.setUrl(QUrl(opt["url"]))
            self.show()
            self.raise_()
            self.activateWindow()
            self._watch(self.pinned)

        # ── the bar of the pinned window ─────────────────────────────────

        def _show_bar(self):
            if self.pinned and on_x11:
                self.bar.setGeometry(0, 0, self.width(), BAR_HEIGHT)
                self.bar.show()
                self.bar.raise_()
                self._bar_timer.start()

        def _hide_bar(self):
            if self.bar.moving or self.bar.underMouse():
                self._bar_timer.start()
            else:
                self.bar.hide()

        def _look_at_mouse(self):
            """The page takes the mouse's events, so its place is asked for."""
            at = QCursor.pos()
            if at != self._mouse_at:
                self._mouse_at = at
                if self.geometry().contains(at):
                    self._show_bar()

        def bring(self):
            if self.isMinimized():
                self.showNormal()
            self.show()
            self.raise_()
            self.activateWindow()

        def closeEvent(self, ev):
            self.remember()
            if not self.told_to_go:
                _say("closed")
            ev.accept()
            QTimer.singleShot(0, app.quit)

    class Desk(QObject):
        """What the page can ask of its window (shim.js)."""

        def __init__(self, window):
            super().__init__(window)
            self._w = window

        @Slot(int, int)
        def resize(self, w, h):
            self._w.set_content_size(w, h)

        @Slot(int, int)
        def setLeast(self, w, h):
            """The smallest size of this skin."""
            self._w.setMinimumSize(max(1, w), max(1, h))

        @Slot(str, float)
        def setMode(self, mode, ratio):
            self._w.set_mode(mode, ratio)

        @Slot(result=bool)
        def togglePin(self):
            wanted = not self._w.pinned
            # changing the window under the page: after the answer has left
            QTimer.singleShot(30, lambda: self._w.set_pinned(wanted))
            return wanted

    class Orders(QObject):
        got = Signal(str)

    window = Window()
    orders = Orders()

    def obey(word):
        if word == "show":
            window.bring()
        elif word == "trim":
            try:
                from memory_saver import trim_process
                threading.Thread(target=trim_process, kwargs={"gently": True}, daemon=True, name="trim").start()
            except ImportError as exc:
                print("trim: %s" % exc, file=sys.stderr)
        elif word == "end":
            window.remember()
            window.told_to_go = True
            app.quit()
    orders.got.connect(obey)

    def listen():
        try:
            for line in sys.stdin:
                orders.got.emit(line.strip())
        except (OSError, ValueError):
            pass
        orders.got.emit("end")            # the program went away
    threading.Thread(target=listen, daemon=True, name="orders").start()

    window.open_()
    _say("ready")
    code = app.exec()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)                        # Qt's own teardown order has crashes to offer


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
