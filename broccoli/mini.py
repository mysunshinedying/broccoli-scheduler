"""미니모드: 지금 블록과 다음 블록만 작게. 설정에 따라 위에 뽀모도로 띠가 붙는다."""
import datetime as dt

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPolygonF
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
            p.setBrush(QColor(0, 0, 0, 120 if self.underMouse() else 80))  # 밝은 그림 위에서도 보이게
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


_shadows = {}


def soft_shadow(text, f, size, align, dark, blur):
    """글자 모양을 흐리게 번진 그림자 그림으로. 같은 글자는 다시 만들지 않는다."""
    key = (text, f.toString(), size.width(), size.height(), int(align), dark, blur)
    if key not in _shadows:
        from PySide6.QtGui import QImage
        from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene
        from PySide6.QtGui import QPixmap
        m = blur * 2
        img = QImage(size.width() + 2 * m, size.height() + 2 * m, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        q = QPainter(img)
        q.setFont(f)
        q.setPen(QColor(0, 0, 0, 200) if dark else QColor(255, 255, 255, 220))
        q.drawText(QRect(m, m, size.width(), size.height()), align, text)
        q.end()
        scene = QGraphicsScene()
        item = QGraphicsPixmapItem(QPixmap.fromImage(img))
        effect = QGraphicsBlurEffect()
        effect.setBlurRadius(blur)
        effect.setBlurHints(QGraphicsBlurEffect.QualityHint)
        item.setGraphicsEffect(effect)
        scene.addItem(item)
        out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        q = QPainter(out)
        scene.render(q, QRectF(out.rect()), QRectF(0, 0, img.width(), img.height()))
        q.end()
        if len(_shadows) > 40:
            _shadows.clear()
        _shadows[key] = (out, m)
    return _shadows[key]


def shadow_text(p, rect, align, text, color="#FFFFFF"):
    """그림 위 글자: 진한 그라데이션 대신 은은하게 번진 그림자로 읽히게. 글자가 어두우면 밝은 번짐."""
    dark = theme.light(color) > .35
    img, m = soft_shadow(text, p.font(), rect.size(), align, dark, max(4, px(6)))
    p.drawImage(rect.x() - m, rect.y() - m + 1, img)
    p.setPen(QColor(color))
    p.drawText(rect, align, text)


class PomoFace:
    """큰 화면 뽀모도로 칸과 미니모드 뽀모도로 띠가 같이 쓰는 모양:
    왼쪽에 '집중 1/4' 바로 아래 남은 시간, 오른쪽에 아이콘 단추 (가운데 줄 맞춤), 맨 아래 진행 줄."""

    def setup_face(self, win, big):
        self.win, self.pomo, self.big = win, win.pomo, big
        row = QHBoxLayout(self)
        row.addStretch(1)
        self.go = PomoButton(win, "play", "시작", self.pomo.toggle, main=True)
        self.skip = PomoButton(win, "skip", "건너뛰기", self.pomo.skip)
        self.stop = PomoButton(win, "stop", "멈춤", self.pomo.stop)
        for b in (self.go, self.skip, self.stop):
            row.addWidget(b)
        self.pomo.changed.connect(self.refresh)

    def fit_face(self, height):
        self.setFixedHeight(height)
        self.layout().setContentsMargins(0, 0, px(12), 0)
        self.layout().setSpacing(px(5))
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

    def arrow(self, pos):
        return 0  # 단추 자리와 겹쳐서 화살표는 안 쓴다 (넘기기는 우클릭·자동)

    def paint_face(self, hover):
        p, t = QPainter(self), self.win.t
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)
        r = QRectF(self.rect())
        if self.slides.items and not self.win.office:  # 일코 모드에서는 그림 없이
            self.slides.paint(p, r, False)
            shade = QLinearGradient(0, 0, r.width(), 0)  # 아주 옅게만
            shade.setColorAt(0, QColor(0, 0, 0, 60))
            shade.setColorAt(.6, QColor(0, 0, 0, 15))
            shade.setColorAt(1, QColor(0, 0, 0, 0))
            p.fillRect(r, shade)
        else:
            p.fillRect(r, QColor("#2E2E33" if t["dark"] else "#3A4334"))
            if self.big and not self.win.office:
                p.setPen(QColor(255, 255, 255, 110))
                p.setFont(font(9))
                p.drawText(r.adjusted(0, px(5), -px(8), 0), Qt.AlignRight | Qt.AlignTop, "우클릭해서 배경 그림 넣기")
        now, _ = self.win.store.now_next()
        label = self.pomo.label() + (f" · {self.win.title_of(now)}" if now and self.pomo.phase == "focus" else "")
        buttons = sum(b.width() + px(5) for b in (self.go, self.skip, self.stop) if b.isVisible())
        w = int(r.width()) - px(24) - buttons
        size = 26 if self.big else 24
        top = int(r.height() / 2) - px(size // 2 + 9)  # 글씨 두 줄을 한 덩어리로 가운데에
        store = self.win.store
        ink = store.get("pomo_ink") or "#FFFFFF"  # 뽀모도로 글씨만 따로 (설정 → 뽀모도로)
        family = store.get("pomo_font") or ""
        small, large = font(10, 600), font(size, 700)
        if family:
            small.setFamily(family)
            large.setFamily(family)
        p.setFont(small)
        shadow_text(p, QRect(px(12), top, w, px(15)), Qt.AlignLeft | Qt.AlignVCenter,
                    p.fontMetrics().elidedText(label, Qt.ElideRight, w), ink)
        p.setFont(large)
        shadow_text(p, QRect(px(12), top + px(13), w, px(size + 8)), Qt.AlignLeft | Qt.AlignVCenter, self.pomo.text(), ink)
        if self.pomo.phase != "idle":  # 이번 집중·휴식이 얼마나 지났는지
            whole = self.pomo.minutes(self.pomo.phase) * 60
            part = 1 - self.pomo.left() / max(1, whole)
            p.fillRect(QRectF(0, r.height() - px(3), r.width(), px(3)), QColor(255, 255, 255, 60))
            p.fillRect(QRectF(0, r.height() - px(3), r.width() * part, px(3)), QColor(t["accent"]))


def make_band(win):
    from .view import Picture

    class Band(PomoFace, Picture):
        """미니모드 뽀모도로 띠. 그림은 큰 화면의 뽀모도로 그림과 같은 목록을 쓰지만, 크기에 맞게 따로 그린다."""

        def __init__(self):
            Picture.__init__(self, win, "pomo_covers", "pomo", "")
            self.setup_face(win, False)
            self.setAcceptDrops(False)  # 미니모드에 끌어다 놓은 그림은 스티커로 (에그투두와 같게)

        def fit(self):
            self.fit_face(px(62))

        def paintEvent(self, _):
            self.paint_face(self.over)

        def mouseDoubleClickEvent(self, e):
            win.mini_view.mouseDoubleClickEvent(e)

    return Band()


class MiniView(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.from_ = None
        self.band = make_band(win)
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
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.body.rect(), self.win.back(t["body"]))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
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
            title = p.fontMetrics().elidedText(self.win.title_of(now), Qt.ElideRight, w - 2 * pad - room - px(18))
            p.drawText(QRect(pad + px(10), px(21), w, px(22)), Qt.AlignLeft | Qt.AlignVCenter, title)
            part = (minute - now["start"]) / max(1, now["end"] - now["start"])
            p.fillRect(QRectF(pad, px(46), w - 2 * pad, px(3)), QColor(t["line"]))
            p.fillRect(QRectF(pad, px(46), (w - 2 * pad) * min(1, max(0, part)), px(3)), QColor(t["accent"]))
        else:
            p.setPen(QColor(t["ink"]))
            p.setFont(font(15, 700))
            p.drawText(QRect(pad, px(21), w, px(22)), Qt.AlignLeft | Qt.AlignVCenter, "비어 있는 시간")
        y = self.body.height() - px(24)
        p.fillRect(QRectF(0, y, w, px(24)), self.win.back(t["soft"]))
        p.setFont(font(11))
        p.setPen(QColor(t["on_soft"]))
        if nxt:
            text = f"다음  {hm(nxt['start'])} {self.win.title_of(nxt)}"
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

    def add_sticker(self):
        from PySide6.QtWidgets import QFileDialog
        from .common import IMAGES
        path, _ = QFileDialog.getOpenFileName(self.win, "스티커로 붙일 그림", "", IMAGES)
        if path:
            self.win.stickers.add_file(path)

    def contextMenuEvent(self, e):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("원래 크기로", lambda: self.win.set_mini(False))
        shown = m.addAction("뽀모도로 보이기", lambda: self.win.set_mini_pomo(not self.shows_pomo()))
        shown.setCheckable(True)
        shown.setChecked(self.shows_pomo())
        stick = m.addMenu("스티커")
        s = self.win.stickers
        on = {x["src"] for x in s.items}
        for src in s.history[:12]:
            a = stick.addAction(QIcon(s.thumb(src)), "", lambda src=src: s.toggle(src))
            a.setCheckable(True)
            a.setChecked(src in on)
        if s.history:
            stick.addSeparator()
        stick.addAction("내 그림 붙이기", self.add_sticker)
        lock = stick.addAction("스티커 고정", lambda: s.set_locked(not s.locked))
        lock.setCheckable(True)
        lock.setChecked(s.locked)
        m.addAction("설정", self.win.open_settings)
        if not self.win.desk:
            m.addSeparator()
            m.addAction("내리기", self.win.minimize)
            m.addAction("닫기", self.win.hide)
        m.exec(e.globalPos())
