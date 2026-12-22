"""V 메뉴: 자주 쓰는 것만. 나머지는 '설정…' 창에서."""
from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QVBoxLayout,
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
        for text, act in (("주간 루틴 고치기  ›", win.edit_routines), ("작은 루틴 고치기  ›", win.edit_habits)):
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

        box.addSpacing(4)
        box.addWidget(QLabel("스티커  (그림 파일을 창에 끌어다 놓아도 돼요)", objectName="sub"))
        self.stickers = QGridLayout()
        self.stickers.setSpacing(4)
        box.addLayout(self.stickers)
        self.fill_stickers()
        box.addWidget(Switch(c, "스티커 고정", win.stickers.locked, lambda on: win.stickers.set_locked(on)))
        row = QHBoxLayout()
        row.addWidget(QLabel("그림 넘기는 간격"))
        self.seconds = QSlider(Qt.Horizontal, minimum=1, maximum=24, value=max(1, self.store.get("slide_seconds", 30) // 5))
        self.gap = QLabel(f"{self.seconds.value() * 5}초")
        self.gap.setMinimumWidth(40)
        self.seconds.valueChanged.connect(self.set_seconds)
        row.addWidget(self.seconds, 1)
        row.addWidget(self.gap)
        box.addLayout(row)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {c['line']};")
        box.addWidget(line)
        more = QPushButton("설정…", objectName="row")
        more.clicked.connect(lambda: (self.close(), win.open_settings()))
        box.addWidget(more)
        self.setFixedWidth(330)
        hand(self)

    def show_below(self, button):
        self.adjustSize()
        spot = button.mapToGlobal(QPoint(button.width() - self.width(), button.height() + 4))
        self.move(spot)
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
        self.gap.setText(f"{v * 5}초")
        for pic in (self.win.side.picture, self.win.side.pomo.picture):
            pic.slides.set_seconds(v * 5)

    def fill_stickers(self):
        while self.stickers.count():
            w = self.stickers.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        s = self.win.stickers
        on = {x["src"] for x in s.items}
        cells = list(s.history[:15]) + [None]
        for i, src in enumerate(cells):
            b = QPushButton(objectName="sticker", checkable=src is not None)
            b.setFixedSize(QSize(40, 40))
            if src is None:
                b.setText("+")
                b.setToolTip("그림 파일에서 스티커 붙이기")
                b.clicked.connect(self.add_sticker)
            else:
                b.setIcon(QIcon(s.thumb(src)))
                b.setIconSize(QSize(32, 32))
                b.setChecked(src in on)
                b.setToolTip("누르면 붙이기 / 떼기 · 우클릭하면 목록에서 지우기")
                b.clicked.connect(lambda _=False, src=src: (s.toggle(src), self.fill_stickers()))
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda pos, b=b, src=src: self.sticker_menu(b, pos, src))
            self.stickers.addWidget(b, i // 7, i % 7)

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
