"""알림: 블록 시작(N분 전), 다음 블록 미리(지금 블록이 끝나기 5분 전), 루틴(정한 시각까지 못 채웠으면).
화면 오른쪽 아래에 브로콜리 카드로 띄운다. 폰(Notes.kt)과 같은 규칙.

설정 (이 PC에만): note_on, note_start, note_before(분), note_next, note_habit, note_habit_time("21:00"),
note_sound, note_stay(초, 0 = 누를 때까지), note_off(알림 끈 블록 목록), note_mute(이 날짜는 그만)
"""
import datetime as dt
import sys

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QMenu, QPushButton, QVBoxLayout, QWidget

from . import theme
from .common import font, px
from .store import hm, parse_hm, weekly

WINDOW = 10  # 놓친 알림은 10분 안이면 띄운다 (켠 직후 등)


def block_key(b):
    return b.get("block") or b["id"]


def triggers(store, day):
    """그날 울릴 알림들: (분, 키, 종류, 내용). 종류 start | next | habit."""
    if not store.get("note_on", True) or store.get("note_mute") == day.isoformat():
        return []
    off, out = set(store.get("note_off", [])), []
    shown, _ = store.day(day)
    if store.get("note_start", True):
        before = store.get("note_before", 5)
        for b in shown:
            if block_key(b) not in off:
                out.append((b["start"] - before, f"s|{block_key(b)}|{day}|{b['start']}", "start", b))
    if store.get("note_next", True):  # 시작 알림과 거의 같은 때면 하나만 (시작 알림)
        for b in shown:
            n = next((x for x in shown if x["start"] >= b["end"] - 1 and x is not b), None)
            same = store.get("note_start", True) and abs((n["start"] - store.get("note_before", 5)) - (b["end"] - 5)) <= 5 if n else False
            if n and not same and n["start"] - b["end"] <= 30 and block_key(n) not in off and b["end"] - b["start"] > 10:
                out.append((b["end"] - 5, f"n|{block_key(n)}|{day}|{n['start']}", "next", {"now": b, "next": n}))
    if store.get("note_habit", True):
        try:
            at = parse_hm(store.get("note_habit_time", "21:00"))
        except ValueError:
            at = 21 * 60
        for h in store.habits(day):
            if weekly(h) and day != store.period(h, day)[1]:  # 주마다 루틴은 그 주 마지막 날에만 알린다
                continue
            if h["id"] not in off and not store.done(h, store.total(h, day)):
                out.append((at, f"h|{h['id']}|{day}", "habit", h))
    return out


def due(store, now, fired):
    """지금 띄울 것: 시각이 지났고 10분 안이며 아직 안 띄운 것."""
    minute = now.hour * 60 + now.minute
    return [t for t in triggers(store, now.date()) if t[0] <= minute < t[0] + WINDOW and t[1] not in fired]


class Notes:
    def __init__(self, win):
        self.win, self.store, self.cards, self.snoozed = win, win.store, [], []
        today = dt.date.today().isoformat()
        saved = self.store.get("note_fired") or {}
        self.fired = set(saved.get("keys", [])) if saved.get("day") == today else set()
        self.timer = QTimer(win, interval=15000, timeout=self.check)
        self.timer.start()
        QTimer.singleShot(3000, self.check)

    def remember(self, key):
        self.fired.add(key)
        self.store.set("note_fired", {"day": dt.date.today().isoformat(), "keys": sorted(self.fired)})

    def check(self):
        now = dt.datetime.now()
        if self.store.get("note_fired", {}).get("day") not in (None, now.date().isoformat()):
            self.fired = set()
        for t in due(self.store, now, self.fired):
            self.remember(t[1])
            self.show(t)
        for s in [s for s in self.snoozed if s[0] <= now]:
            self.snoozed.remove(s)
            if self.store.get("note_on", True):
                self.show(s[1])

    # ── 단추들 ──
    def snooze(self, card, t):
        self.snoozed.append((dt.datetime.now() + dt.timedelta(minutes=5), t))
        card.close()

    def plus(self, card, h):
        day = dt.date.today()
        if weekly(h):
            self.store.add_week(h, day, 1 if h.get("how") == "check" else self.store.total(h, day) + 1)
        else:
            v = self.store.tick(h, day)
            self.store.set_tick(h, day, 0 if h.get("how") == "check" and v else (1 if h.get("how") == "check" else v + 1))
        card.close()

    def turn_off(self, card, how, t):
        if how == "this":
            key = t[1].split("|")[1]
            self.store.set("note_off", sorted(set(self.store.get("note_off", [])) | {key}))
        elif how == "today":
            self.store.set("note_mute", dt.date.today().isoformat())
        else:
            self.store.set("note_on", False)
        card.close()

    def show(self, t):
        if self.store.get("note_sound", True):
            beep()
        card = Card(self, t)
        self.cards.append(card)
        card.destroyed.connect(lambda *_: None)
        self.place()
        card.show()

    def gone(self, card):
        if card in self.cards:
            self.cards.remove(card)
        self.place()

    def place(self):
        """화면 오른쪽 아래부터 위로 쌓는다."""
        area = QGuiApplication.primaryScreen().availableGeometry()
        y = area.bottom() - px(16)
        for c in reversed(self.cards):
            c.adjustSize()
            y -= c.height()
            c.move(area.right() - c.width() - px(16), y)
            y -= px(10)

    def test(self):
        """설정의 '시험 알림' 단추"""
        now = dt.datetime.now()
        self.show((0, "test", "start", {"id": "test", "title": "시험 알림", "start": now.hour * 60 + now.minute,
                                         "end": min(1440, now.hour * 60 + now.minute + 60), "cat": None}))


def beep():
    if sys.platform == "win32":
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass


class Card(QWidget):
    """알림 카드. 왼쪽 분류 색 세로줄은 글씨 덩어리 높이만큼."""

    def __init__(self, notes, t):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.notes, self.t, self.win = notes, t, notes.win
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)
        kind, data = t[2], t[3]
        store, today = notes.store, dt.date.today()
        if kind == "habit":
            v, goal = store.total(data, today), max(1, data.get("goal", 1))
            when = "이번 주" if weekly(data) else "오늘"
            self.small = f"{store.get('note_habit_time', '21:00')} 루틴 알림" + (" · 이번 주 마지막 날" if weekly(data) else "")
            if data.get("how") == "check":
                self.title, self.sub = data["title"], f"{when} 아직 안 했어요"
            else:
                self.title = f"{data['title']} {v:,}/{goal:,}{data.get('unit', '')}"
                self.sub = f"{when} {goal - v:,}{data.get('unit', '')} 남았어요"
            self.cups = (v, goal) if data.get("how") == "count" and goal <= 12 else None
            self.color = self.win.t["accent"]
        else:
            b = data["next"] if kind == "next" else data
            now_min = dt.datetime.now().hour * 60 + dt.datetime.now().minute
            left = b["start"] - now_min
            if kind == "next":
                self.small = f"곧 끝나요 · {data['now']['title']} ~{hm(data['now']['end'])}"
                self.title = f"다음: {b['title']}"
            else:
                self.small = f"{left}분 뒤 시작" if left > 0 else "시작"
                self.title = b["title"]
            self.sub = f"{hm(b['start'])}~{hm(b['end'])}" + (" · 밀림" if b.get("was") is not None else " · 잘림" if b.get("cut") else "")
            self.cups = None
            if b.get("calcat") is not None:
                self.color = theme.cal_color(b["calcat"], self.win.t["dark"])
            else:
                self.color = self.win.main.week.colors().get(b.get("cat"), self.win.t["accent"])
        th = self.win.t
        box = QVBoxLayout(self)
        box.setContentsMargins(px(14), px(76) + (px(22) if self.cups else 0), px(14), px(12))
        row = QHBoxLayout()
        row.setSpacing(px(6))
        off = QPushButton("알림 끄기 ▾", objectName="off")
        off.clicked.connect(lambda: self.off_menu(off))
        row.addWidget(off)
        row.addStretch(1)
        buttons = []
        if kind == "habit":
            check = data.get("how") == "check"
            buttons = [("나중에" if check else "5분 뒤 다시", False, lambda: notes.snooze(self, t)),
                       ("✓ 했어요" if check else "+1", True, lambda: notes.plus(self, data))]
        elif kind == "start":
            buttons = [("5분 뒤 다시", False, lambda: notes.snooze(self, t)), ("확인", True, self.close)]
        else:
            buttons = [("확인", True, self.close)]
        for text, main, act in buttons:
            b = QPushButton(text, objectName="main" if main else "")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(act)
            row.addWidget(b)
        box.addLayout(row)
        self.setStyleSheet(
            f"QPushButton {{ background: {th['body']}; color: {th['ink']}; border: 1px solid {th['line']}; border-radius: {px(7)}px; "
            f"padding: {px(5)}px {px(11)}px; font-family: '{font(12).family()}'; font-size: {font(12).pixelSize()}px; }}"
            f"QPushButton#main {{ background: {th['accent']}; color: {th['on_accent']}; border: 0; font-weight: 700; }}"
            f"QPushButton#off {{ background: transparent; border: 0; color: {th['sub']}; padding: {px(5)}px 0; }}")
        self.setFixedWidth(px(340))
        stay = notes.store.get("note_stay", 30)
        if stay:
            QTimer.singleShot(stay * 1000, self.close)

    def off_menu(self, button):
        m = QMenu(self)
        kind = self.t[2]
        if self.t[1] != "test":
            m.addAction("이 루틴 알림 끄기" if kind == "habit" else "이 블록 알림 끄기", lambda: self.notes.turn_off(self, "this", self.t))
        m.addAction("오늘은 알림 그만", lambda: self.notes.turn_off(self, "today", self.t))
        m.addAction("모든 알림 끄기 (설정에서 다시 켜요)", lambda: self.notes.turn_off(self, "all", self.t))
        m.exec(button.mapToGlobal(QPoint(0, button.height())))

    def closeEvent(self, e):
        self.notes.gone(self)
        super().closeEvent(e)

    def paintEvent(self, _):
        p, th = QPainter(self), self.win.t
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(th["line"]), 1))
        p.setBrush(QColor(th["body"]))
        p.drawRoundedRect(r, px(12), px(12))
        x, y, w = px(28), px(12), self.width()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.color))
        p.drawRoundedRect(QRectF(px(12), px(14), px(5), px(58)), px(2.5), px(2.5))  # 글씨 덩어리 높이
        p.setFont(font(11))
        p.setPen(QColor(th["sub"]))
        p.drawText(QRect(x, y, w - x - px(14), px(16)), Qt.AlignLeft | Qt.AlignVCenter, self.small)
        p.drawText(QRect(x, y, w - x - px(14), px(16)), Qt.AlignRight | Qt.AlignVCenter, self.win.name())
        p.setPen(QColor(th["ink"]))
        p.setFont(font(16, 700))
        p.drawText(QRect(x, y + px(18), w - x - px(14), px(24)), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(self.title, Qt.ElideRight, w - x - px(14)))
        p.setPen(QColor(th["sub"]))
        p.setFont(font(12))
        p.drawText(QRect(x, y + px(42), w - x - px(14), px(18)), Qt.AlignLeft | Qt.AlignVCenter, self.sub)
        if self.cups:
            v, goal = self.cups
            for i in range(goal):
                c = QRectF(x + i * px(14), y + px(66), px(10), px(14))
                p.setPen(QPen(QColor(th["icon"]), px(1.2)))
                p.setBrush(QColor(th["accent"]) if i < v else Qt.NoBrush)
                p.drawRoundedRect(c, px(2), px(2))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.win.come()
