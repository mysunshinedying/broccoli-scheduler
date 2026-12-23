import os
import subprocess
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import fontlist, win as winapi
from .common import HERE, load_fonts
from .store import Store
from .view import Window


def data_folder():
    if os.environ.get("BROCCOLI_DATA"):
        return Path(os.environ["BROCCOLI_DATA"])
    return Path(os.environ.get("APPDATA") or Path.home() / ".local" / "share") / "Broccoli"


def command():
    if getattr(sys, "frozen", False):
        return [sys.executable]
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    return [str(quiet if quiet.exists() else exe), str(HERE.parent / "app.pyw")]


def beep():
    """뽀모도로가 끝났을 때 소리. 윈도우 알림음, 없으면 조용히."""
    if sys.platform == "win32":
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass
    else:
        QApplication.beep()


def main():
    folder = data_folder()
    folder.mkdir(parents=True, exist_ok=True)

    def report(kind, value, tb):
        with open(folder / "error.log", "a", encoding="utf-8") as f:
            traceback.print_exception(kind, value, tb, file=f)

    sys.excepthook = report
    winapi.name_app()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("브로콜리 스케줄러")
    lock = QLockFile(str(folder / "running.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        winapi.wake_other()  # 이미 켜져 있으면 그 창을 앞으로 부른다
        return 0

    store = Store(folder)
    load_fonts()
    store.backup()
    win = Window(store)

    def autostart(on):
        try:
            winapi.set_autostart(on, " ".join(f'"{c}"' for c in command()))
        except OSError:
            report(*sys.exc_info())
        store.set("autostart", on)

    if store.get("autostart"):
        autostart(True)  # 설치 위치가 바뀌었어도 지금 프로그램이 켜지게 다시 적는다

    links = []

    def link():
        if not links:  # 네트워크 부품은 창이 뜬 다음에 불러온다
            from .link import Link
            links.append(Link(win, store))
            links[0].changed.connect(told)
        return links[0]

    def told():
        s = win.settings
        if s and s.isVisible() and hasattr(s, "link_text"):
            try:
                s.link_text.setText(links[0].status())
            except RuntimeError:
                pass

    def open_link(parent):
        from .link import LinkDialog
        dialog = LinkDialog(link(), win.plain_css())
        dialog.setParent(parent, dialog.windowFlags())
        win.on_top(dialog)
        dialog.exec()

    def restart():
        leave()
        subprocess.Popen(command(), close_fds=True)

    def leave():
        win.save_place()
        for l in links:
            l.timer.stop()
            l.soon.stop()
            l.round += 1
        tray.hide()
        store.close()
        lock.unlock()
        app.quit()

    tray = QSystemTrayIcon(win.icon(), app)
    menu = QMenu()
    menu.addAction("열기", win.come)
    menu.addAction("숨기기", win.hide)
    menu.addAction("미니모드 / 원래 크기", lambda: (win.set_mini(not win.mini), win.come()))
    menu.addAction("일코 모드", win.toggle_office)
    menu.addSeparator()
    pomo_item = menu.addAction("뽀모도로 시작", win.pomo.toggle)
    menu.addAction("설정", win.open_settings)
    menu.addSeparator()
    menu.addAction("끄기", leave)
    tray.setContextMenu(menu)

    def pomo_changed():
        p = win.pomo
        pomo_item.setText("뽀모도로 시작" if p.phase == "idle" else f"뽀모도로 {'다시 시작' if p.paused else '일시정지'} ({p.text()})")
        tray.setToolTip(win.name() if p.phase == "idle" else f"{win.name()} · {p.label()} {p.text()}")

    def pomo_finished(what):
        if store.get("pomo_sound", True):
            beep()
        if store.get("pomo_note", True):
            tray.showMessage(f"{win.name()} 뽀모도로", what, tray.icon(), 8000)

    win.pomo.changed.connect(pomo_changed)
    win.pomo.finished.connect(pomo_finished)

    def icon():
        tray.setIcon(win.icon())
        tray.setToolTip(win.name())
        app.setWindowIcon(win.icon())

    icon()
    tray.activated.connect(lambda why: win.toggle_shown() if why in (QSystemTrayIcon.Trigger,) else None)
    tray.messageClicked.connect(win.come)
    tray.show()
    winapi.set_hotkey(win, store.get("hotkey", ""))  # 일코 모드 단축키 (설정 → 꾸미기)
    win.actions_ = {"link": link, "open_link": open_link, "autostart": autostart, "icon": icon, "quit": leave, "restart": restart}
    from .updater import Updater
    update = Updater("브로콜리 스케줄러", store, tray, win.plain_css, leave)
    win.actions_["update"] = update
    from .notes import Notes
    win.actions_["notes"] = Notes(win)
    win.show()
    fontlist.start()
    QTimer.singleShot(1200, link)
    return app.exec()
