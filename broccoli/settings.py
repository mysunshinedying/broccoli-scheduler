"""설정 창: 왼쪽에 탭, 오른쪽은 한 줄씩. 늘 브로콜리 창보다 위에 뜬다."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (QColorDialog, QComboBox, QKeySequenceEdit, QCompleter, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import about, fontlist, ownicon, theme, win as winapi
from .common import SUIT, Switch, hand, plain, style

TABS = ["꾸미기", "뽀모도로", "블록", "알림", "창", "연동", "백업·정보"]
CAL_CATS = ["마감", "일정", "약속", "취미", "기념일", "기타"]


class FontBox(QComboBox):
    """글꼴 고르기. 이름 일부를 적으면 그 글자가 들어간 글꼴만 추려진다."""

    def __init__(self, now, chosen):
        super().__init__()
        self.chosen = chosen
        self.setMaxVisibleItems(14)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.lineEdit().setPlaceholderText("글꼴 이름으로 찾기")
        korean, rest = fontlist.get()
        names = ["SUIT (기본)"] + [n for n in list(korean) + list(rest) if n not in SUIT.values()]
        seen = set()
        names = [n for n in names if not (n in seen or seen.add(n))]
        self.addItems(names)
        self.setCurrentText(now or "SUIT (기본)")
        finder = QCompleter(names, self)
        finder.setCaseSensitivity(Qt.CaseInsensitive)
        finder.setFilterMode(Qt.MatchContains)
        finder.setMaxVisibleItems(14)
        self.setCompleter(finder)
        finder.activated.connect(self.pick)
        self.activated.connect(lambda i: self.pick(self.itemText(i)))
        self.lineEdit().editingFinished.connect(lambda: self.pick(self.currentText()))
        self.names, self.last = set(names), now or "SUIT (기본)"

    def pick(self, name):
        if name in self.names and name != self.last:
            self.last = name
            self.chosen("" if name == "SUIT (기본)" else name)

    def wheelEvent(self, e):
        e.ignore()


def push(text, act, kind=""):
    b = QPushButton(text, objectName=kind)
    b.setAutoDefault(False)
    b.clicked.connect(lambda: act())
    return b


class Settings(QDialog):
    def __init__(self, win):
        super().__init__(win, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint | Qt.WindowTitleHint)
        self.win, self.store = win, win.store
        self.setWindowTitle("브로콜리 스케줄러 설정")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.tabs = QWidget(objectName="tabs")
        self.tabs.setFixedWidth(130)
        side = QVBoxLayout(self.tabs)
        side.setContentsMargins(0, 10, 0, 10)
        side.setSpacing(0)
        self.tab_buttons = []
        for i, name in enumerate(TABS):
            b = QPushButton(name, objectName="tab", checkable=True, autoExclusive=True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self.stack.setCurrentIndex(i))
            side.addWidget(b)
            self.tab_buttons.append(b)
        side.addStretch(1)
        self.stack = QStackedWidget()
        self.stack.currentChanged.connect(lambda i: 0 <= i < len(TABS) and self.tab_buttons[i].setChecked(True))
        row.addWidget(self.tabs)
        row.addWidget(self.stack, 1)
        self.resize(720, 520)

    # ── 열기 ──
    def open_at(self, tab=0):
        self.build()
        self.stack.setCurrentIndex(tab)
        self.tab_buttons[tab].setChecked(True)
        if not self.isVisible():
            g, screen = self.win.body(), self.win.screen().availableGeometry()
            self.move(max(screen.left(), min(g.center().x() - self.width() // 2, screen.right() - self.width())),
                      max(screen.top() + 30, min(g.top() + 60, screen.bottom() - self.height())))
        self.show()
        self.raise_()
        self.activateWindow()

    def later(self):
        at = self.stack.currentIndex()
        QTimer.singleShot(0, lambda: (self.build(), self.stack.setCurrentIndex(at)))

    def build(self):
        t = self.win.t
        self.c = c = dict(plain(t["dark"]), main=t["strong"], on_main=t["on_strong"])
        self.setStyleSheet(style(c) + f"QWidget#tabs {{ background: {theme.mix(c['paper'], t['accent'], .12)}; border-right: 1px solid {c['line']}; }}"
                           f"QPushButton#tab {{ background: transparent; border: 0; border-left: 3px solid transparent; text-align: left; "
                           f"padding: 10px 16px; min-height: 18px; }} QPushButton#tab:hover {{ background: {c['paper']}; }}"
                           f"QPushButton#tab:checked {{ background: {c['paper']}; font-weight: 700; border-left: 3px solid {c['ink']}; }}")
        self.tabs.setAttribute(Qt.WA_StyledBackground, True)
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        for maker in (self.page_look, self.page_pomo, self.page_blocks, self.page_notes, self.page_window, self.page_link, self.page_backup):
            page, box = self.page()
            maker(box)
            box.addStretch(1)
            hand(page)
            self.stack.addWidget(self.scroll(page))

    def page(self):
        page = QWidget(objectName="page")
        box = QVBoxLayout(page)
        box.setContentsMargins(26, 18, 26, 18)
        box.setSpacing(8)
        return page, box

    @staticmethod
    def scroll(page):
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setFrameShape(QFrame.NoFrame)
        s.setWidget(page)
        return s

    def head(self, box, text, first=False):
        if not first:
            box.addSpacing(8)
        box.addWidget(QLabel(text, objectName="head"))

    def line(self, box, text, *widgets, sub=""):
        row = QHBoxLayout()
        label = QLabel(text)
        row.addWidget(label)
        if sub:
            row.addWidget(QLabel(sub, objectName="sub"))
        row.addStretch(1)
        for w in widgets:
            row.addWidget(w)
        box.addLayout(row)
        return row

    def switch(self, box, key, text, base, after=None, sub=""):
        def act(on):
            self.store.set(key, on)
            if after:
                after(on)
        box.addWidget(Switch(self.c, text, self.store.get(key, base), act, sub))

    def slider(self, text, value, low, high, changed):
        """캘린더와 같은 끌어서 바꾸는 막대. 손을 멈추면 적용한다."""
        row = QHBoxLayout()
        row.addWidget(QLabel(text))
        bar = QSlider(Qt.Horizontal, minimum=low, maximum=high, singleStep=5, pageStep=10, value=value)
        bar.wheelEvent = lambda e: e.ignore()
        shown = QLabel(f"{value}%", alignment=Qt.AlignRight | Qt.AlignVCenter)
        shown.setFixedWidth(44)
        later = QTimer(self, singleShot=True, interval=300, timeout=lambda: changed(bar.value()))
        bar.valueChanged.connect(lambda v: (shown.setText(f"{v}%"), later.start()))
        row.addWidget(bar, 1)
        row.addWidget(shown)
        return row

    @staticmethod
    def full_height(listing):
        """목록 안에서 따로 스크롤되지 않게 내용 높이만큼 키운다 (바깥 쪽만 스크롤)."""
        listing.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        listing.wheelEvent = lambda e: e.ignore()
        for i in range(listing.count()):
            listing.item(i).setSizeHint(QSize(0, 30))
        listing.setFixedHeight(max(1, listing.count()) * 30 + 2 * listing.frameWidth() + 6)

    def stepper(self, value, low, high, step, changed, unit=""):
        """− 값 + 칸."""
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        label = QLabel(f"{value}{unit}", alignment=Qt.AlignCenter)
        label.setMinimumWidth(56)
        now = [value]

        def go(d):
            now[0] = max(low, min(high, now[0] + d))
            label.setText(f"{now[0]}{unit}")
            changed(now[0])
        minus = push(f"−{step}" if step > 1 else "−", lambda: go(-step))
        plus = push(f"+{step}" if step > 1 else "+", lambda: go(step))
        for b in (minus, plus):
            b.setFixedWidth(52)
        row.addWidget(minus)
        row.addWidget(label)
        row.addWidget(plus)
        return w

    # ── 꾸미기 ──
    def page_look(self, box):
        s, w = self.store, self.win
        self.head(box, "테마", True)
        from .menu import Swatch
        row = QHBoxLayout()
        row.setSpacing(10)
        now = s.get("theme", "broccoli")
        for key in theme.KEYS:
            name, accent, soft = theme.PRESETS[key][:3]
            cell = QVBoxLayout()
            cell.setSpacing(2)
            cell.addWidget(Swatch([accent, soft], key == now and not s.get("own"), lambda _=False, k=key: self.pick_theme(k)), 0, Qt.AlignCenter)
            cell.addWidget(QLabel(name, alignment=Qt.AlignCenter, objectName="sub"))
            row.addLayout(cell)
        row.addStretch(1)
        box.addLayout(row)
        self.switch(box, "dark", "어둡게", False, lambda on: (w.apply_look(), self.later()))
        box.addLayout(self.slider("진하기", s.get("alpha", 100), 0, 100, w.set_alpha))
        box.addWidget(QLabel("바탕만 비치고 글씨·블록·그림은 그대로예요.", objectName="sub"))
        self.head(box, "색 직접 고르기")
        box.addWidget(QLabel("고른 테마에서 바탕·글자 같은 색을 하나씩 바꿀 수 있어요.", objectName="sub"))
        own = dict(s.get("own") or {})
        for key, name in theme.CUSTOM:
            now = own.get(key) or w.t[key]
            b = QPushButton()
            b.setFixedSize(56, 26)
            b.setStyleSheet(f"background: {now}; border: 1px solid {self.c['edge']};")
            b.clicked.connect(lambda _=False, k=key, n=now, name=name: self.pick_color(k, n, name))
            self.line(box, name, b)
        if own:
            self.line(box, "직접 고른 색", push("테마 색으로 되돌리기", lambda: (s.set("own", None), w.apply_look(), self.later())))
        self.head(box, "글자")
        self.line(box, "글꼴", FontBox(s.get("font", ""), lambda name: (s.set("font", name), w.apply_look())))
        box.addLayout(self.slider("글자 크기", s.get("text", 100), 80, 150, lambda v: (s.set("text", v), w.apply_look())))
        box.addLayout(self.slider("화면 크기", s.get("scale", 100), 70, 150, w.set_scale))
        self.head(box, "그림")
        box.addWidget(Switch(self.c, "왼쪽 그림 자동 넘기기", w.side.picture.slides.auto, w.side.picture.slides.set_auto))
        box.addWidget(Switch(self.c, "뽀모도로 그림 자동 넘기기", w.side.pomo.slides.auto,
                             lambda on: (w.side.pomo.slides.set_auto(on), w.mini_view.band.slides.set_auto(on))))
        self.head(box, "일코 모드")
        box.addWidget(QLabel("그림·스티커를 숨기고 업무용으로 바꿔요. 색은 그대로예요. 트레이 이름은 “업무 일정”이 돼요.", objectName="sub", wordWrap=True))
        self.switch(box, "office", "일코 모드 켜기", False, lambda on: w.apply_look())
        self.switch(box, "office_icon", "아이콘도 업무용으로", True, lambda on: w.apply_look())
        self.switch(box, "office_titles", "블록 제목 가리기", False, lambda on: w.apply_look(), "마우스를 올린 블록만 보여요")
        self.keys = QKeySequenceEdit(QKeySequence(s.get("hotkey", "")))
        self.keys.setMaximumSequenceLength(1)
        self.keys.setClearButtonEnabled(True)
        self.keys.setFixedWidth(170)
        self.keys.editingFinished.connect(self.set_hotkey)
        self.line(box, "단축키", self.keys)
        self.key_note = QLabel("칸을 누르고 쓸 키를 누르세요. 다른 프로그램을 쓰는 중에도 먹혀요. 에그투두와는 다른 키로 정해 주세요.", objectName="sub", wordWrap=True)
        box.addWidget(self.key_note)
        self.head(box, "앱 아이콘")
        row = [push("내 그림으로", self.pick_icon)]
        if ownicon.path(s.folder).exists():
            row.append(push("기본", lambda: self.change_icon(None)))
        self.line(box, "작업 표시줄·바로가기 아이콘", *row)

    def set_hotkey(self):
        seq = self.keys.keySequence().toString(QKeySequence.PortableText)
        parts = seq.split("+")
        if seq and not (len(parts) > 1 and {"Ctrl", "Alt", "Meta"} & set(parts[:-1])):
            self.key_note.setText("Ctrl이나 Alt를 함께 눌러 주세요.")
            return
        if winapi.set_hotkey(self.win, seq):
            self.store.set("hotkey", seq)
            self.key_note.setText("단축키를 바꿨어요." if seq else "단축키를 쓰지 않아요.")
        else:
            winapi.set_hotkey(self.win, self.store.get("hotkey", ""))
            self.key_note.setText("다른 프로그램(에그투두 포함)이 이미 쓰는 키예요. 다른 걸 골라 주세요.")

    def pick_theme(self, key):
        self.store.set("theme", key)
        self.store.set("own", None)
        self.win.apply_look()
        self.later()

    def pick_color(self, key, now, name):
        color = QColorDialog.getColor(QColor(now), self, name)
        if color.isValid():
            own = dict(self.store.get("own") or {})
            own[key] = color.name()
            self.store.set("own", own)
            self.win.apply_look()
            self.later()

    def pick_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, "앱 아이콘으로 쓸 그림", "", ownicon.FILES)
        if path:
            self.change_icon(path)

    def change_icon(self, source):
        folder = self.store.folder
        if source is None:
            ownicon.reset(folder)
        elif not ownicon.choose(folder, source):
            return QMessageBox.information(self, "아이콘", "읽을 수 없는 그림입니다.")
        self.win.setWindowIcon(self.win.icon())
        if "icon" in self.win.actions_:
            self.win.actions_["icon"]()
        ownicon.dress_shortcuts(folder, "브로콜리 스케줄러")
        self.later()

    # ── 뽀모도로 ──
    def page_pomo(self, box):
        s, w = self.store, self.win
        self.head(box, "뽀모도로", True)
        self.switch(box, "pomo_on", "왼쪽 판에 보이기", True, lambda on: w.side.fit())
        p = w.pomo
        for phase, name in (("focus", "집중"), ("short", "휴식"), ("long", "긴 휴식")):
            self.line(box, name, self.stepper(p.minutes(phase), 5, 120, 5, lambda v, ph=phase: s.set(f"pomo_{ph}", v), "분"))
        self.line(box, "긴 휴식까지", self.stepper(p.every, 2, 8, 1, lambda v: s.set("pomo_every", v), "번"))
        self.switch(box, "pomo_sound", "끝나면 소리", True)
        self.switch(box, "pomo_note", "끝나면 알림 띄우기", True)
        box.addWidget(QLabel("배경 그림은 뽀모도로 칸에서 우클릭해서 넣습니다.", objectName="sub", wordWrap=True))
        self.head(box, "뽀모도로 글씨")
        ink = s.get("pomo_ink") or "#FFFFFF"
        color = QPushButton()
        color.setFixedSize(56, 26)
        color.setStyleSheet(f"background: {ink}; border: 1px solid {self.c['edge']};")
        color.clicked.connect(self.pick_pomo_ink)
        row = [color]
        if s.get("pomo_ink"):
            row.append(push("흰색으로", lambda: (s.set("pomo_ink", None), self.pomo_changed())))
        self.line(box, "글씨 색", *row)
        self.line(box, "글꼴", FontBox(s.get("pomo_font", ""), lambda name: (s.set("pomo_font", name), self.pomo_changed())))

    def pick_pomo_ink(self):
        color = QColorDialog.getColor(QColor(self.store.get("pomo_ink") or "#FFFFFF"), self, "뽀모도로 글씨 색")
        if color.isValid():
            self.store.set("pomo_ink", color.name())
            self.pomo_changed()

    def pomo_changed(self):
        self.win.side.pomo.update()
        self.win.mini_view.band.update()
        self.later()

    # ── 블록 ──
    def page_blocks(self, box):
        s, w = self.store, self.win
        self.head(box, "분류", True)
        box.addWidget(QLabel("블록 색은 분류를 따라갑니다. 처음엔 비어 있어요. 더블클릭하면 이름을 바꿉니다.", objectName="sub"))
        self.cats = QListWidget()
        self.cats.itemDoubleClicked.connect(lambda i: self.rename_cat(i.data(Qt.UserRole)))
        self.fill_cats()
        box.addWidget(self.cats)
        row = QHBoxLayout()
        row.addWidget(push("새 분류", self.add_cat))
        row.addWidget(push("색 바꾸기", self.color_cat))
        row.addWidget(push("지우기", self.delete_cat))
        row.addStretch(1)
        box.addLayout(row)

        self.head(box, "자주 쓰는 블록")
        box.addWidget(QLabel("시간표 아래 칩으로 나옵니다. 누르면 다음 빈 시간에, 끌면 원하는 시간에 들어가요.", objectName="sub", wordWrap=True))
        self.presets = QListWidget()
        self.presets.itemDoubleClicked.connect(lambda i: self.edit_preset(s.one(i.data(Qt.UserRole))))
        self.fill_presets()
        box.addWidget(self.presets)
        row = QHBoxLayout()
        row.addWidget(push("새로", lambda: self.edit_preset(None)))
        row.addWidget(push("고치기", lambda: self.presets.currentItem() and self.edit_preset(s.one(self.presets.currentItem().data(Qt.UserRole)))))
        row.addWidget(push("지우기", lambda: self.presets.currentItem() and (s.remove(self.presets.currentItem().data(Qt.UserRole)), self.fill_presets())))
        row.addStretch(1)
        box.addLayout(row)

        self.head(box, "겹칠 때")
        pick = QComboBox()
        for key, text in (("push", "뒤로 밀기"), ("cover", "덮어쓰기"), ("skip", "그날은 빼기"), ("keep", "겹쳐 두기")):
            pick.addItem(text, key)
        pick.setCurrentIndex(max(0, pick.findData(s.get("overlap", "push"))))
        pick.activated.connect(lambda i: (s.set("overlap", pick.itemData(i)), w.reload()))
        self.line(box, "루틴과 겹치면 기본으로", pick, sub="새로 넣을 때는 한 번 물어봐요")
        self.head(box, "시간표")
        a, b = s.get("hours", [7, 24])
        first, last = QSpinBox(minimum=0, maximum=22, value=a, suffix="시"), QSpinBox(minimum=2, maximum=24, value=b, suffix="시")
        for spin in (first, last):
            spin.valueChanged.connect(lambda _: (s.set("hours", [first.value(), max(first.value() + 1, last.value())]), w.reload()))
        self.line(box, "보이는 시간", first, QLabel("~"), last)

    def fill_cats(self):
        self.cats.clear()
        dark = self.win.t["dark"]
        for n, c in enumerate(self.store.cats()):
            item = QListWidgetItem(c["name"])
            item.setData(Qt.UserRole, c["id"])
            item.setBackground(QColor(c.get("color") or theme.cat_color(n, dark)))
            item.setForeground(QColor(theme.ink_on(c.get("color") or theme.cat_color(n, dark))))
            self.cats.addItem(item)
        self.full_height(self.cats)

    def add_cat(self):
        name, ok = QInputDialog.getText(self, "새 분류", "이름")
        if ok and name.strip():
            self.store.put("cat", {"name": name.strip(), "order": len(self.store.cats())})
            self.fill_cats()

    def rename_cat(self, cid):
        c = self.store.one(cid)
        name, ok = QInputDialog.getText(self, "분류 이름", "이름", text=c["name"])
        if ok and name.strip():
            self.store.put("cat", dict(c, name=name.strip()), cid)
            self.fill_cats()

    def color_cat(self):
        item = self.cats.currentItem()
        if not item:
            return
        c = self.store.one(item.data(Qt.UserRole))
        color = QColorDialog.getColor(item.background().color(), self, c["name"])
        if color.isValid():
            self.store.put("cat", dict(c, color=color.name()), c["id"])
            self.fill_cats()

    def delete_cat(self):
        item = self.cats.currentItem()
        if item:
            self.store.remove(item.data(Qt.UserRole))
            self.fill_cats()

    def fill_presets(self):
        self.presets.clear()
        cats = {c["id"]: c["name"] for c in self.store.cats()}
        for p in self.store.presets():
            m = p["minutes"]
            item = QListWidgetItem(f"{p['title']}   {m // 60}시간 {m % 60}분".replace(" 0분", "").replace("0시간 ", "") +
                                   (f"   · {cats[p['cat']]}" if p.get("cat") in cats else ""))
            item.setData(Qt.UserRole, p["id"])
            self.presets.addItem(item)
        self.full_height(self.presets)

    def edit_preset(self, p):
        d = QDialog(self, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint)
        d.setWindowTitle("자주 쓰는 블록")
        d.setStyleSheet(self.styleSheet())
        box = QVBoxLayout(d)
        box.setContentsMargins(20, 16, 20, 16)
        from PySide6.QtWidgets import QLineEdit
        name = QLineEdit(p["title"] if p else "")
        name.setPlaceholderText("예: 세션")
        cat = QComboBox()
        cat.addItem("분류 없음", None)
        for c in self.store.cats():
            cat.addItem(c["name"], c["id"])
        cat.setCurrentIndex(max(0, cat.findData(p.get("cat") if p else None)))
        length = QSpinBox(minimum=5, maximum=600, singleStep=5, value=p["minutes"] if p else 60, suffix="분")
        for label, w in (("이름", name), ("분류", cat), ("길이", length)):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addWidget(w, 1)
            box.addLayout(row)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(push("취소", d.reject))
        row.addWidget(push("저장", d.accept, "main"))
        box.addLayout(row)
        d.setMinimumWidth(340)
        if d.exec() and name.text().strip():
            self.store.put("preset", {"title": name.text().strip(), "cat": cat.currentData(), "minutes": length.value(),
                                      "order": p.get("order", 0) if p else len(self.store.presets())}, p["id"] if p else None)
            self.fill_presets()

    # ── 알림 ──
    def page_notes(self, box):
        s, w = self.store, self.win
        self.head(box, "알림", True)
        box.addWidget(QLabel("화면 오른쪽 아래에 브로콜리 카드로 떠요. 윈도우 방해 금지와 상관없이 보여요.", objectName="sub", wordWrap=True))
        self.switch(box, "note_on", "알림 켜기", True, lambda on: self.later())
        if not s.get("note_on", True):
            return
        self.switch(box, "note_start", "블록 시작 알림", True)
        pick = QComboBox()
        for m, text in ((0, "시작할 때"), (5, "5분 전"), (10, "10분 전"), (15, "15분 전")):
            pick.addItem(text, m)
        pick.setCurrentIndex(max(0, pick.findData(s.get("note_before", 5))))
        pick.activated.connect(lambda i: s.set("note_before", pick.itemData(i)))
        self.line(box, "언제", pick)
        self.switch(box, "note_next", "다음 블록 미리 알림", True, sub="지금 블록이 끝나기 5분 전에")
        self.switch(box, "note_habit", "루틴 알림", True, sub="정한 시각까지 못 채운 루틴만")
        clock = QComboBox()
        for hh in range(6, 24):
            clock.addItem(f"{hh:02d}:00", f"{hh:02d}:00")
        clock.setCurrentIndex(max(0, clock.findData(s.get("note_habit_time", "21:00"))))
        clock.activated.connect(lambda i: s.set("note_habit_time", clock.itemData(i)))
        self.line(box, "루틴 알림 시각", clock)
        self.head(box, "카드")
        self.switch(box, "note_sound", "알림 소리", True)
        stay = QComboBox()
        for sec, text in ((10, "10초 뒤 사라짐"), (30, "30초 뒤 사라짐"), (0, "누를 때까지 그대로")):
            stay.addItem(text, sec)
        stay.setCurrentIndex(max(0, stay.findData(s.get("note_stay", 30))))
        stay.activated.connect(lambda i: s.set("note_stay", stay.itemData(i)))
        self.line(box, "카드", stay)
        off = s.get("note_off", [])
        if off or s.get("note_mute") == __import__("datetime").date.today().isoformat():
            names = {b["id"]: b["title"] for b in s.all("block").values()} | {h["id"]: h["title"] for h in s.habits()}
            if off:
                self.line(box, "알림 끈 것: " + ", ".join(names.get(k, "지운 것") for k in off),
                          push("다시 켜기", lambda: (s.set("note_off", []), self.later())))
            if s.get("note_mute"):
                self.line(box, "오늘은 알림 그만", push("다시 켜기", lambda: (s.set("note_mute", None), self.later())))
        if "notes" in w.actions_:
            self.line(box, "어떻게 뜨는지", push("시험 알림", lambda: w.actions_["notes"].test()))

    # ── 창 ──
    def page_window(self, box):
        s, w = self.store, self.win
        self.head(box, "창", True)
        row = QHBoxLayout()
        for mode, text in (("desk", "바탕화면에 붙이기"), ("float", "띄워 두기")):
            b = QPushButton(text, objectName="main" if s.get("mode", "desk") == mode else "")
            b.clicked.connect(lambda _=False, m=mode: (w.set_mode(m), self.later()))
            row.addWidget(b)
        box.addLayout(row)
        box.addWidget(QLabel("붙이면 다른 창 아래, 바탕화면 바로 위에 있어요. 트레이 아이콘을 누르면 잠깐 앞으로 꺼냅니다.", objectName="sub", wordWrap=True))
        if s.get("mode", "desk") == "float":
            self.switch(box, "on_top", "항상 위에", False, lambda on: w.set_top(on))
        if "autostart" in w.actions_:
            box.addWidget(Switch(self.c, "켤 때 같이 시작", s.get("autostart", False), w.actions_["autostart"]))
        self.switch(box, "hide_taskbar", "작업 표시줄에 안 보이기", False, lambda on: w.update_taskbar(), "트레이 아이콘으로 엽니다")
        self.head(box, "미니모드")
        box.addWidget(QLabel("위쪽 제목(이번 주)이나 날짜를 더블클릭하면 미니모드, 미니모드에서 더블클릭하면 원래 크기예요.", objectName="sub", wordWrap=True))
        box.addWidget(Switch(self.c, "미니모드에 뽀모도로 보이기", s.get("mini_pomo", True), w.set_mini_pomo))
        self.switch(box, "mini_top", "미니모드일 때 항상 위에", False, lambda on: w.place_mode(), "바탕화면에 붙여 둬도 미니모드는 다른 창 위에 떠요")

    # ── 연동 ──
    def page_link(self, box):
        s, w = self.store, self.win
        self.head(box, "연동", True)
        link = w.actions_.get("link")
        self.link_text = QLabel(link().status() if link else "", wordWrap=True)
        box.addWidget(self.link_text)
        if "open_link" in w.actions_:
            self.line(box, "Firebase 키", push("연동 설정", lambda: w.actions_["open_link"](self)),
                      sub="캘린더와 같은 키를 쓰면 돼요")
        self.head(box, "캘린더에서 가져오기")
        box.addWidget(QLabel("자동으로 섞지 않고, 누를 때만 시간이 있는 일정을 골라서 가져와요. 가져온 일정은 브로콜리 블록이 되고, "
                             "여기서 고치거나 지워도 다시 가져오지 않아요. 캘린더 쪽은 바뀌지 않아요.", objectName="sub", wordWrap=True))
        self.line(box, "토마토 캘린더 일정", push("지금 가져오기", lambda: w.import_calendar()))
        box.addWidget(QLabel("가져올 분류", objectName="sub"))
        if s.get("cal_cursor") is None:
            box.addWidget(QLabel("한 번 가져오면 캘린더에서 쓰는 분류가 여기 나와요. 그 전엔 전부 보여요.", objectName="sub", wordWrap=True))
        else:
            names = list(s.get("cal_names", CAL_CATS)) + ["미분류"]
            chosen = s.get("cal_cats")
            chosen = set(range(-1, len(names) - 1)) if chosen is None else set(chosen)
            row = QHBoxLayout()
            for i, name in zip(list(range(len(names) - 1)) + [-1], names):
                on = i in chosen
                b = QPushButton(("✓ " if on else "") + name, objectName="main" if on else "")
                b.clicked.connect(lambda _=False, i=i: self.toggle_cal(i))
                row.addWidget(b)
            row.addStretch(1)
            box.addLayout(row)
        pick = QComboBox()
        for m in (30, 60, 90, 120, 180):
            pick.addItem(f"{m // 60}시간 {m % 60}분".replace(" 0분", "").replace("0시간 ", ""), m)
        pick.setCurrentIndex(max(0, pick.findData(s.get("cal_minutes", 60))))
        pick.activated.connect(lambda i: (s.set("cal_minutes", pick.itemData(i)), w.reload()))
        self.line(box, "길이를 모를 때", pick, sub="같은 이름의 자주 쓰는 블록이 있으면 그 길이")

    def toggle_cal(self, i):
        chosen = self.store.get("cal_cats")
        names = self.store.get("cal_names", CAL_CATS)
        chosen = set(range(-1, len(names))) if chosen is None else set(chosen)
        chosen ^= {i}
        self.store.set("cal_cats", sorted(chosen))
        self.win.reload()
        self.later()

    # ── 백업·정보 ──
    def page_backup(self, box):
        s, w = self.store, self.win
        self.head(box, "백업", True)
        self.backup_button = push("되살리기", self.pick_backup)
        self.line(box, "하루 한 번 백업 (14일치)", self.backup_button)
        self.head(box, "설정 옮기기")
        self.line(box, "테마·글꼴·그림·스티커·아이콘", push("내보내기", self.export_settings), push("불러오기", self.import_settings))
        box.addWidget(QLabel("루틴과 일정, 연동 키는 넣지 않습니다. 루틴은 연동으로 옮겨져요.", objectName="sub", wordWrap=True))
        update = w.actions_.get("update")
        if update:
            self.head(box, "프로그램 정보")
            about.fill(box, update.name, update, lambda text: QLabel(text, objectName="sub", wordWrap=True))

    def pick_backup(self):
        backups = self.store.backups()
        if not backups:
            return QMessageBox.information(self, "백업", "아직 백업이 없습니다. 하루에 한 번, 켤 때 만들어집니다.")
        m = QMenu(self)
        for day, f in backups:
            m.addAction(f"{day.month}월 {day.day}일 ({'월화수목금토일'[day.weekday()]}) 상태로", lambda d=day, f=f: self.restore_backup(d, f))
        m.exec(self.backup_button.mapToGlobal(self.backup_button.rect().bottomLeft()))

    def restore_backup(self, day, f):
        ask = QMessageBox(QMessageBox.Question, "백업에서 되살리기",
                          f"루틴과 일정을 {day.month}월 {day.day}일 상태로 되돌릴까요?\n\n바로 Ctrl+Z를 누르면 원래대로 돌아옵니다. 연동 중이면 다른 기기에도 반영됩니다.",
                          parent=self)
        go = ask.addButton("되돌리기", QMessageBox.AcceptRole)
        ask.addButton("취소", QMessageBox.RejectRole)
        ask.exec()
        if ask.clickedButton() is go:
            self.store.backup()
            self.store.restore_backup(f)

    def export_settings(self):
        from . import transfer
        path, _ = QFileDialog.getSaveFileName(self, "설정 내보내기", "브로콜리 설정.broccoli", "브로콜리 설정 (*.broccoli)")
        if path:
            try:
                transfer.export(self.store, path)
            except OSError:
                return QMessageBox.warning(self, "설정 옮기기", "파일을 저장하지 못했습니다.")
            QMessageBox.information(self, "설정 옮기기", "저장했습니다. 다른 PC의 브로콜리 스케줄러 설정에서 '불러오기'로 여세요.")

    def import_settings(self):
        from . import transfer
        path, _ = QFileDialog.getOpenFileName(self, "설정 불러오기", "", "브로콜리 설정 (*.broccoli)")
        if not path:
            return
        try:
            transfer.load(self.store, path)
        except Exception:
            return QMessageBox.warning(self, "설정 옮기기", "브로콜리 설정 파일이 아니거나 읽을 수 없습니다.")
        QMessageBox.information(self, "설정 옮기기", "불러왔습니다. 브로콜리 스케줄러를 다시 켭니다.")
        self.win.actions_["restart"]()
