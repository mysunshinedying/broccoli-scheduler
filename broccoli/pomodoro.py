"""뽀모도로 타이머: 집중 → 휴식을 되풀이하고, 정한 횟수마다 긴 휴식."""
import math
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

NAMES = {"focus": "집중", "short": "휴식", "long": "긴 휴식"}


class Pomodoro(QObject):
    changed = Signal()       # 1초마다, 그리고 상태가 바뀔 때
    finished = Signal(str)   # 한 구간이 끝남 (끝난 구간 이름)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.phase, self.done, self.until, self.left_paused = "idle", 0, 0.0, None
        self.timer = QTimer(self, interval=100, timeout=self.step)  # 자주 보고, 초가 바뀔 때만 알린다
        self.timer.setTimerType(Qt.PreciseTimer)
        self.shown = None

    def minutes(self, phase):
        base = {"focus": 25, "short": 5, "long": 15}[phase]
        return self.store.get(f"pomo_{phase}", base)

    @property
    def every(self):
        return self.store.get("pomo_every", 4)

    @property
    def running(self):
        return self.phase != "idle" and self.left_paused is None

    @property
    def paused(self):
        return self.left_paused is not None

    def left(self):
        """남은 초."""
        if self.phase == "idle":
            return self.minutes("focus") * 60
        if self.paused:
            return self.left_paused
        return max(0, math.ceil(self.until - time.monotonic() - 0.001))  # 25:00 → 24:59 가 정확히 1초 뒤에

    def text(self):
        s = self.left()
        return f"{s // 60:02d}:{s % 60:02d}"

    def label(self):
        if self.phase == "idle":
            return "뽀모도로"
        n = self.done % self.every + (1 if self.phase == "focus" else 0)
        return f"{NAMES[self.phase]} {n}/{self.every}" if self.phase == "focus" else NAMES[self.phase]

    def start(self, phase="focus"):
        self.phase, self.left_paused = phase, None
        self.until = time.monotonic() + self.minutes(phase) * 60
        self.timer.start()
        self.changed.emit()

    def toggle(self):
        """시작 / 일시정지 / 다시 시작."""
        if self.phase == "idle":
            self.start()
        elif self.paused:
            self.until, self.left_paused = time.monotonic() + self.left_paused, None
            self.timer.start()
        else:
            self.left_paused = self.left()
            self.timer.stop()
        self.changed.emit()

    def skip(self):
        if self.phase != "idle":
            self.advance(quiet=True)

    def stop(self):
        self.timer.stop()
        self.phase, self.left_paused, self.done = "idle", None, 0
        self.changed.emit()

    def step(self):
        if self.running and self.left() <= 0:
            self.advance()
            return
        now = (self.phase, self.left(), self.paused)
        if now != self.shown:  # 같은 초에는 다시 그리지 않는다
            self.shown = now
            self.changed.emit()

    def advance(self, quiet=False):
        ended = self.phase
        if ended == "focus":
            self.done += 1
            nxt = "long" if self.done % self.every == 0 else "short"
        else:
            nxt = "focus"
        self.start(nxt)
        if not quiet:
            self.finished.emit(ended)
