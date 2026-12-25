"""블록 고치기, 겹칠 때 묻기, 주간 루틴 목록, 작은 루틴 고치기. 모두 브로콜리 창보다 위에 뜬다."""
import datetime as dt

from PySide6.QtCore import QDate, QLocale, QSize, Qt, QTime
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QRadioButton, QSpinBox, QTimeEdit, QVBoxLayout, QWidget)

from .common import hand
from .store import DAY, hm, weekly

WEEK = "월화수목금토일"


def on_top(dialog, parent):
    """다이얼로그는 늘 브로콜리 창(바탕화면에 붙었든 항상 위든)보다 위에 뜬다."""
    dialog.setParent(parent, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint | Qt.WindowTitleHint)
    dialog.setWindowModality(Qt.WindowModal)


def button(text, act, kind=""):
    b = QPushButton(text, objectName=kind)
    b.setAutoDefault(False)
    b.setMinimumHeight(32)
    b.clicked.connect(lambda: act())
    return b


class FiveTime(QTimeEdit):
    """분은 5분씩 움직인다."""

    def stepBy(self, n):
        if self.currentSection() == QTimeEdit.MinuteSection:
            self.setTime(self.time().addSecs(n * 5 * 60))
        else:
            super().stepBy(n)


def time_edit(minute):
    e = FiveTime(QTime(minute // 60 % 24, minute % 60))
    e.setDisplayFormat("HH:mm")
    e.setMinimumHeight(32)
    return e


def minutes(edit, end=False):
    t = edit.time()
    m = t.hour() * 60 + t.minute()
    return 24 * 60 if end and m == 0 else m


def rep_text(rep):
    if not rep:
        return "매일"
    if rep["kind"] == "days":
        return f"{rep.get('n', 1)}일마다"
    days = rep.get("days", [])
    name = "매일" if len(days) == 7 else "평일" if days == [0, 1, 2, 3, 4] else "주말" if days == [5, 6] else "·".join(WEEK[d] for d in days)
    return ("격주 " if rep.get("every", 1) == 2 else "") + name


class BlockEditor(QDialog):
    """블록 하나. 반복을 고르면 주간 루틴, '이날만'이면 그날만 넣는 블록."""

    def __init__(self, win, item=None, day=None, start=540, end=None, title="", cat=None):
        super().__init__()
        on_top(self, win)
        self.win, self.store, self.day = win, win.store, day or dt.date.today()
        self.item = item  # 고칠 때: 루틴이면 블록 원본, 그날만이면 once
        self.result_ = None
        routine = bool(item and item.get("kind") == "block")
        self.setWindowTitle("블록 고치기" if item else "블록 넣기")
        self.setStyleSheet(win.plain_css())
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 16)
        box.setSpacing(10)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.name = QLineEdit(item["title"] if item else title)
        self.name.setPlaceholderText("예: 공부, 세션, 운동")
        grid.addWidget(QLabel("이름"), 0, 0)
        grid.addWidget(self.name, 0, 1)
        self.cat = QComboBox()
        self.cat.addItem("분류 없음", None)
        for c in self.store.cats():
            self.cat.addItem(c["name"], c["id"])
        want = item.get("cat") if item else cat
        self.cat.setCurrentIndex(max(0, self.cat.findData(want)))
        grid.addWidget(QLabel("분류"), 1, 0)
        grid.addWidget(self.cat, 1, 1)
        times = QHBoxLayout()
        s = item["start"] if item else start
        e = item["end"] if item else (end if end is not None else min(24 * 60, start + 60))
        self.start, self.end = time_edit(s), time_edit(e)
        for t in (self.start, self.end):
            t.setCurrentSection(QTimeEdit.MinuteSection)
        times.addWidget(self.start)
        times.addWidget(QLabel("~"))
        times.addWidget(self.end)
        times.addStretch(1)
        grid.addWidget(QLabel("시간"), 2, 0)
        grid.addLayout(times, 2, 1)
        # 날짜: 이날만 블록일 때 다른 날로 옮기거나 미룰 수 있다
        self.date_label = QLabel("날짜")
        self.date = QDateEdit(calendarPopup=True)
        self.date.setLocale(QLocale(QLocale.Korean, QLocale.SouthKorea))
        self.date.setDisplayFormat("yyyy-MM-dd (ddd)")
        self.date.setDate(QDate(self.day.year, self.day.month, self.day.day))
        self.date_row = QWidget()
        drow = QHBoxLayout(self.date_row)
        drow.setContentsMargins(0, 0, 0, 0)
        drow.addWidget(self.date)
        for text, n in (("내일", 1), ("+1주", 7)):
            drow.addWidget(button(text, lambda n=n: self.date.setDate(QDate(self.day.year, self.day.month, self.day.day).addDays(n))))
        drow.addStretch(1)
        grid.addWidget(self.date_label, 3, 0)
        grid.addWidget(self.date_row, 3, 1)
        box.addLayout(grid)

        box.addWidget(QLabel("반복", objectName="head"))
        rep = item.get("rep") if routine else None
        self.kinds = QButtonGroup(self)
        row = QHBoxLayout()
        for n, text in enumerate(("이날만", "요일마다", "격주", "N일마다")):
            r = QRadioButton(text)
            self.kinds.addButton(r, n)
            row.addWidget(r)
        row.addStretch(1)
        box.addLayout(row)
        kind = 0 if not routine else 3 if rep and rep["kind"] == "days" else 2 if rep and rep.get("every", 1) == 2 else 1
        self.kinds.button(kind).setChecked(True)
        self.week = QWidget()
        wrow = QHBoxLayout(self.week)
        wrow.setContentsMargins(0, 0, 0, 0)
        days = rep.get("days", []) if rep and rep["kind"] == "week" else [self.day.weekday()]
        self.checks = []
        for d in range(7):
            c = QCheckBox(WEEK[d], checked=d in days)
            self.checks.append(c)
            wrow.addWidget(c)
        for text, pick in (("평일", [0, 1, 2, 3, 4]), ("매일", list(range(7)))):
            wrow.addWidget(button(text, lambda pick=pick: [c.setChecked(i in pick) for i, c in enumerate(self.checks)]))
        wrow.addStretch(1)
        box.addWidget(self.week)
        self.every = QWidget()
        erow = QHBoxLayout(self.every)
        erow.setContentsMargins(0, 0, 0, 0)
        self.n = QSpinBox(minimum=2, maximum=30, value=rep.get("n", 2) if rep and rep["kind"] == "days" else 2)
        erow.addWidget(self.n)
        erow.addWidget(QLabel("일마다"))
        erow.addStretch(1)
        box.addWidget(self.every)
        self.span = QWidget()
        srow = QHBoxLayout(self.span)
        srow.setContentsMargins(0, 0, 0, 0)
        self.use_from, self.use_to = QCheckBox("시작"), QCheckBox("끝")
        self.date_from, self.date_to = QDateEdit(calendarPopup=True), QDateEdit(calendarPopup=True)
        for check, edit, key in ((self.use_from, self.date_from, "from"), (self.use_to, self.date_to, "to")):
            value = item.get(key) if routine else ""
            check.setChecked(bool(value))
            edit.setDate(QDate.fromString(value, "yyyy-MM-dd") if value else QDate(self.day.year, self.day.month, self.day.day))
            edit.setDisplayFormat("yyyy-MM-dd")
            srow.addWidget(check)
            srow.addWidget(edit)
        srow.addWidget(QLabel("기간 (학기·방학만 할 때)", objectName="sub"))
        srow.addStretch(1)
        box.addWidget(self.span)
        self.push = QWidget()
        row = QHBoxLayout(self.push)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("다른 일정이 끼면"))
        self.overlap = QComboBox()
        for key, text in (("ask", "물어보기"), ("push", "묻지 않고 뒤로 밀기"), ("cover", "묻지 않고 덮어쓰기")):
            self.overlap.addItem(text, key)
        now = (item.get("overlap") or ("push" if item.get("push") else "ask")) if item else "ask"
        self.overlap.setCurrentIndex(max(0, self.overlap.findData(now)))
        row.addWidget(self.overlap, 1)
        box.addWidget(self.push)
        self.kinds.idToggled.connect(lambda *_: self.show_kind())
        self.show_kind()

        if routine and day:  # 루틴의 이날 것만 바꾸는 단추는 따로 한 줄
            row = QHBoxLayout()
            row.addWidget(QLabel("이날만", objectName="sub"))
            row.addWidget(button("빼기", self.skip_day))
            row.addWidget(button("이 시간으로", self.move_day))
            row.addWidget(button("다른 날로 옮기기", self.to_other_day))
            row.addStretch(1)
            box.addSpacing(4)
            box.addLayout(row)
        buttons = QHBoxLayout()
        if item:
            buttons.addWidget(button("지우기", self.delete, "danger"))
        buttons.addStretch(1)
        buttons.addWidget(button("취소", self.reject))
        buttons.addWidget(button("저장", self.save, "main"))
        box.addSpacing(6)
        box.addLayout(buttons)
        self.problem = QLabel("", objectName="sub")
        box.addWidget(self.problem)
        self.setMinimumWidth(560)
        hand(self)
        self.name.setFocus()

    def show_kind(self):
        k = self.kinds.checkedId()
        self.week.setVisible(k in (1, 2))
        self.every.setVisible(k == 3)
        self.span.setVisible(k != 0)
        self.push.setVisible(k != 0)
        self.date_label.setVisible(k == 0)
        self.date_row.setVisible(k == 0)
        self.adjustSize()

    def values(self):
        title = " ".join(self.name.text().split())
        s, e = minutes(self.start), minutes(self.end, True)
        if not title:
            return self.problem.setText("이름을 적어주세요.")
        if e <= s:
            return self.problem.setText("끝나는 시간이 시작보다 늦어야 합니다. (자정을 넘기면 24:00까지)")
        return title, self.cat.currentData(), s, e

    def save(self):
        v = self.values()
        if not v:
            return
        title, cat, s, e = v
        k = self.kinds.checkedId()
        if k == 0:
            when = self.date.date().toPython()
            data = {"date": when.isoformat(), "title": title, "cat": cat, "start": s, "end": e}
            if self.item and self.item.get("from_cal"):  # 캘린더에서 가져온 블록: 분류를 안 고르면 캘린더 색을 그대로
                data["from_cal"] = self.item["from_cal"]
                if cat is None:
                    data["calcat"] = self.item.get("calcat")
            keep = self.item["id"] if self.item and self.item.get("kind") == "once" else None
            if self.item and self.item.get("kind") == "block":
                self.store.change_day(self.day, self.item["id"], "skip")  # 루틴을 이날만으로 바꾸면 이날만 남긴다
            self.result_ = ("once", self.store.put("once", data, keep), s, e, when)
        else:
            if k in (1, 2):
                days = [i for i, c in enumerate(self.checks) if c.isChecked()]
                if not days:
                    return self.problem.setText("요일을 하나 이상 골라주세요.")
                rep = {"kind": "week", "days": days, "every": 2 if k == 2 else 1, "anchor": self.day.isoformat()}
            else:
                rep = {"kind": "days", "n": self.n.value(), "anchor": self.day.isoformat()}
            data = {"title": title, "cat": cat, "start": s, "end": e, "rep": rep, "overlap": self.overlap.currentData(), "push": self.overlap.currentData() == "push",
                    "from": self.date_from.date().toString("yyyy-MM-dd") if self.use_from.isChecked() else "",
                    "to": self.date_to.date().toString("yyyy-MM-dd") if self.use_to.isChecked() else ""}
            keep = self.item["id"] if self.item and self.item.get("kind") == "block" else None
            if self.item and self.item.get("kind") == "once":
                self.store.remove(self.item["id"])
            self.result_ = ("block", self.store.put("block", data, keep), s, e, self.day)
        self.accept()

    def to_other_day(self):
        """루틴의 이날 것을 다른 날로: '이날만'으로 바꾸고 날짜를 내일로 둔다. 저장하면 이날은 빠지고 그날에 들어간다."""
        self.kinds.button(0).setChecked(True)
        self.date.setDate(QDate(self.day.year, self.day.month, self.day.day).addDays(1))
        self.date.setFocus()

    def skip_day(self):
        self.store.change_day(self.day, self.item["id"], "skip")
        self.accept()

    def move_day(self):
        v = self.values()
        if v:
            self.store.change_day(self.day, self.item["id"], "move", v[2], v[3])
            self.accept()

    def delete(self):
        self.store.remove(self.item["id"])
        self.accept()


class AskOverlap(QDialog):
    """새로 넣은 것이 루틴과 겹칠 때 한 번 묻는다. 고른 것은 그날 한 번만 적용된다."""

    def __init__(self, win, names, base="push"):
        super().__init__()
        on_top(self, win)
        self.choice = None
        self.setWindowTitle("겹치는 루틴")
        self.setStyleSheet(win.plain_css())
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 16)
        box.setSpacing(12)
        box.addWidget(QLabel(f"{', '.join(names)}와(과) 겹쳐요. 어떻게 할까요?", objectName="title", wordWrap=True))
        box.addWidget(QLabel("이번 한 번만 바뀌어요. 주간 루틴은 그대로예요.\n덮어쓰기: 겹친 시간만 비우고, 다른 일정은 밀지 않아요.", objectName="sub"))
        row = QHBoxLayout()
        for key, text in (("push", "뒤로 밀기"), ("cover", "덮어쓰기"), ("skip", "오늘은 빼기"), ("keep", "겹쳐 두기")):
            b = button(text, lambda key=key: self.pick(key), "main" if key == base else "")
            row.addWidget(b)
        box.addLayout(row)
        hand(self)

    def pick(self, key):
        self.choice = key
        self.accept()


class RoutineList(QDialog):
    """주간 루틴 전체 목록."""

    def __init__(self, win):
        super().__init__()
        on_top(self, win)
        self.win, self.store = win, win.store
        self.setWindowTitle("주간 루틴")
        self.setStyleSheet(win.plain_css())
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.addWidget(QLabel("주간 루틴", objectName="title"))
        box.addWidget(QLabel("더블클릭하면 고칩니다. 시간표의 빈 곳을 눌러도 넣을 수 있어요.", objectName="sub"))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self.edit)
        box.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(button("새 루틴", self.add))
        row.addStretch(1)
        row.addWidget(button("닫기", self.accept, "main"))
        box.addLayout(row)
        self.resize(520, 480)
        self.fill()
        hand(self)

    def fill(self):
        self.list.clear()
        cats = {c["id"]: c["name"] for c in self.store.cats()}
        blocks = sorted(self.store.all("block").values(), key=lambda b: (min(b.get("rep", {}).get("days", [0]) or [0]), b["start"]))
        for b in blocks:
            text = f"{b['title']}   {hm(b['start'])}~{hm(b['end'])}   {rep_text(b.get('rep'))}"
            extra = [cats.get(b.get("cat"), "")]
            if b.get("from") or b.get("to"):
                extra.append(f"{b.get('from') or '처음'}~{b.get('to') or '계속'}")
            how = b.get("overlap") or ("push" if b.get("push") else "ask")
            if how != "ask":
                extra.append("끼면 밀기" if how == "push" else "끼면 덮어쓰기")
            item = QListWidgetItem(text + "   · " + " · ".join(x for x in extra if x))
            item.setData(Qt.UserRole, b["id"])
            self.list.addItem(item)

    def edit(self, item):
        b = self.store.one(item.data(Qt.UserRole))
        if b:
            BlockEditor(self.win, b).exec()
            self.fill()

    def add(self):
        BlockEditor(self.win, None, dt.date.today()).exec()
        self.fill()


class PeriodRow(QWidget):
    """루틴 주기: 매일(요일 고르기) / 주마다(한 주의 시작 요일, 7일 동안 목표를 채운다)."""

    def __init__(self, habit=None):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.per = QComboBox()
        self.per.addItem("매일", "day")
        self.per.addItem("주마다", "week")
        row.addWidget(self.per)
        self.days = [QCheckBox(WEEK[d], checked=True) for d in range(7)]
        for c in self.days:
            row.addWidget(c)
        self.start_label = QLabel("한 주 시작")
        self.start = QComboBox()
        for d in range(7):
            self.start.addItem(f"{WEEK[d]}요일", d)
        self.span = QLabel(objectName="sub")
        for w in (self.start_label, self.start, self.span):
            row.addWidget(w)
        row.addStretch(1)
        self.per.currentIndexChanged.connect(lambda _: self.show_per())
        self.start.currentIndexChanged.connect(lambda _: self.show_per())
        self.load(habit or {})

    def load(self, h):
        self.per.setCurrentIndex(1 if weekly(h) else 0)
        for d, c in enumerate(self.days):
            c.setChecked(d in h.get("days", list(range(7))))
        self.start.setCurrentIndex(h.get("start", 0))
        self.show_per()

    def show_per(self):
        week = self.per.currentData() == "week"
        for c in self.days:
            c.setVisible(not week)
        for w in (self.start_label, self.start, self.span):
            w.setVisible(week)
        s = self.start.currentData()
        self.span.setText(f"{WEEK[s]}~{WEEK[(s + 6) % 7]}")

    def value(self):
        """habit에 넣을 값."""
        if self.per.currentData() == "week":
            return {"per": "week", "start": self.start.currentData()}
        return {"per": "day", "days": [d for d, c in enumerate(self.days) if c.isChecked()] or list(range(7))}


class HabitEditor(QDialog):
    """작은 루틴 고치기: 목록 + 이번 주 체크 현황."""

    KINDS = (("count", "횟수 (예: 물 8잔)"), ("check", "한 번 체크"), ("number", "숫자 목표 (예: 6000보)"))

    def __init__(self, win):
        super().__init__()
        on_top(self, win)
        self.win, self.store = win, win.store
        self.setWindowTitle("루틴")
        self.setStyleSheet(win.plain_css())
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(10)
        box.addWidget(QLabel("루틴", objectName="title"))
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.load)
        box.addWidget(self.list)
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        self.icon, self.title = QLineEdit(), QLineEdit()
        self.icon.setMaximumWidth(60)
        self.icon.setPlaceholderText("💧")
        self.title.setPlaceholderText("예: 물 마시기")
        self.kind = QComboBox()
        for k, t in self.KINDS:
            self.kind.addItem(t, k)
        self.goal, self.unit = QSpinBox(minimum=1, maximum=100000, value=8), QLineEdit()
        self.unit.setPlaceholderText("잔, 보, 쪽 …")
        self.unit.setMaximumWidth(90)
        form.addWidget(QLabel("이름"), 0, 0)
        row = QHBoxLayout()
        row.addWidget(self.icon)
        row.addWidget(self.title, 1)
        form.addLayout(row, 0, 1)
        form.addWidget(QLabel("방식"), 1, 0)
        row = QHBoxLayout()
        row.addWidget(self.kind, 1)
        row.addWidget(self.goal)
        row.addWidget(self.unit)
        form.addLayout(row, 1, 1)
        form.addWidget(QLabel("주기"), 2, 0)
        self.period = PeriodRow()
        form.addWidget(self.period, 2, 1)
        box.addLayout(form)
        self.kind.currentIndexChanged.connect(lambda _: self.show_kind())
        row = QHBoxLayout()
        row.addWidget(button("새로", self.new))
        row.addWidget(button("지우기", self.delete, "danger"))
        row.addStretch(1)
        row.addWidget(button("저장", self.save))
        row.addWidget(button("닫기", self.accept, "main"))
        box.addLayout(row)
        box.addWidget(QLabel("이번 주", objectName="head"))
        self.table = QLabel()
        self.table.setTextFormat(Qt.RichText)
        box.addWidget(self.table)
        self.resize(560, 560)
        self.current = None
        self.fill()
        hand(self)

    def show_kind(self):
        k = self.kind.currentData()
        self.goal.setVisible(k != "check")
        self.unit.setVisible(k != "check")

    def fill(self, select=None):
        self.list.blockSignals(True)
        self.list.clear()
        self.items = self.store.habits()
        for h in self.items:
            self.list.addItem(f"{h.get('icon', '')} {h['title']}".strip())
        self.list.blockSignals(False)
        if self.items:
            i = next((n for n, h in enumerate(self.items) if h["id"] == select), 0)
            self.list.setCurrentRow(i)
            self.load(i)
        else:
            self.new()
        self.draw_table()

    def load(self, row):
        if not 0 <= row < len(self.items):
            return
        h = self.current = self.items[row]
        self.icon.setText(h.get("icon", ""))
        self.title.setText(h["title"])
        self.kind.setCurrentIndex(max(0, self.kind.findData(h.get("how", "count"))))
        self.goal.setValue(h.get("goal", 1))
        self.unit.setText(h.get("unit", ""))
        self.period.load(h)
        self.show_kind()

    def new(self):
        self.current = None
        self.list.clearSelection()
        self.icon.clear()
        self.title.clear()
        self.kind.setCurrentIndex(0)
        self.goal.setValue(8)
        self.unit.clear()
        self.period.load({})
        self.title.setFocus()

    def save(self):
        title = " ".join(self.title.text().split())
        if not title:
            return self.title.setFocus()
        k = self.kind.currentData()
        data = dict({k2: v for k2, v in (self.current or {}).items() if k2 not in ("id", "kind")},
                    title=title, icon=self.icon.text().strip(), how=k, goal=1 if k == "check" else self.goal.value(),
                    unit=self.unit.text().strip(), order=self.current.get("order", len(self.items)) if self.current else len(self.items),
                    **self.period.value())
        new = self.store.put("habit", data, self.current["id"] if self.current else None)
        self.fill(new)
        self.win.reload()

    def delete(self):
        if self.current:
            self.store.remove(self.current["id"])
            self.fill()
            self.win.reload()

    def draw_table(self):
        t, today = self.win.t, dt.date.today()
        monday = today - dt.timedelta(today.weekday())
        head = "".join(f"<td align=center style='color:{t['sub']};padding:2px 8px'>{WEEK[d]}</td>" for d in range(7))
        rows = ""
        for h in self.store.habits():
            cells = ""
            for d in range(7):
                day = monday + dt.timedelta(d)
                if day > today or (not weekly(h) and d not in h.get("days", list(range(7)))):
                    mark, color = "·", t["faint"]
                elif weekly(h):  # 주마다 루틴: 한 날은 ●
                    v = self.store.tick(h, day)
                    mark, color = ("●", t["icon"]) if v else ("○", t["sub"])
                else:
                    v = self.store.tick(h, day)
                    mark, color = ("●", t["icon"]) if self.store.done(h, v) else (("◐", t["icon"]) if v else ("○", t["sub"]))
                cells += f"<td align=center style='color:{color};padding:2px 8px'>{mark}</td>"
            note = ""
            if weekly(h):
                v, goal = self.store.total(h, today), max(1, h.get("goal", 1))
                note = f"<td style='color:{t['sub']};padding:2px 0 2px 10px'>{'완료' if v >= goal else f'{v:,}/{goal:,}'} · {WEEK[h.get('start', 0)]}부터</td>"
            rows += f"<tr><td style='padding:2px 10px 2px 0'>{h.get('icon', '')} {h['title']}</td>{cells}{note}</tr>"
        self.table.setText(f"<table><tr><td></td>{head}</tr>{rows}</table>" if rows else "아직 루틴이 없어요.")


class QuickHabit(QDialog):
    """루틴 바로 넣기·고치기. 이름 적고 엔터면 끝."""
    BASE = {"count": (8, "잔"), "check": (1, ""), "number": (1000, "보")}

    def __init__(self, win, habit=None):
        super().__init__(win)
        on_top(self, win)
        self.win, self.store, self.habit = win, win.store, habit
        if habit and "id" not in habit:  # 새 루틴인데 기본값만 받은 경우 (예: 주마다)
            self.preset, habit = habit, None
        else:
            self.preset = habit or {}
        self.habit = habit
        self.setWindowTitle("루틴 고치기" if habit else "루틴 추가")
        self.setStyleSheet(win.plain_css() + f"QPushButton#kind:checked {{ background: {win.t['soft']}; border: 2px solid {win.t['strong']}; }}")
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(10)
        self.title = QLineEdit(habit["title"] if habit else "")
        self.title.setPlaceholderText("예: 물 마시기, 영양제, 걷기")
        self.title.returnPressed.connect(self.save)
        box.addWidget(self.title)
        row = QHBoxLayout()
        self.kinds = QButtonGroup(self)
        now = habit.get("how", "count") if habit else "count"
        for k, text in (("count", "횟수 (몇 번)"), ("check", "한 번 체크"), ("number", "숫자 목표")):
            b = QPushButton(text, objectName="kind", checkable=True, checked=k == now)
            b.setAutoDefault(False)
            b.setProperty("how", k)
            self.kinds.addButton(b)
            row.addWidget(b)
        self.kinds.buttonClicked.connect(lambda b: self.show_kind(b.property("how"), True))
        box.addLayout(row)
        row = QHBoxLayout()
        self.goal_label = QLabel("목표")
        self.goal = QSpinBox(minimum=1, maximum=1_000_000, value=habit.get("goal", 8) if habit else 8)
        self.unit = QLineEdit(habit.get("unit", "") if habit else "잔")
        self.unit.setPlaceholderText("잔, 보, 쪽 …")
        self.unit.setMaximumWidth(90)
        for w in (self.goal_label, self.goal, self.unit):
            row.addWidget(w)
        row.addStretch(1)
        box.addLayout(row)
        self.period = PeriodRow(self.preset)
        box.addWidget(self.period)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button("취소", self.reject))
        ok = button("저장" if habit else "추가", self.save, "main")
        ok.setDefault(True)
        row.addWidget(ok)
        box.addLayout(row)
        self.show_kind(now, False)
        self.setMinimumWidth(380)
        hand(self)

    def show_kind(self, how, reset):
        self.how = how
        for w in (self.goal_label, self.goal, self.unit):
            w.setVisible(how != "check")
        if reset:
            goal, unit = self.BASE[how]
            self.goal.setValue(goal)
            self.unit.setText(unit)

    def save(self):
        title = " ".join(self.title.text().split())
        if not title:
            return self.title.setFocus()
        h = self.habit or {}
        data = dict(h, title=title, how=self.how, goal=1 if self.how == "check" else self.goal.value(),
                    unit="" if self.how == "check" else self.unit.text().strip(),
                    order=h.get("order", len(self.store.habits())), **self.period.value())
        data.pop("id", None)
        data.pop("kind", None)
        self.store.put("habit", data, h.get("id"))
        self.accept()


class TimePick(QComboBox):
    """시각 고르기: 아직 안 골랐으면 목록을 아침 9시 근처부터 보여 준다."""

    def showPopup(self):
        super().showPopup()
        if self.currentIndex() == 0:
            self.view().scrollTo(self.model().index(19, 0), QAbstractItemView.PositionAtTop)


class CalImport(QDialog):
    """토마토 캘린더에서 일정을 골라서 가져온다. 시간이 없는 일정은 여기서 시작 시각을 정한다.
    가져온 것은 그날 블록이 되고 다시 가져오지 않는다."""

    def __init__(self, win):
        super().__init__()
        on_top(self, win)
        self.win, self.store = win, win.store
        self.setWindowTitle("캘린더에서 가져오기")
        self.setStyleSheet(win.plain_css())
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 16)
        box.setSpacing(10)
        box.addWidget(QLabel("캘린더에서 가져오기", objectName="title"))
        self.note = QLabel("", objectName="sub", wordWrap=True)
        box.addWidget(self.note)
        row = QHBoxLayout()
        self.ranges = QButtonGroup(self)
        for i, text in enumerate(("이번 주", "다음 주", "앞으로 4주")):
            b = QPushButton(text, objectName="kind", checkable=True, checked=i == 0)
            b.setAutoDefault(False)
            self.ranges.addButton(b, i)
            row.addWidget(b)
        self.ranges.idClicked.connect(lambda _: self.fill())
        row.addStretch(1)
        box.addLayout(row)
        self.list = QListWidget()
        self.list.setMinimumHeight(260)
        box.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel("가져온 일정은 브로콜리 블록이 돼요. 여기서 고치거나 지워도 다시 가져오지 않아요.", objectName="sub", wordWrap=True), 1)
        row.addWidget(button("취소", self.reject))
        self.go = button("가져오기", self.take, "main")
        row.addWidget(self.go)
        box.addLayout(row)
        self.setMinimumWidth(520)
        self.setStyleSheet(self.styleSheet() + f"QPushButton#kind:checked {{ background: {win.t['soft']}; border: 2px solid {win.t['strong']}; }}")
        self.fill()
        hand(self)

    def span(self):
        today = dt.date.today()
        monday = today - dt.timedelta(today.weekday())
        return [(today, monday + dt.timedelta(6)), (monday + dt.timedelta(7), monday + dt.timedelta(13)),
                (today, today + dt.timedelta(27))][self.ranges.checkedId()]

    def fill(self, status=""):
        first, last = self.span()
        self.events = self.store.calendar_events(first, last)
        names = list(self.store.get("cal_names", ["마감", "일정", "약속", "취미", "기념일", "기타"]))
        self.list.clear()
        self.times = {}
        for i, e in enumerate(self.events):
            d = dt.date.fromisoformat(e["date"])
            cat = names[e["calcat"]] if 0 <= e["calcat"] < len(names) else "미분류"
            when = hm(e["start"]) if e["start"] is not None else "시간 없음"
            item = QListWidgetItem(f"{d.month}/{d.day}({WEEK[d.weekday()]})  {when}  {e['title']}   · {cat}" +
                                   ("   (가져옴)" if e["seen"] else ""))
            if e["seen"]:
                item.setFlags(Qt.NoItemFlags)
            else:
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if e["start"] is not None else Qt.Unchecked)
            self.list.addItem(item)
            if e["start"] is None and not e["seen"]:
                self.time_box(i, item)
        new = sum(1 for e in self.events if not e["seen"])
        loose = sum(1 for e in self.events if not e["seen"] and e["start"] is None)
        self.note.setText(status or ((f"새로 가져올 수 있는 일정 {new}개. 빼고 싶은 건 체크를 끄세요."
                                      + (f" 시간이 없는 일정 {loose}개는 오른쪽에서 시작 시각을 고르면 같이 가져와요." if loose else ""))
                                     if self.events else "이 기간에는 가져올 일정이 없어요."))
        self.go.setEnabled(new > 0)

    def time_box(self, i, item):
        """시간 없는 일정 줄 오른쪽에 시작 시각 고르기. 고르면 체크가 켜진다."""
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 6, 0)
        row.addStretch(1)
        pick = TimePick()
        pick.addItem("시작 시각", None)
        for m in range(0, DAY, 30):
            pick.addItem(hm(m), m)
        pick.setMaxVisibleItems(12)
        pick.setFixedWidth(110)
        pick.setCursor(Qt.PointingHandCursor)

        def chosen(_):
            m = pick.currentData()
            self.times[i] = m
            item.setCheckState(Qt.Checked if m is not None else Qt.Unchecked)
        pick.currentIndexChanged.connect(chosen)
        row.addWidget(pick)
        self.list.setItemWidget(item, holder)
        item.setSizeHint(QSize(0, max(item.sizeHint().height(), pick.sizeHint().height() + 6)))

    def take(self):
        picked, missing = [], 0
        for i, e in enumerate(self.events):
            if e["seen"] or self.list.item(i).checkState() != Qt.Checked:
                continue
            if e["start"] is None:
                start = self.times.get(i)
                if start is None:
                    missing += 1
                    continue
                e = dict(e, start=start, end=min(DAY, start + e["length"]))
            picked.append(e)
        if missing:
            self.note.setText(f"시간 없는 일정 {missing}개에 시작 시각을 골라 주세요. 빼려면 체크를 끄세요.")
            return
        self.store.import_calendar(picked)
        self.accept()
