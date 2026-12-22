"""미니모드: 지금 블록과 다음 블록만 작게. 설정에 따라 위에 뽀모도로 띠가 붙는다."""
import datetime as dt

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QVBoxLayout, QWidget

from . import theme
from .common import draw_icon, font, px
from .store import hm

WIDTH = 300


class PomoButton(QAbstractButton):
    """미니 뽀모도로의 아이콘 단추: play / pause / skip / stop."""

    def __init__(self, win, shape, tip, act, main=False):
        super().__init__()
        self.win, self.shape, self.main = win, shape, main
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.clicked.connect(act)

    def fit(self):
        self.setFixedSize(px(28), px(24))

    def paintEvent(self, _):
        p, t = QPainter(self), self.win.t
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.NoPen)
        if self.main:
            p.setBrush(QColor(t["accent"]))
        else:
            p.setBrush(QColor(255, 255, 255, 90 if self.underMouse() else 50))
        p.drawRoundedRect(r, px(4), px(4))
        p.setBrush(QColor(theme.ink_on(t["accent"]) if self.main else "#FFFFFF"))
        c, k = r.center(), px(1)
        if self.shape == "pause":
            p.drawRect(QRectF(c.x() - 5 * k, c.y() - 6 * k, 3.5 * k, 12 * k))
            p.drawRect(QRectF(c.x() + 1.5 * k, c.y() - 6 * k, 3.5 * k, 12 * k))
        elif self.shape == "play":
            p.drawPolygon(QPolygonF([QPointF(c.x() - 4 * k, c.y() - 6 * k), QPointF(c.x() + 6 * k, c.y()), QPointF(c.x() - 4 * k, c.y() + 6 * k)]))
        elif self.shape == "skip":
            p.drawPolygon(QPolygonF([QPointF(c.x() - 6 * k, c.y() - 6 * k), QPointF(c.x() + 2 * k, c.y()), QPointF(c.x() - 6 * k, c.y() + 6 * k)]))
            p.drawRect(QRectF(c.x() + 3 * k, c.y() - 6 * k, 2.5 * k, 12 * k))
        else:
            p.drawRect(QRectF(c.x() - 5 * k, c.y() - 5 * k, 10 * k, 10 * k))


class Band(QWidget):
    """뽀모도로 띠. 그림은 큰 화면의 뽀모도로 그림을 같이 쓴다."""

    def __init__(self, win):
        super().__init__()
        self.win, self.pomo = win, win.pomo
        self.setMouseTracking(True)
        row = QHBoxLayout(self)
        row.addStretch(1)
        self.go = PomoButton(win, "play", "시작", self.pomo.toggle, main=True)
        self.skip = PomoButton(win, "skip", "건너뛰기", self.pomo.skip)
        self.stop = PomoButton(win, "stop", "멈춤", self.pomo.stop)
        for b in (self.go, self.skip, self.stop):
            row.addWidget(b)
        self.pomo.changed.connect(self.refresh)

    def fit(self):
        self.setFixedHeight(px(62))
        self.layout().setContentsMargins(0, 0, px(12), 0)
        self.layout().setSpacing(px(6))
        for b in (self.go, self.skip, self.stop):
            b.fit()
        self.refresh()

    def refresh(self):
        p = self.pomo
        self.go.shape = "pause" if p.running else "play"
        self.go.setToolTip("일시정지" if p.running else "다시 시작" if p.paused else "시작")
        self.skip.setVisible(p.phase != "idle")
        self.stop.setVisible(p.phase != "idle")
        self.go.update()
        self.update()

    def paintEvent(self, _):
        p, t = QPainter(self), self.win.t
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        slides = self.win.side.pomo.slides
        if slides.items:
            slides.paint(p, r, False)
            shade = QLinearGradient(0, 0, r.width(), 0)
            shade.setColorAt(0, QColor(0, 0, 0, 150))
            shade.setColorAt(1, QColor(0, 0, 0, 30))
            p.fillRect(r, shade)
        else:
            p.fillRect(r, QColor("#3A4334" if not t["dark"] else "#2E2E33"))
        now, _ = self.win.store.now_next()
        label = self.pomo.label() + (f" · {now['title']}" if now and self.pomo.phase == "focus" else "")
        w = self.width() - px(120)
        p.setPen(QColor(255, 255, 255, 200))
        p.setFont(font(10))
        p.drawText(QRect(px(12), px(7), w, px(15)), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(label, Qt.ElideRight, w))
        p.setPen(QColor("#FFFFFF"))
        p.setFont(font(24, 700))
        p.drawText(QRect(px(12), px(22), w, px(32)), Qt.AlignLeft | Qt.AlignVCenter, self.pomo.text())
        if self.pomo.phase != "idle":  # 이번 집중·휴식이 얼마나 지났는지
            whole = self.pomo.minutes(self.pomo.phase) * 60
            part = 1 - self.pomo.left() / max(1, whole)
            p.fillRect(QRectF(0, r.height() - px(3), r.width(), px(3)), QColor(255, 255, 255, 40))
            p.fillRect(QRectF(0, r.height() - px(3), r.width() * part, px(3)), QColor(t["accent"]))

    def mouseDoubleClickEvent(self, e):
        self.win.mini_view.mouseDoubleClickEvent(e)


class MiniView(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.from_ = None
        self.band = Band(win)
        box = QVBoxLayout(self)
        box.setContentsMargins(1, 1, 1, 1)
        box.setSpacing(0)
        box.addWidget(self.band)
        self.body = QWidget()
        self.body.paintEvent = self.paint_body
        self.body.setMouseTracking(True)
        self.body.mouseMoveEvent = self.body_move
        self.body.mousePressEvent = self.body_press
        self.body.mouseReleaseEvent = self.body_release
        self.body.mouseDoubleClickEvent = self.mouseDoubleClickEvent
        box.addWidget(self.body, 1)
        self.win.pomo.changed.connect(self.band.update)

    def shows_pomo(self):
        return self.win.store.get("mini_pomo", True)

    def height_for(self):
        return px(78) + (px(62) if self.shows_pomo() else 0) + 2

    def fit(self):
        self.band.setVisible(self.shows_pomo())
        self.band.fit()

    def big_rect(self):
        return QRect(self.body.width() - px(30), px(5), px(22), px(22))

    # 몸통: 지금 / 다음
    def paint_body(self, _):
        p, t, w, s = QPainter(self.body), self.win.t, self.body.width(), self.win.store
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.body.rect(), QColor(t["body"]))
        now, nxt = s.now_next()
        clock = dt.datetime.now()
        minute = clock.hour * 60 + clock.minute
        pad = px(14)
        p.setFont(font(10))
        p.setPen(QColor(t["sub"]))
        p.drawText(QRect(pad, px(6), w, px(14)), Qt.AlignLeft | Qt.AlignVCenter, "지금")
        draw_icon(p, "big", self.big_rect(), t["icon"], px(14), 1.5)
        if now:
            color = self.win.main.week.colors().get(now.get("cat"), t["accent"])
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.mix(color, "#000000", .15)))
            p.drawRoundedRect(QRectF(pad, px(24), px(4), px(16)), 2, 2)
            left = now["end"] - minute
            right = f"~{hm(now['end'])} · " + (f"{left // 60}시간 {left % 60}분 남음" if left >= 60 else f"{left}분 남음")
            p.setFont(font(11))
            p.setPen(QColor(t["sub"]))
            room = p.fontMetrics().horizontalAdvance(right)
            p.drawText(QRect(0, px(21), w - pad, px(22)), Qt.AlignRight | Qt.AlignVCenter, right)
            p.setPen(QColor(t["ink"]))
            p.setFont(font(15, 700))
            title = p.fontMetrics().elidedText(now["title"], Qt.ElideRight, w - 2 * pad - room - px(18))
            p.drawText(QRect(pad + px(10), px(21), w, px(22)), Qt.AlignLeft | Qt.AlignVCenter, title)
            part = (minute - now["start"]) / max(1, now["end"] - now["start"])
            p.fillRect(QRectF(pad, px(46), w - 2 * pad, px(3)), QColor(t["line"]))
            p.fillRect(QRectF(pad, px(46), (w - 2 * pad) * min(1, max(0, part)), px(3)), QColor(t["accent"]))
        else:
            p.setPen(QColor(t["ink"]))
            p.setFont(font(15, 700))
            p.drawText(QRect(pad, px(21), w, px(22)), Qt.AlignLeft | Qt.AlignVCenter, "비어 있는 시간")
        y = self.body.height() - px(24)
        p.fillRect(QRectF(0, y, w, px(24)), QColor(t["soft"]))
        p.setFont(font(11))
        p.setPen(QColor(t["on_soft"]))
        if nxt:
            text = f"다음  {hm(nxt['start'])} {nxt['title']}"
            if not now:
                gap = nxt["start"] - minute
                text += f" ({gap // 60}시간 뒤)" if gap >= 60 else f" ({gap}분 뒤)"
        else:
            text = "오늘 남은 블록 없음"
        p.drawText(QRect(pad, int(y), w - 2 * pad, px(24)), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(text, Qt.ElideRight, w - 2 * pad))

    def body_move(self, e):
        pos = e.position().toPoint()
        self.body.setCursor(Qt.PointingHandCursor if self.big_rect().contains(pos) else Qt.ArrowCursor)
        if self.from_ is not None and (e.position() - self.from_).manhattanLength() > 3:
            self.from_ = None
            self.win.windowHandle().startSystemMove()

    def body_press(self, e):
        if e.button() == Qt.LeftButton and not self.big_rect().contains(e.position().toPoint()):
            self.from_ = e.position()

    def body_release(self, e):
        self.from_ = None
        if e.button() == Qt.LeftButton and self.big_rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, lambda: self.win.set_mini(False))

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            QTimer.singleShot(0, lambda: self.win.set_mini(False))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.win.windowHandle().startSystemMove()

    def contextMenuEvent(self, e):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("원래 크기로", lambda: self.win.set_mini(False))
        shown = m.addAction("뽀모도로 보이기", lambda: self.win.set_mini_pomo(not self.shows_pomo()))
        shown.setCheckable(True)
        shown.setChecked(self.shows_pomo())
        m.addAction("설정", self.win.open_settings)
        if not self.win.desk:
            m.addSeparator()
            m.addAction("내리기", self.win.minimize)
            m.addAction("닫기", self.win.hide)
        m.exec(e.globalPos())
