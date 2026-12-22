"""V 메뉴: 자주 쓰는 것만. 나머지는 '설정…' 창에서."""
from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QVBoxLayout,
                               QWidget)

from . import theme
from .common import IMAGES, Switch, hand, plain, style


class Swatch(QPushButton):
    """테마 견본: 버튼 색 | 연한 색."""

    def __init__(self, colors, on, act):
        super().__init__()
        self.colors, self.on = colors, on
        self.setFixedSize(46, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(act)

    def paintEvent(self, _):
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        w = r.width() / len(self.colors)
        for i, c in enumerate(self.colors):
            p.fillRect(QRectF(r.x() + i * w, r.y(), w + 1, r.height()), QColor(c))
        p.setPen(QPen(QColor("#2F3A2A" if self.on else "#DDDDDD"), 2 if self.on else 1))
        p.drawRect(r)


class VMenu(QFrame):
    def __init__(self, win):
        super().__init__(win, Qt.Popup | Qt.FramelessWindowHint)
        self.win, self.store = win, win.store
        c = dict(plain(win.t["dark"]), main=win.t["strong"], on_main=win.t["on_strong"])
        self.setStyleSheet(style(c) + f"VMenu {{ background: {c['paper']}; border: 1px solid {c['edge']}; }}"
                           f"QPushButton#row {{ border: 0; text-align: left; padding: 0 2px; }}"
                           f"QPushButton#sticker {{ background: {win.t['soft']}; border: 2px solid transparent; padding: 0; }}"
                           f"QPushButton#sticker:checked {{ border: 2px solid {win.t['strong']}; }}"
                           f"QPushButton#plus {{ background: transparent; border: 2px dashed {win.t['strong']}; font-size: 18px; padding: 0; color: {c['ink']}; }}"
                           f"QPushButton#seg {{ min-height: 28px; }} QPushButton#seg:checked {{ background: {win.t['soft']}; border: 2px solid {c['ink']}; }}")
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 10, 16, 12)
        box.setSpacing(6)

        box.addWidget(QLabel("보기", objectName="sub"))
        row = QHBoxLayout()
        for view, text in (("day", "오늘"), ("week", "이번 주")):
            b = QPushButton(text, objectName="seg", checkable=True, checked=win.view == view)
            b.clicked.connect(lambda _=False, v=view: (win.set_view(v), self.close()))
            row.addWidget(b)
        box.addLayout(row)
        for text, act in (("주간 루틴 고치기  ›", win.edit_routines), ("루틴 고치기  ›", win.edit_habits),
                          ("캘린더에서 가져오기  ›", win.import_calendar)):
            b = QPushButton(text, objectName="row")
            b.clicked.connect(lambda _=False, act=act: (self.close(), act()))
            box.addWidget(b)

        box.addSpacing(4)
        box.addWidget(QLabel("테마", objectName="sub"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(2)
        now = self.store.get("theme", "broccoli")
        for i, key in enumerate(theme.KEYS):
            name, accent, soft = theme.PRESETS[key][:3]
            sw = Swatch([accent, soft], key == now and not self.store.get("own"), lambda _=False, k=key: self.pick_theme(k))
            grid.addWidget(sw, i // 4 * 2, i % 4, Qt.AlignCenter)
            grid.addWidget(QLabel(name, alignment=Qt.AlignCenter, objectName="sub"), i // 4 * 2 + 1, i % 4)
        box.addLayout(grid)
        box.addWidget(Switch(c, "어둡게", self.store.get("dark", False), self.set_dark))
        row = QHBoxLayout()
        row.addWidget(QLabel("진하기"))
        thick = QSlider(Qt.Horizontal, minimum=0, maximum=100, singleStep=5, pageStep=10, value=self.store.get("alpha", 100))
        thick.setToolTip("바탕만 비치게 (글씨·블록·그림은 그대로)")
        thick.valueChanged.connect(win.set_alpha)
        row.addWidget(thick, 1)
        box.addLayout(row)

        box.addSpacing(4)
        head = QHBoxLayout()
        head.addWidget(QLabel("스티커", objectName="sub"), 1)
        lock = Switch(c, "스티커 고정", win.stickers.locked, lambda on: win.stickers.set_locked(on))
        lock.setToolTip("실수로 끌리지 않고, 클릭이 아래로 통과합니다")
        head.addWidget(lock)
        box.addLayout(head)
        self.stickers = QGridLayout()
        self.stickers.setSpacing(5)
        box.addLayout(self.stickers)
        self.fill_stickers()
        pics = (win.side.picture, win.side.pomo)
        box.addWidget(Switch(c, "그림 자동 넘기기", win.side.picture.slides.auto,
                             lambda on: [pic.slides.set_auto(on) for pic in pics + (win.mini_view.band,)]))
        row = QHBoxLayout()
        row.addWidget(QLabel("그림 넘기는 간격"))
        self.choices = [(5, "5초"), (10, "10초"), (30, "30초"), (60, "1분"), (300, "5분"), (600, "10분"), (3600, "1시간")]
        every = QComboBox()
        every.addItems([name for _, name in self.choices])
        seconds = [n for n, _ in self.choices]
        now = win.side.picture.slides.seconds
        every.setCurrentIndex(seconds.index(now) if now in seconds else 2)
        every.activated.connect(lambda i: self.set_seconds(seconds[i]))
        row.addWidget(every, 1)
        box.addLayout(row)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {c['line']};")
        box.addWidget(line)
        more = QPushButton("설정", objectName="row")
        more.clicked.connect(lambda: (self.close(), win.open_settings()))
        box.addWidget(more)
        self.setFixedWidth(330)
        hand(self)

    def show_below(self, button):
        """버튼 아래에 연다. 화면 아래에 자리가 모자라면 버튼 위로, 그래도 모자라면 화면 안으로 밀어 넣는다."""
        self.adjustSize()
        area = (button.screen() or self.screen()).availableGeometry()
        below = button.mapToGlobal(QPoint(button.width() - self.width(), button.height() + 4))
        above = button.mapToGlobal(QPoint(button.width() - self.width(), -self.height() - 4))
        spot = below if below.y() + self.height() <= area.bottom() or above.y() < area.top() else above
        x = max(area.left(), min(spot.x(), area.right() - self.width()))
        y = max(area.top(), min(spot.y(), area.bottom() - self.height()))
        self.move(x, y)
        self.show()

    def closeEvent(self, e):
        self.win.menu_closed()
        super().closeEvent(e)

    def pick_theme(self, key):
        self.store.set("theme", key)
        self.store.set("own", None)
        self.win.apply_look()
        self.close()

    def set_dark(self, on):
        self.store.set("dark", on)
        self.win.apply_look()

    def set_seconds(self, v):
        for pic in (self.win.side.picture, self.win.side.pomo):
            pic.slides.set_seconds(v)

    def fill_stickers(self):
        while self.stickers.count():
            w = self.stickers.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        s = self.win.stickers
        on = {x["src"] for x in s.items}
        cells = list(s.history[:17]) + [None]
        for i, src in enumerate(cells):
            b = QPushButton(objectName="sticker" if src else "plus", checkable=src is not None)
            b.setFixedSize(QSize(43, 43))
            if src is None:
                b.setText("+")
                b.setToolTip("내 그림을 스티커로 붙이기 (그림 파일을 창에 끌어다 놓아도 돼요)")
                b.clicked.connect(self.add_sticker)
            else:
                b.setIcon(QIcon(s.thumb(src)))
                b.setIconSize(QSize(35, 35))
                b.setChecked(src in on)
                b.setToolTip("누르면 붙이기 / 떼기 · 우클릭하면 목록에서 지우기")
                b.clicked.connect(lambda _=False, src=src: (s.toggle(src), self.fill_stickers()))
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda pos, b=b, src=src: self.sticker_menu(b, pos, src))
            self.stickers.addWidget(b, i // 6, i % 6)
        self.stickers.setColumnStretch(6, 1)

    def sticker_menu(self, b, pos, src):
        m = QMenu(self)
        m.addAction("목록에서 지우기", lambda: (self.win.stickers.forget(src), self.fill_stickers()))
        m.exec(b.mapToGlobal(pos))

    def add_sticker(self):
        win = self.win
        self.close()
        path, _ = QFileDialog.getOpenFileName(win, "스티커로 붙일 그림", "", IMAGES)
        if path:
            win.stickers.add_file(path)
