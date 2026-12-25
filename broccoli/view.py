"""브로콜리 창: 왼쪽 판(그림, 지금/다음, 뽀모도로, 루틴) + 오른쪽 이번 주 시간표."""
import datetime as dt
import sys
import time

from PySide6.QtCore import QMimeData, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QDrag, QGuiApplication, QIcon, QImageReader, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import QApplication, QHBoxLayout, QInputDialog, QMenu, QPushButton, QVBoxLayout, QWidget

from . import ownicon, theme, win as winapi, winpin
from .common import HERE, IMAGES, SCALE, TEXT, IconButton, draw_icon, font, plain, px, set_family, style
from .pomodoro import Pomodoro
from .slides import Slides
from .stickers import Stickers
from .week import PRESET_MIME, WEEK, WeekView
from .store import weekly

PAD = 200  # 스티커가 있을 때만 생기는 창 둘레의 투명한 여백
SIZE = (1100, 700)


class Mover(QWidget):
    """끌어서 창을 옮길 수 있는 자리."""

    def __init__(self, win):
        super().__init__()
        self.win, self.from_ = win, None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.from_ = e.position()

    def mouseMoveEvent(self, e):
        if self.from_ is not None and (e.position() - self.from_).manhattanLength() > 3:
            self.from_ = None
            self.win.windowHandle().startSystemMove()

    def mouseReleaseEvent(self, e):
        self.from_ = None


class Picture(Mover):
    """그림 자리. 넘기기·편집·관리는 캘린더·투두와 같은 부품(Slides, CoverManager)을 쓴다."""

    def __init__(self, win, key, folder, empty_text):
        super().__init__(win)
        self.store, self.key, self.folder, self.empty_text = win.store, key, folder, empty_text
        self.adjusting, self.sizing, self.busy, self.over = False, False, False, False
        self.setAttribute(Qt.WA_Hover)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.slides = Slides(self, win.store, key)

    # Slides, CoverManager 가 쓰는 이름들
    @property
    def bw(self):
        return self.width()

    def cover_height(self):
        return self.height() if self.isVisible() else 0

    def cover_area(self):
        return self.rect()

    def redraw(self):
        self.win.lay_out()
        self.update()

    def paintEvent(self, _):
        p, t = QPainter(self), self.win.t
        if self.slides.items:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            self.slides.paint(p, QRectF(self.rect()), self.over)
        else:
            p.fillRect(self.rect(), QColor(t["soft"]))
            p.setPen(QColor(t["sub"]))
            p.setFont(font(11))
            p.drawText(self.rect().adjusted(px(6), 0, -px(6), 0), Qt.AlignCenter | Qt.TextWordWrap, self.empty_text)

    def enterEvent(self, _):
        self.over = True
        self.update()

    def leaveEvent(self, _):
        self.over = False
        self.update()

    def arrow(self, pos):
        if len(self.slides.items) > 1:
            for step, spot in zip((-1, 1), self.slides.arrows(QRectF(self.rect()))):
                if spot.contains(pos):
                    return step
        return 0

    def mouseMoveEvent(self, e):
        self.setCursor(Qt.PointingHandCursor if self.arrow(e.position()) else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        step = self.arrow(e.position())
        if step and e.button() == Qt.LeftButton:
            self.slides.go(step)
        else:
            super().mousePressEvent(e)

    def contextMenuEvent(self, e):
        m = QMenu(self)
        if len(self.slides.items) > 1:
            m.addAction("다음 그림", lambda: self.slides.go(1))
            m.addAction("이전 그림", lambda: self.slides.go(-1))
            auto = m.addAction("자동으로 넘기기", lambda: self.slides.set_auto(not self.slides.auto))
            auto.setCheckable(True)
            auto.setChecked(self.slides.auto)
            m.addSeparator()
        if self.slides.items:
            m.addAction("이 그림 편집", self.edit_cover)
            m.addAction("이 그림 빼기", lambda: self.remove_cover(self.slides.index))
            m.addSeparator()
        m.addAction("그림 관리" if self.slides.items else "그림 넣기", self.manage)
        if self.key == "covers":
            m.addSeparator()
            for ratio, text in ((1.25, "세로 그림 자리"), (1.0, "정사각 그림 자리")):
                a = m.addAction(text, lambda ratio=ratio: (self.store.set("cover_ratio", ratio), self.win.lay_out()))
                a.setCheckable(True)
                a.setChecked(self.store.get("cover_ratio", 1.25) == ratio)
        m.exec(e.globalPos())

    def add_covers(self, paths):
        folder, saved = self.store.folder / self.folder, []
        folder.mkdir(exist_ok=True)
        for n, path in enumerate(paths):
            reader = QImageReader(str(path))
            reader.setDecideFormatFromContent(True)
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid() and max(size.width(), size.height()) > 2600:
                reader.setScaledSize(size.scaled(2600, 2600, Qt.KeepAspectRatio))
            image, out = reader.read(), folder / f"{dt.datetime.now():%Y%m%d%H%M%S%f}{n}.png"
            if not image.isNull() and image.save(str(out)):
                saved.append({"path": str(out), "edit": None, "focus": [0.5, 0.5]})
        if saved:
            self.slides.items += saved
            self.slides.index = len(self.slides.items) - len(saved)
            self.slides.save()
        return len(saved)

    def remove_cover(self, i):
        self.slides.anim.stop()
        del self.slides.items[i]
        if self.slides.index > i:
            self.slides.index -= 1
        self.slides.save()

    def edit_cover(self, i=None):
        from PySide6.QtGui import QImage
        from . import cover
        i = self.slides.index if i is None else i
        if not 0 <= i < len(self.slides.items):
            return
        item = self.slides.items[i]
        image = QImage(item["path"])
        if image.isNull():
            return
        self.busy = True
        dialog = cover.CoverEditor(image, item.get("edit"), self.width() / max(1, self.height()), self.win.plain_css())
        self.win.on_top(dialog)
        if dialog.exec():
            self.slides.items[i] = {**item, "edit": dialog.result_edit(), "focus": [0.5, 0.5]}
            self.slides.index = i
            self.slides.save()
        self.busy = False

    def manage(self):
        from . import cover
        self.busy = True
        dialog = cover.CoverManager(self, self.win.plain_css(), IMAGES)
        self.win.on_top(dialog)
        dialog.exec()
        self.busy = False

    # 그림 파일을 이 자리에 끌어다 놓으면 그림으로 들어간다
    def dragEnterEvent(self, e):
        if any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add_covers([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])


class NowCard(QWidget):
    """지금 하는 블록과 다음 블록."""

    def __init__(self, win):
        super().__init__()
        self.win = win

    def paintEvent(self, _):
        p, t, w = QPainter(self), self.win.t, self.win
        now, nxt = w.store.now_next()
        r = QRectF(self.rect())
        p.fillRect(r, w.back(t["soft"]))
        p.setPen(QColor(t["sub"]))
        p.setFont(font(10))
        pad = px(10)
        p.drawText(r.adjusted(pad, px(6), -pad, 0), Qt.AlignLeft | Qt.AlignTop, f"지금 · ~{now['end'] // 60:02d}:{now['end'] % 60:02d}" if now else "지금")
        p.setPen(QColor(t["on_soft"]))
        p.setFont(font(15, 700))
        p.drawText(r.adjusted(pad, px(20), -pad, 0), Qt.AlignLeft | Qt.AlignTop,
                   p.fontMetrics().elidedText(self.win.title_of(now) if now else "비어 있는 시간", Qt.ElideRight, int(r.width() - 2 * pad)))
        p.setFont(font(11))
        p.setPen(QColor(t["sub"]))
        text = f"다음 {nxt['start'] // 60:02d}:{nxt['start'] % 60:02d} {self.win.title_of(nxt)}" if nxt else "오늘 남은 블록 없음"
        p.drawText(r.adjusted(pad, 0, -pad, -px(7)), Qt.AlignLeft | Qt.AlignBottom, p.fontMetrics().elidedText(text, Qt.ElideRight, int(r.width() - 2 * pad)))


class PomoCard(Picture):
    """뽀모도로. 넣은 그림이 칸 전체의 배경이 되고, 그 위에 남은 시간과 단추를 얹는다. 모양은 미니모드와 같다."""

    def __init__(self, win):
        from .mini import PomoFace
        super().__init__(win, "pomo_covers", "pomo", "")
        self.face = PomoFace
        PomoFace.setup_face(self, win, True)
        self.picture = self  # 예전 이름 (V 메뉴의 그림 넘기는 간격)
        self.text = self

    def fit(self):
        self.face.fit_face(self, px(80))

    def refresh(self):
        self.face.refresh(self)

    def paintEvent(self, _):
        self.face.paint_face(self, self.over)

    def arrow(self, pos):
        return 0


class Habits(QWidget):
    """오늘의 작은 루틴. 누르면 하나씩 올라가고(횟수), 체크되거나(한 번), 숫자를 적는다(숫자 목표)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.rows = win, []
        self.setMouseTracking(True)

    def paintEvent(self, _):
        p, t, w = QPainter(self), self.win.t, self.width()
        p.setRenderHint(QPainter.Antialiasing)
        store, today, ink = self.win.store, dt.date.today(), t["side_ink"]
        # 오늘(매일 루틴) / 이번 주(주마다 루틴) 탭
        week_tab = self.win.store.get("habit_tab", "day") == "week"
        p.setFont(font(12, 700))
        self.tabs, x = [], 0
        for key, text in (("day", "오늘 루틴"), ("week", "이번 주 루틴")):
            # 글자를 아래 줄들과 같은 왼쪽 선에 맞추고, 고른 탭은 밑줄로 (둥근 칸은 글자가 안쪽으로 밀려 줄이 안 맞았다)
            on = (key == "week") == week_tab
            tw = p.fontMetrics().horizontalAdvance(text)
            r = QRect(x, 0, tw, px(22))
            p.setPen(QColor(ink if on else t["sub"]))
            p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, text)
            if on:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t["icon"]))
                p.drawRoundedRect(QRectF(x, px(20), tw, px(2)), px(1), px(1))
            self.tabs.append((r.adjusted(-px(4), 0, px(6), 0), key))
            x += tw + px(14)
        self.plus = QRect(w - px(22), 0, px(22), px(22))  # 바로 추가
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["accent"]))
        p.drawRoundedRect(QRectF(self.plus).adjusted(px(2), px(2), -px(2), -px(2)), px(4), px(4))
        draw_icon(p, "plus", self.plus, theme.ink_on(t["accent"]), px(13), 2)
        self.rows, y, line = [], px(30), px(30)  # 탭 아래 여백
        habits = [h for h in store.habits(today) if weekly(h) == week_tab]
        if not habits:
            p.setFont(font(11))
            p.setPen(QColor(t["sub"]))
            hint = "+를 눌러 운동 주 3번 같은\n주마다 루틴을 넣어보세요" if week_tab else "+를 눌러 물 마시기 같은\n루틴을 넣어보세요"
            p.drawText(QRect(0, y, w, px(40)), Qt.AlignLeft | Qt.TextWordWrap, hint)
            return
        for h in habits:
            if y + line > self.height():
                break
            r = QRect(0, y, w, line)
            week = weekly(h)
            v = store.total(h, today)  # 주마다 루틴은 이번 주 합
            done = store.done(h, v)
            p.setPen(QPen(QColor(t["line"]), 1))
            p.drawLine(r.bottomLeft(), r.bottomRight())
            x = 0
            if h.get("how") == "check":
                box = QRectF(px(1), r.center().y() - px(6), px(12), px(12))  # 글자 높이에 맞춘 작은 네모
                p.setPen(QPen(QColor(t["icon"]), px(1.2)))
                p.setBrush(QColor(t["icon"]) if done else Qt.NoBrush)
                p.drawRoundedRect(box, px(2.5), px(2.5))
                if done:
                    draw_icon(p, "check", box.adjusted(-px(1), -px(1), px(1), px(1)).toRect(), "#FFFFFF", px(11), 1.8)
                x = px(19)
            p.setPen(QColor(ink if not done or h.get("how") != "check" else t["sub"]))
            p.setFont(font(13))
            title = f"{h.get('icon', '')} {h['title']}".strip()
            p.drawText(QRect(x, y, w - x, line), Qt.AlignLeft | Qt.AlignVCenter, title)
            tx = x + p.fontMetrics().horizontalAdvance(title) + px(8)
            p.setFont(font(11))
            p.setPen(QColor(t["icon"] if done else t["sub"]))
            cups = []
            if h.get("how") == "count" and h.get("goal", 1) <= 12:
                cup, gap = px(9), px(3)
                need = h["goal"] * (cup + gap)
                if tx + need + px(34) < w:
                    edge = QColor(t["icon"])
                    for i in range(h["goal"]):
                        c = QRectF(tx + i * (cup + gap), r.center().y() - px(6), cup, px(12))
                        p.setPen(QPen(edge, px(1.2)))
                        p.setBrush(QColor(t["accent"]) if i < v else Qt.NoBrush)
                        p.drawRoundedRect(c, px(2), px(2))
                        cups.append(c.adjusted(-gap / 2, -px(6), gap / 2, px(6)))
                    p.setPen(QColor(t["icon"] if done else t["sub"]))
            right = "완료" if (h.get("how") == "check" or week) and done else f"{v:,}/{h.get('goal', 1):,}{h.get('unit', '')}"
            if h.get("how") == "check" and not done:
                right = "0/1"

            p.drawText(QRect(0, y, w, line), Qt.AlignRight | Qt.AlignVCenter, right)
            self.rows.append((r, h, cups))
            y += line

    def at(self, pos):
        return next((h for r, h, _ in self.rows if r.contains(pos)), None)

    def cup_at(self, pos):
        """횟수 칸을 눌렀으면 몇 번째 칸인지 (1부터)."""
        for _, h, cups in self.rows:
            for i, c in enumerate(cups):
                if c.contains(QPointF(pos)):
                    return h, i + 1
        return None, 0

    def mousePressEvent(self, e):
        e.accept()  # 눌림을 받아야 뗄 때(클릭)도 이 칸으로 온다

    def on_plus(self, pos):
        return getattr(self, "plus", QRect()).contains(pos) or (not self.rows and QRect(0, px(30), self.width(), px(40)).contains(pos))

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        tab = any(r.contains(pos) for r, _ in getattr(self, "tabs", []))
        self.setCursor(Qt.PointingHandCursor if tab or self.at(pos) or self.on_plus(pos) else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        pos = e.position().toPoint()
        tab = next((k for r, k in getattr(self, "tabs", []) if r.contains(pos)), None)
        if tab and e.button() == Qt.LeftButton:
            self.win.store.set("habit_tab", tab)
            return self.update()
        if e.button() == Qt.LeftButton and self.on_plus(pos):
            return QTimer.singleShot(0, self.win.add_habit)
        h, n = self.cup_at(pos)
        if h and e.button() == Qt.LeftButton:  # n번째 칸을 누르면 n잔. 이미 n잔이면 하나 줄인다
            today, store = dt.date.today(), self.win.store
            now = store.total(h, today)
            want = n - 1 if now == n else n
            store.add_week(h, today, want) if weekly(h) else store.set_tick(h, today, want)
            return
        h = self.at(pos)
        if not h or e.button() != Qt.LeftButton:
            return
        store, today = self.win.store, dt.date.today()
        v = store.tick(h, today)
        if h.get("how") == "check":
            if weekly(h):  # 이번 주에 한 번: 했으면 이번 주 기록을 비운다
                store.add_week(h, today, 0 if store.total(h, today) else 1)
            else:
                store.set_tick(h, today, 0 if v else 1)
        elif h.get("how") == "number":
            box = QInputDialog(self.win)
            self.win.on_top(box)
            box.setWindowTitle(h["title"])
            box.setLabelText(f"오늘 {h['title']} ({h.get('unit', '')})" +
                             (f"\n이번 주 합 {store.total(h, today):,}/{h.get('goal', 1):,}" if weekly(h) else ""))
            box.setInputMode(QInputDialog.IntInput)
            box.setIntRange(0, 10_000_000)
            box.setIntValue(v)
            if box.exec():
                store.set_tick(h, today, box.intValue())
        else:
            store.set_tick(h, today, v + 1)

    def contextMenuEvent(self, e):
        h = self.at(e.pos())
        m = QMenu(self)
        if h:
            store, today = self.win.store, dt.date.today()
            if h.get("how") == "count":
                if weekly(h):
                    m.addAction("하나 빼기", lambda: store.add_week(h, today, max(0, store.total(h, today) - 1)))
                else:
                    m.addAction("하나 빼기", lambda: store.set_tick(h, today, max(0, store.tick(h, today) - 1)))
            m.addAction("오늘 것 비우기", lambda: store.set_tick(h, today, 0))
            if weekly(h):
                m.addAction("이번 주 것 비우기", lambda: store.add_week(h, today, 0))
                if store.done(h, store.total(h, today)):
                    m.addAction("이번 주는 숨기기", lambda: store.hide_week(h, today))
            m.addSeparator()
            m.addAction("고치기", lambda: self.win.add_habit(h))
            m.addAction("지우기", lambda: store.remove(h["id"]))
            m.addSeparator()
        m.addAction("추가", self.win.add_habit)
        today, store = dt.date.today(), self.win.store
        hidden = [x for x in store.habits(today, hidden=True) if weekly(x) and x.get("hide") == store.period(x, today)[0].isoformat()]
        if hidden:
            m.addAction(f"숨긴 루틴 다시 보기 ({len(hidden)})", lambda: [store.hide_week(x, today, False) for x in hidden])
        m.addAction("이번 주 보기·전체 관리", self.win.edit_habits)
        m.exec(e.globalPos())


class Side(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.picture = Picture(win, "covers", "cover", "우클릭해서 그림 넣기\n(세로·정사각)")
        self.date = Mover(win)
        self.date.paintEvent = self.paint_date
        self.date.mouseDoubleClickEvent = lambda e: e.button() == Qt.LeftButton and QTimer.singleShot(0, lambda: win.set_mini(True))
        self.now = NowCard(win)
        self.pomo = PomoCard(win)
        self.habits = Habits(win)
        box = QVBoxLayout(self)
        box.setSpacing(0)
        for w, k in ((self.picture, 0), (self.date, 0), (self.now, 0), (self.pomo, 0)):
            box.addWidget(w, k)
            box.addSpacing(px(8))
        self.divider = QWidget()  # 뽀모도로와 루틴 사이를 나눈다
        box.addSpacing(px(6))
        box.addWidget(self.divider)
        box.addSpacing(px(12))
        box.addWidget(self.habits, 1)

    def fit(self):
        m = px(14)
        self.layout().setContentsMargins(m, m, m, m)
        w = self.width() - 2 * m
        self.date.setFixedHeight(px(18))
        self.now.setFixedHeight(px(62))
        self.pomo.fit()
        self.pomo.setVisible(self.win.store.get("pomo_on", True))
        # 그림은 폭에 맞춘 높이지만, 창이 낮으면 다른 칸이 겹치지 않게 줄인다
        others = px(18) + px(62) + 3 * px(8) + px(6) + 1 + px(12) + px(24 + 2 * 30)
        if self.pomo.isVisibleTo(self):
            others += self.pomo.height() + px(8)
        room = self.height() - 2 * m - others
        self.picture.setFixedHeight(max(0, min(round(w * self.win.store.get("cover_ratio", 1.25)), room)))
        self.picture.setVisible(room >= px(60) and not self.win.office)
        self.habits.setMinimumHeight(px(60))
        self.divider.setFixedHeight(1)
        self.divider.setStyleSheet(f"background: {self.win.t['line']};")

    def resizeEvent(self, _):
        self.fit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)  # 아래 바탕과 겹쳐 진해지지 않게 바꿔 칠한다
        p.fillRect(self.rect(), self.win.back(self.win.t["side"]))

    def paint_date(self, _):
        p, t = QPainter(self.date), self.win.t
        today = dt.date.today()
        lunar = self.win.lunar(today)
        now = dt.datetime.now()
        p.setPen(QColor(t["sub"]))  # 날짜와 같은 색·글꼴
        p.setFont(font(11))
        clock = f"{'AM' if now.hour < 12 else 'PM'} {(now.hour % 12) or 12:02d}:{now.minute:02d}"
        room = p.fontMetrics().horizontalAdvance(clock)
        p.drawText(self.date.rect(), Qt.AlignRight | Qt.AlignVCenter, clock)
        text = f"{today.month}월 {today.day}일 {WEEK[today.weekday()]}요일" + (f" · 음력 {lunar}" if lunar else "")
        p.drawText(self.date.rect(), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(text, Qt.ElideRight, self.date.width() - room - px(8)))


class Handle(QWidget):
    """왼쪽 판과 시간표 사이. 좌우로 끌면 왼쪽 판 폭이 바뀐다 (캘린더의 그림 높이 조절과 같은 느낌)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.from_ = win, None
        self.setCursor(Qt.SizeHorCursor)
        self.setAttribute(Qt.WA_Hover)

    def paintEvent(self, _):
        p, t = QPainter(self), self.win.t
        p.setRenderHint(QPainter.Antialiasing)
        if self.underMouse() or self.from_ is not None:
            # 캘린더의 그림 높이 손잡이와 같은 모양을 세로로 세운 것
            r = QRectF(self.width() / 2 - 7, self.height() / 2 - 48, 14, 96)
            p.setPen(QPen(QColor("#35313a"), 1.6))
            p.setBrush(QColor(t["strong"]))
            p.drawRoundedRect(r, 7, 7)
            for dx in (-2, 2):
                p.drawLine(QPointF(r.center().x() + dx, r.center().y() - 12), QPointF(r.center().x() + dx, r.center().y() + 12))

    def enterEvent(self, _):
        self.update()

    def leaveEvent(self, _):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.from_ = (e.globalPosition().x(), self.win.side.width())

    def mouseMoveEvent(self, e):
        if self.from_ is not None:
            x0, w0 = self.from_
            w = max(px(200), min(round(w0 + e.globalPosition().x() - x0), self.win.bw - px(420)))
            self.win.side.setFixedWidth(w)
            self.win.side.fit()
            self.win.layout().activate()
            self.win.place_grip()

    def mouseReleaseEvent(self, e):
        if self.from_ is not None:
            self.win.store.set("side_width", self.win.side.width() / SCALE[0])
        self.from_ = None
        self.update()


class VButton(QPushButton):
    """캘린더와 같은 V: 버튼 색 둥근 칸 + 가는 V 선."""

    def __init__(self, win):
        super().__init__()
        self.win, self.open_ = win, False
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("메뉴")

    def paintEvent(self, _):
        p, t = QPainter(self), self.win.t
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["strong"]))
        p.drawRoundedRect(r, px(9), px(9))
        c, up = r.center(), -1 if self.open_ else 1
        p.setPen(QPen(QColor(t["on_strong"]), px(2), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPointF(c.x() - px(5), c.y() - px(2.5) * up), QPointF(c.x(), c.y() + px(2.5) * up), QPointF(c.x() + px(5), c.y() - px(2.5) * up)])


class Chip(QPushButton):
    """자주 쓰는 블록. 누르면 다음 빈 시간에, 끌면 원하는 시간에 들어간다."""

    def __init__(self, win, preset):
        super().__init__(f"+ {preset['title']} {self.length(preset['minutes'])}")
        self.win, self.preset, self.from_ = win, preset, None
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda: win.place_preset(preset))

    @staticmethod
    def length(m):
        return f"{m // 60}h" if m % 60 == 0 else f"{m // 60}h{m % 60}" if m > 60 else f"{m}m"

    def mousePressEvent(self, e):
        self.from_ = e.position()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.from_ is not None and (e.position() - self.from_).manhattanLength() > 8:
            self.from_ = None
            self.setDown(False)
            data = QMimeData()
            data.setData(PRESET_MIME, self.preset["id"].encode())
            drag = QDrag(self)
            drag.setMimeData(data)
            drag.setPixmap(self.grab())
            drag.exec(Qt.CopyAction)


class Main(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        box = QVBoxLayout(self)
        box.setSpacing(px(6))
        self.head = Mover(win)
        self.head.paintEvent = self.paint_head
        self.head.mouseDoubleClickEvent = lambda e: e.button() == Qt.LeftButton and QTimer.singleShot(0, lambda: win.set_mini(True))
        self.head.setToolTip("더블클릭하면 미니모드")
        row = QHBoxLayout(self.head)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(px(2))
        row.addStretch(1)
        self.prev = IconButton(win, "left", "이전", lambda: win.move_view(-1))
        self.next = IconButton(win, "chev", "다음", lambda: win.move_view(1))
        self.today = QPushButton("오늘", objectName="flat")
        self.today.setCursor(Qt.PointingHandCursor)
        self.today.clicked.connect(win.go_today)
        self.office = IconButton(win, "hide", "일코 모드", win.toggle_office)
        self.vee = VButton(win)
        self.vee.clicked.connect(win.open_menu)
        for b in (self.prev, self.next, self.today, self.office):
            row.addWidget(b)
        row.addSpacing(px(6))
        row.addWidget(self.vee)
        # 띄워 둘 때만: 내리기, 닫기(트레이로 숨김)
        self.low = IconButton(win, "minus", "내리기", win.minimize)
        self.shut = IconButton(win, "x", "닫기 (트레이에서 다시 열 수 있어요)", win.hide)
        row.addSpacing(px(4))
        row.addWidget(self.low)
        row.addWidget(self.shut)
        self.week = WeekView(win)
        self.chips = QWidget()
        self.chip_row = QHBoxLayout(self.chips)
        self.chip_row.setContentsMargins(0, 0, 0, 0)
        self.chip_row.setSpacing(px(5))
        box.addWidget(self.head)
        box.addWidget(self.week, 1)
        box.addWidget(self.chips)

    def fit(self):
        m = px(14)
        self.layout().setContentsMargins(m, px(10), m, px(10))
        self.head.setFixedHeight(px(34))
        self.vee.setFixedSize(px(38), px(32))
        self.today.setFixedHeight(px(28))  # 옆의 아이콘 단추와 높이를 맞춘다
        for b in (self.prev, self.next, self.office, self.low, self.shut):
            b.fit()
        self.office.lit = self.win.office
        for b in (self.low, self.shut):
            b.setVisible(not self.win.desk)
        t = self.win.t
        self.setStyleSheet(
            f"QPushButton#flat {{ background: {t['soft']}; color: {t['on_soft']}; border: 0; padding: 0 {px(10)}px; font-size: {px(12)}px; }}"
            f"QPushButton#chip {{ border: 0; padding: {px(5)}px {px(10)}px; font-size: {px(11)}px; color: {t['ink']}; }}"
            f"QPushButton#new {{ background: transparent; border: 1px solid {t['line']}; padding: {px(4)}px {px(10)}px; font-size: {px(11)}px; color: {t['ink']}; }}")
        self.fill_chips(True)

    def fill_chips(self, force=False):
        sign = (repr(self.win.store.presets()), repr(self.win.store.cats()), self.win.t.get("accent"), self.win.t.get("dark"))
        if sign == getattr(self, "sign", None) and not force:
            return  # 그대로면 다시 만들지 않는다
        self.sign = sign
        while self.chip_row.count():
            w = self.chip_row.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        colors, t = self.win.main.week.colors() if hasattr(self.win, "main") else {}, self.win.t
        for pr in self.win.store.presets():
            c = Chip(self.win, pr)
            c.setObjectName("chip")
            c.setStyleSheet(f"background: {colors.get(pr.get('cat'), t['soft'])}; color: {theme.ink_on(colors.get(pr.get('cat'), t['soft']))};")
            c.setToolTip("누르면 다음 빈 시간에, 시간표로 끌면 그 시간에 들어갑니다")
            self.chip_row.addWidget(c)
        new = QPushButton("+ 새 블록", objectName="new")
        new.setCursor(Qt.PointingHandCursor)
        new.clicked.connect(lambda: self.win.new_block(self.win.focus_day, None))
        self.chip_row.addWidget(new)
        self.chip_row.addStretch(1)

    def paint_head(self, _):
        p, t, w = QPainter(self.head), self.win.t, self.win
        p.setPen(QColor(t["ink"]))
        p.setFont(font(19, 700))
        if w.view == "week":
            title, end = "이번 주" if w.week_start == w.monday(dt.date.today()) else f"{w.week_start.month}월", w.week_start + dt.timedelta(6)
            sub = f"{w.week_start.month}.{w.week_start.day} ~ {end.month}.{end.day}"
        else:
            d = w.focus_day
            title, sub = ("오늘" if d == dt.date.today() else f"{d.month}월 {d.day}일"), f"{d.month}.{d.day} {WEEK[d.weekday()]}요일"
        p.drawText(QRect(0, 0, self.head.width(), self.head.height()), Qt.AlignLeft | Qt.AlignVCenter, title)
        x = p.fontMetrics().horizontalAdvance(title) + px(10)
        p.setFont(font(12))
        p.setPen(QColor(t["sub"]))
        p.drawText(QRect(x, 0, self.head.width(), self.head.height()), Qt.AlignLeft | Qt.AlignVCenter, sub)


class Grip(QWidget):
    """오른쪽 아래 모서리. 끌면 창 크기가 바뀐다."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setCursor(Qt.SizeFDiagCursor)
        self.setToolTip("끌어서 창 크기 바꾸기")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.win.t["sub"]))
        n, d = self.width() - px(4), px(4)
        for a in range(3):
            for b in range(3 - a):
                p.drawEllipse(QPointF(n - a * d, n - b * d), px(1.2), px(1.2))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.win.windowHandle().startSystemResize(Qt.RightEdge | Qt.BottomEdge)


class Window(QWidget):
    def __init__(self, store):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.store, self.t, self.ready, self.settings, self.menu = store, {}, False, None, None
        self.mini, self.office, self.pad, self.actions_ = False, False, 0, {}
        self.pin, self.peek_from, self.days_table = None, 0, None
        self.view = store.get("view", "week")
        self.focus_day = dt.date.today()
        self.week_start = self.monday(self.focus_day)
        self.setWindowTitle(winpin.TITLE)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        self.pomo = Pomodoro(store)
        self.prepare_look()
        self.box = QHBoxLayout(self)
        self.box.setContentsMargins(1, 1, 1, 1)
        self.box.setSpacing(0)
        self.side, self.main = Side(self), Main(self)
        self.line = QWidget()
        self.box.addWidget(self.side)
        self.box.addWidget(self.line)
        self.box.addWidget(self.main, 1)
        from .mini import MiniView
        self.mini_view = MiniView(self)
        self.mini_view.hide()
        self.box.addWidget(self.mini_view, 1)
        self.handle = Handle(self)
        self.handle.setParent(self)  # 경계선 위에 떠 있는 손잡이
        self.stickers = Stickers(self)
        self.grip = Grip(self)
        store.on_change = self.changed
        QShortcut(QKeySequence.Undo, self, self.undo)
        self.saver = QTimer(self, singleShot=True, interval=500, timeout=self.save_place)
        self.clock = QTimer(self, singleShot=True, timeout=self.on_minute)  # 분이 바뀌는 순간에 맞춰 다시 그린다
        self.clock.setTimerType(Qt.PreciseTimer)
        self.clock.start(self.until_next_minute())
        self.keeper = QTimer(self, interval=150, timeout=self.keep_place)
        self.redraw_soon = QTimer(self, singleShot=True, interval=30, timeout=self.reload)
        self.day = dt.date.today()
        self.mini = bool(store.get("mini", False))
        self.show_parts()
        self.apply_look()
        self.bring_place()
        self.ready = True

    @staticmethod
    def monday(day):
        return day - dt.timedelta(day.weekday())

    # ── 창 본체(여백을 뺀 부분) — 스티커가 쓰는 이름들 ──
    @property
    def bw(self):
        return self.width() - 2 * self.pad

    @property
    def bh(self):
        return self.height() - 2 * self.pad

    def body(self):
        return self.geometry().adjusted(self.pad, self.pad, -self.pad, -self.pad)

    def set_body(self, r):
        self.setGeometry(r.adjusted(-self.pad, -self.pad, self.pad, self.pad))

    def fit_pad(self):
        pad = px(PAD) if self.stickers.shown else 0
        if pad == self.pad:
            return
        was, ready, self.ready = self.body(), self.ready, False
        self.setMinimumSize(1, 1)
        self.pad = pad
        self.box.setContentsMargins(pad + 1, pad + 1, pad + 1, pad + 1)
        self.set_body(was)
        self.ready = ready

    # ── 모양 ──
    def name(self):
        return "업무 일정" if self.office else "브로콜리 스케줄러"

    @property
    def hide_titles(self):
        return self.office and self.store.get("office_titles", False)

    def title_of(self, blk):
        """지금/다음·미니·뽀모도로에 쓰는 블록 이름. 제목 가리기면 가린다."""
        return "•••" if self.hide_titles else blk["title"]

    def toggle_office(self):
        """일코 모드: 색은 그대로, 그림·스티커를 숨기고 이름·아이콘을 업무용으로 바꾼다."""
        self.store.set("office", not self.office)
        self.stickers.select(None)
        self.apply_look()
        if self.settings and self.settings.isVisible():
            self.settings.later()

    def back(self, color):
        """바탕 색에 진하기(투명도)를 입힌다. 글씨·블록·그림은 그대로 선명하다 (캘린더·투두와 같은 방식)."""
        c = QColor(color)
        c.setAlphaF(max(.02, self.store.get("alpha", 100) / 100))
        return c

    def set_alpha(self, v):
        self.store.set("alpha", v)
        self.update()
        for w in (self.side, self.side.now, self.mini_view.body):
            w.update()

    def plain_css(self):
        return style(plain(self.t["dark"]))

    def on_top(self, dialog):
        """다이얼로그는 늘 브로콜리 창보다 위에 뜬다 (바탕화면에 붙었을 때도, 항상 위일 때도)."""
        dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)

    def lunar(self, day):
        if self.days_table is None:
            import json
            try:
                self.days_table = json.loads((HERE / "data" / "days.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.days_table = {}
        v = self.days_table.get(day.strftime("%Y%m%d"))
        return v[0] if v else ""

    def prepare_look(self):
        s = self.store
        SCALE[0] = s.get("scale", 100) / 100
        TEXT[0] = s.get("text", 100) / 100
        set_family(s.get("font", ""))
        self.office = bool(s.get("office", False))
        self.t = theme.make(s.get("theme", "broccoli"), s.get("dark", False), s.get("own"))

    def apply_look(self):
        self.prepare_look()
        t = self.t
        self.setWindowIcon(self.icon())
        p = plain(t["dark"])
        QApplication.instance().setStyleSheet(
            f"QMenu {{ background: {p['paper']}; color: {p['ink']}; border: 1px solid {p['edge']}; padding: 4px 0; "
            f"font-family: '{font(13).family()}'; font-size: {font(13).pixelSize()}px; }} QMenu::item {{ padding: {px(6)}px {px(22)}px; }} "
            f"QMenu::item:selected {{ background: {t['soft']}; color: {t['on_soft']}; }} QMenu::item:disabled {{ color: {p['off']}; }}"
            f"QMenu::separator {{ height: 1px; background: {p['line']}; margin: 4px 0; }}"
            "QToolTip { color: #35313A; background: #FFFFFF; border: 1px solid #C9C5CD; padding: 3px; }")
        self.side.setFixedWidth(px(self.store.get("side_width", 270)))
        self.handle.setFixedWidth(18)
        self.line.setFixedWidth(1)
        self.line.setStyleSheet(f"background: {t['line']};")
        self.side.fit()
        self.main.fit()
        self.lay_out()
        self.reload()
        if "icon" in self.actions_:
            self.actions_["icon"]()

    def icon(self):
        if self.office and self.store.get("office_icon", True):
            return QIcon(str(HERE / "data" / "office.ico"))
        return ownicon.get(self.store.folder, HERE / "data" / "icon.ico")

    def lay_out(self):
        self.fit_pad()
        if self.mini:
            from .mini import WIDTH
            self.mini_view.fit()
            self.setFixedSize(px(WIDTH) + 2 * self.pad, self.mini_view.height_for() + 2 * self.pad)
        else:
            self.side.fit()
            self.setMinimumSize(px(700) + 2 * self.pad, px(460) + 2 * self.pad)
            self.setMaximumSize(16777215, 16777215)
        self.stickers.arrange()
        self.place_grip()
        self.update()

    def show_parts(self):
        for w in (self.side, self.line, self.main, self.handle, self.grip):
            w.setVisible(not self.mini)
        self.mini_view.setVisible(self.mini)

    def set_mini(self, on):
        """미니모드: 지금·다음(과 뽀모도로)만 작게. 더블클릭으로 오가고, 자리는 따로 기억한다."""
        if on == self.mini:
            return
        self.save_place()
        self.ready = False
        self.stickers.select(None)
        self.mini = on
        self.store.set("mini", on)
        self.setMinimumSize(1, 1)
        self.setMaximumSize(16777215, 16777215)
        self.show_parts()
        for pic in (self.side.pomo, self.mini_view.band):  # 두 곳이 같은 뽀모도로 그림 목록을 쓴다
            pic.slides.items = self.store.get("pomo_covers") or []
            pic.slides.index = min(pic.slides.index, max(0, len(pic.slides.items) - 1))
        self.lay_out()
        self.bring_place()
        self.place_mode()
        self.reload()
        self.ready = True
        if self.menu and self.menu.isVisible():
            self.menu.close()
        if self.settings and self.settings.isVisible():
            self.settings.later()

    def set_mini_pomo(self, on):
        self.store.set("mini_pomo", on)
        if self.mini:
            was = self.body()
            self.setMinimumSize(1, 1)
            self.setMaximumSize(16777215, 16777215)
            self.lay_out()
            self.set_body(QRect(was.topLeft(), self.body().size()))

    def place_grip(self):
        if self.mini:
            return
        x = self.side.geometry().right() + 1
        self.handle.setGeometry(x - 9, self.pad + 1, 18, self.bh - 2)
        self.handle.raise_()
        n = px(16)
        self.grip.setGeometry(self.width() - self.pad - n - 1, self.height() - self.pad - n - 1, n, n)
        self.grip.raise_()

    def resizeEvent(self, _):
        self.place_grip()
        QTimer.singleShot(0, self.place_grip)  # 레이아웃이 자리 잡은 뒤에 한 번 더
        self.stickers.arrange()
        if self.ready and not self.mini:
            self.store.set("size", [self.bw / SCALE[0], self.bh / SCALE[0]])
            self.saver.start()

    def moveEvent(self, _):
        if self.ready:
            self.saver.start()

    def paintEvent(self, _):
        p, t = QPainter(self), self.t
        whole = self.rect().adjusted(self.pad, self.pad, -self.pad, -self.pad)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(whole, self.back(t["body"]))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setPen(QColor(t["line"]))
        p.drawRect(whole.adjusted(0, 0, -1, -1))

    # ── 내용 ──
    def changed(self):
        """저장소가 바뀌면 (여러 번이어도) 한 번만 다시 그린다."""
        self.redraw_soon.start()

    def reload(self):
        if self.mini:
            self.mini_view.body.update()
            self.mini_view.band.update()
        self.main.fill_chips()
        for w in (self.main.week, self.main.head, self.side.now, self.side.habits, self.side.date, self.side.pomo.text):
            w.update()

    @staticmethod
    def until_next_minute():
        now = dt.datetime.now()
        return int((60 - now.second - now.microsecond / 1e6) * 1000) + 30

    def on_minute(self):
        self.minute()
        self.clock.start(self.until_next_minute())

    def minute(self):
        if self.day != dt.date.today():
            moved_week = self.week_start == self.monday(self.day)
            self.day = dt.date.today()
            if moved_week:
                self.week_start = self.monday(self.day)
            if self.focus_day < self.day:
                self.focus_day = self.day
            self.store.backup()
        self.reload()

    def undo(self):
        self.store.undo()

    # ── 보기 ──
    def set_view(self, view):
        self.view = view
        self.store.set("view", view)
        self.reload()

    def move_view(self, step):
        if self.view == "week":
            self.week_start += dt.timedelta(7 * step)
            self.focus_day = self.week_start if self.week_start != self.monday(dt.date.today()) else dt.date.today()
        else:
            self.focus_day += dt.timedelta(step)
            self.week_start = self.monday(self.focus_day)
        self.reload()

    def go_today(self):
        self.focus_day = dt.date.today()
        self.week_start = self.monday(self.focus_day)
        self.reload()

    # ── 블록 넣기·고치기 ──
    def new_block(self, day, minute):
        from .dialogs import BlockEditor
        if minute is None:
            now = dt.datetime.now()
            minute = (now.hour * 60 + now.minute + 29) // 30 * 30 if day == dt.date.today() else 9 * 60
        dialog = BlockEditor(self, None, day, min(minute, 23 * 60))
        if dialog.exec() and dialog.result_ and dialog.result_[0] == "once":
            self.ask_overlap(dialog.result_[4], dialog.result_[2], dialog.result_[3])

    def edit_block(self, blk, day):
        from .dialogs import BlockEditor
        item = self.store.one(blk["block"] if blk["source"] == "routine" else blk["id"])
        if item:
            dialog = BlockEditor(self, item, day)
            if dialog.exec() and dialog.result_ and dialog.result_[0] == "once":
                self.ask_overlap(dialog.result_[4], dialog.result_[2], dialog.result_[3])

    def postpone(self, blk, day, days=1):
        """블록을 다른 날로 미루기. 그날만 블록은 날짜만 바꾸고, 루틴은 이날을 빼고 그날에 한 번 넣는다."""
        to = day + dt.timedelta(days)
        if blk["source"] == "once":
            item = self.store.one(blk["id"])
            if not item:
                return
            self.store.put("once", dict({k: v for k, v in item.items() if k not in ("id", "kind")}, date=to.isoformat()), item["id"])
        else:
            item = self.store.one(blk["block"])
            if not item:
                return
            self.store.change_day(day, item["id"], "skip")
            self.store.put("once", {"date": to.isoformat(), "title": item["title"], "cat": item.get("cat"),
                                    "start": blk.get("start", item["start"]), "end": blk.get("end", item["end"])})
        self.ask_overlap(to, blk.get("start", 0), blk.get("end", 0))

    def delete_routine(self, blk):
        self.store.remove(blk["block"])

    def ask_overlap(self, day, start, end):
        """그날만 넣은 블록이 루틴과 겹치면 한 번 묻는다."""
        from .dialogs import AskOverlap
        hits = self.store.overlapped(day, start, end)
        if not hits:
            return
        ask = AskOverlap(self, [h["title"] for h in hits], self.store.get("overlap", "push"))
        if ask.exec() and ask.choice:
            self.store.choose(day, [h["block"] for h in hits], ask.choice)

    def place_preset(self, preset, day=None, minute=None):
        """자주 쓰는 블록 넣기. 시간을 안 주면 그날(보통 오늘)의 다음 빈 시간."""
        day = day or (self.focus_day if self.view == "day" else dt.date.today())
        length = preset["minutes"]
        if minute is None:
            shown, _ = self.store.day(day)
            now = dt.datetime.now()
            minute = (now.hour * 60 + now.minute + 4) // 5 * 5 if day == dt.date.today() else 9 * 60
            for b in sorted(shown, key=lambda b: b["start"]):
                if b["start"] < minute + length and minute < b["end"] and b["source"] != "routine":
                    minute = b["end"]
            minute = min(minute, 24 * 60 - length)
        start, end = minute, min(24 * 60, minute + length)
        self.store.put("once", {"date": day.isoformat(), "title": preset["title"], "cat": preset.get("cat"), "start": start, "end": end})
        self.ask_overlap(day, start, end)

    # ── 메뉴·설정·작은 루틴 ──
    def open_menu(self):
        from .menu import VMenu
        if self.menu and self.menu.isVisible():
            self.menu.close()
            return
        self.menu = VMenu(self)
        self.main.vee.open_ = True
        self.main.vee.update()
        self.menu.show_below(self.main.vee)

    def menu_closed(self):
        self.main.vee.open_ = False
        self.main.vee.update()

    def open_settings(self, tab=0):
        from .settings import Settings
        if not self.settings:
            self.settings = Settings(self)
        self.settings.open_at(tab)

    def add_habit(self, habit=None):
        from .dialogs import QuickHabit
        if habit is None and self.store.get("habit_tab", "day") == "week":
            habit = {"per": "week"}  # 이번 주 탭에서 +: 주마다 루틴으로 시작
        QuickHabit(self, habit).exec()
        self.reload()

    def import_calendar(self):
        """그때그때 가져오기: 먼저 캘린더 일정을 새로 받고, 받은 뒤에 고르는 창을 연다."""
        from .dialogs import CalImport
        link = self.actions_.get("link")
        if link and link().client:
            link().fetch_calendar(lambda ok: CalImport(self).exec())
        else:
            CalImport(self).exec()

    def edit_habits(self):
        from .dialogs import HabitEditor
        HabitEditor(self).exec()
        self.reload()

    def edit_routines(self):
        from .dialogs import RoutineList
        RoutineList(self).exec()

    # ── 붙이기 / 띄우기 ──
    @property
    def desk(self):
        return self.store.get("mode", "desk") == "desk"

    def set_mode(self, mode):
        self.store.set("mode", mode)
        self.place_mode()
        self.main.fit()

    def minimize(self):
        """작업 표시줄에 안 나오는 창은 내려놓을 곳이 없어서 트레이로 숨긴다."""
        self.showMinimized() if self.on_taskbar() else self.hide()

    def set_top(self, on):
        self.store.set("on_top", on)
        self.place_mode()

    def place_mode(self):
        if not winpin.WINDOWS:
            return
        try:
            if self.mini and self.store.get("mini_top", False):  # 미니모드일 때만 항상 위에 (붙이기·띄우기와 상관없이)
                self.keeper.stop()
                self.pin = None
                winapi.set_top(self, True)
            elif self.desk:
                hwnd = int(self.winId())
                if not self.pin or self.pin.hwnd != hwnd:
                    self.pin = winpin.DesktopPin(hwnd)
                self.pin.apply()
                self.keeper.start()
            else:
                self.keeper.stop()
                self.pin = None
                winapi.set_top(self, self.store.get("on_top", False))
        except Exception:  # 바탕화면에 못 붙여도 창은 떠야 한다
            sys.excepthook(*sys.exc_info())

    def keep_place(self):
        if not self.pin or not self.isVisible():
            return
        if self.pin.peek:
            if time.monotonic() - self.peek_from > 0.7 and QApplication.applicationState() != Qt.ApplicationActive:
                self.pin.set_peek(False)
        else:
            self.pin.tick()

    # ── 자리 ──
    def bring_place(self):
        spot, size = self.store.get("place_mini" if self.mini else "place"), self.store.get("size") or SIZE
        w, h = px(size[0]), px(size[1])
        if self.mini:
            w, h = self.bw, self.bh
            if not spot:  # 처음 미니모드: 큰 창의 오른쪽 위에
                g = self.store.get("place") or [0, 0]
                spot = [g[0] + px(size[0]) - w, g[1]]
        if spot:
            r = QRect(spot[0], spot[1], w, h)
        else:
            a = QGuiApplication.primaryScreen().availableGeometry()
            r = QRect(a.center().x() - w // 2, a.center().y() - h // 2, w, h)
        screen = QGuiApplication.screenAt(r.center()) or QGuiApplication.primaryScreen()
        a = screen.availableGeometry()
        r.setSize(r.size().boundedTo(a.size()))
        r.moveTo(max(a.left(), min(r.left(), a.right() - r.width() + 1)), max(a.top(), min(r.top(), a.bottom() - r.height() + 1)))
        self.set_body(r)

    def save_place(self):
        self.store.set("place_mini" if self.mini else "place", [self.x() + self.pad, self.y() + self.pad])

    def set_scale(self, percent):
        if percent == self.store.get("scale", 100):
            return
        self.save_place()
        self.store.set("scale", percent)
        self.ready = False
        self.apply_look()
        self.bring_place()
        self.ready = True

    # ── 보이기 ──
    def on_taskbar(self):
        return not self.store.get("hide_taskbar", False)

    def update_taskbar(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
            self.show()

    def showEvent(self, _):
        winapi.set_taskbar(self, self.on_taskbar())
        winapi.allow_minimize(self)
        self.place_mode()
        self.side.picture.slides.preload()

    def come(self):
        self.show()
        if self.isMinimized():
            self.showNormal()
        self.peek_from = time.monotonic()
        if self.pin:
            self.pin.set_peek(True)
        self.raise_()
        self.activateWindow()
        winapi.to_front(self)

    def toggle_shown(self):
        self.come() if not self.isVisible() or self.isMinimized() else self.hide()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.WindowStateChange and self.isMaximized():
            QTimer.singleShot(0, self.showNormal)

    def mousePressEvent(self, e):
        self.setFocus()
        if self.pad and e.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()

    # 그림 파일을 창에 끌어다 놓으면 스티커로 붙는다 (그림 자리에 놓으면 그림으로)
    def dragEnterEvent(self, e):
        if any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        spot = e.position() - QPointF(self.pad, self.pad)
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.stickers.add_file(u.toLocalFile(), spot)

    def closeEvent(self, e):
        e.ignore()
        self.hide()

    # ── 윈도우 메시지 ──
    def edge(self, pos):
        k, w, h = 6, self.bw, self.bh
        pos -= QPoint(self.pad, self.pad)
        if not (0 <= pos.x() < w and 0 <= pos.y() < h):
            return ""
        v = "t" if pos.y() < k else "b" if pos.y() >= h - k else ""
        return v + ("l" if pos.x() < k else "r" if pos.x() >= w - k else "")

    def nativeEvent(self, kind, pointer):
        if winapi.WINDOWS and bytes(kind) == b"windows_generic_MSG" and self.__dict__.get("ready") is not None:
            try:
                msg, wp, lp = winapi.message(pointer)
                if msg == winapi.WM_NCHITTEST:
                    pos = self.mapFromGlobal(QCursor.pos())
                    side = self.edge(pos)
                    if side and self.childAt(pos) is not self.stickers.touch:
                        return True, winapi.EDGES[side]
                elif msg == winapi.WM_SETCURSOR and lp & 0xFFFF == 1:
                    child = self.childAt(self.mapFromGlobal(QCursor.pos())) or self
                    if winapi.show_cursor(child.cursor().shape().name):
                        return True, 1
                elif msg == winapi.WM_MOVING:
                    dpr = self.devicePixelRatioF()
                    winapi.snap(lp, round(self.pad * dpr), round(14 * dpr))
                    return True, 1
                elif msg == winapi.WAKE:
                    QTimer.singleShot(0, self.come)
                    return True, 0
                elif msg == winapi.WM_HOTKEY:  # 일코 모드 단축키
                    QTimer.singleShot(0, self.toggle_office)
                    return True, 0
                elif self.pin:
                    self.pin.filter(pointer)
            except Exception:
                pass
        return False, 0
