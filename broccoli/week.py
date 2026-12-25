"""이번 주(또는 오늘) 시간표. 직접 그린다. 겹치는 블록은 칸을 나눠 나란히 놓는다."""
import datetime as dt

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QMenu, QToolTip, QWidget

from . import theme
from .common import font, px
from .store import hm

WEEK = "월화수목금토일"
PRESET_MIME = "application/x-broccoli-preset"


def columns(blocks):
    """겹치는 블록끼리 묶어 각자 몇 번째 칸, 모두 몇 칸인지 정한다."""
    out, group, ends, group_end = [], [], [], -1
    for b in sorted(blocks, key=lambda b: (b["start"], -b["end"])):
        if b["start"] >= group_end and group:
            n = max(c for _, c in group) + 1
            out += [(x, c, n) for x, c in group]
            group, ends = [], []
        col = next((i for i, e in enumerate(ends) if e <= b["start"]), len(ends))
        if col == len(ends):
            ends.append(b["end"])
        else:
            ends[col] = b["end"]
        group.append((b, col))
        group_end = max(group_end, b["end"])
    if group:
        n = max(c for _, c in group) + 1
        out += [(x, c, n) for x, c in group]
    return out


class WeekView(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win, self.store = win, win.store
        self.hits, self.over = [], None
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setAttribute(Qt.WA_Hover)
        self.clock = QTimer(self, interval=30000, timeout=self.update)
        self.clock.start()

    # ── 보이는 범위 ──
    def days(self):
        w = self.win
        return [w.week_start + dt.timedelta(i) for i in range(7)] if w.view == "week" else [w.focus_day]

    def hours(self):
        a, b = self.store.get("hours", [7, 24])
        return max(0, min(a, 23)), max(a + 1, min(b, 24))

    def frame(self):
        """시간 칸 왼쪽 끝, 날짜 줄 아래, 한 칸 폭, 1분 높이."""
        left, top = px(40), px(28)
        days = self.days()
        a, b = self.hours()
        col = (self.width() - left - px(2)) / len(days)
        per = (self.height() - top - px(4)) / ((b - a) * 60)
        return left, top, col, per, a * 60

    def colors(self):
        dark = self.win.t["dark"]
        out = {}
        for n, c in enumerate(self.store.cats()):
            out[c["id"]] = c.get("color") or theme.cat_color(n, dark)
        return out

    # ── 그리기 ──
    def paintEvent(self, _):
        p, t = QPainter(self), self.win.t
        p.setRenderHint(QPainter.Antialiasing)
        left, top, col, per, first = self.frame()
        a, b = self.hours()
        days, today = self.days(), dt.date.today()
        p.setFont(font(10))
        for h in range(a, b + 1):
            y = top + (h * 60 - first) * per
            p.setPen(QPen(QColor(t["grid"]), 1))
            p.drawLine(QPointF(left, y), QPointF(self.width() - px(2), y))
            if h < b:
                p.setPen(QColor(t["sub"]))
                p.drawText(QRectF(0, y - px(7), left - px(6), px(14)), Qt.AlignRight | Qt.AlignVCenter, f"{h}:00")
        cat_colors, self.hits = self.colors(), []
        for i, day in enumerate(days):
            x = left + i * col
            p.setPen(QPen(QColor(t["grid"]), 1))
            p.drawLine(QPointF(x, top), QPointF(x, self.height() - px(4)))
            shown, dropped = self.store.day(day)
            is_today = day == today
            label = f"{WEEK[day.weekday()]} {day.day}"
            r = QRectF(x, 0, col, top - px(4))
            if is_today:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t["accent"]))
                p.drawRoundedRect(QRectF(r.center().x() - px(24), px(3), px(48), top - px(9)), px(4), px(4))
            p.setFont(font(11, 700))
            p.setPen(QColor(t["on_accent"] if is_today else (t["red"] if day.weekday() == 6 else t["blue"] if day.weekday() == 5 else t["ink"])))
            p.drawText(r, Qt.AlignCenter, label)
            if dropped:
                p.setFont(font(9, 700))
                p.setPen(QColor(t["red"]))
                p.drawText(r.adjusted(0, 0, -px(4), 0), Qt.AlignRight | Qt.AlignVCenter, f"-{len(dropped)}")
                self.hits.append((QRectF(r.right() - px(22), 0, px(22), top), {"dropped": dropped}, day))
            visible = [s for s in shown if s["end"] > first and s["start"] < b * 60]
            for blk in shown:  # 밀리기 전 자리는 흐리게
                if blk.get("was") is not None:
                    y0 = top + (blk["was"] - first) * per
                    y1 = y0 + (blk["end"] - blk["start"]) * per
                    p.setPen(QPen(QColor(t["faint"]), 1, Qt.DashLine))
                    p.setBrush(Qt.NoBrush)
                    p.drawRect(QRectF(x + px(2), y0 + 1, col - px(4), y1 - y0 - 2))
            for blk, c, n in columns(visible):
                w = (col - px(3)) / n
                y0 = top + (max(blk["start"], first) - first) * per
                y1 = top + (min(blk["end"], b * 60) - first) * per
                rect = QRectF(x + px(2) + c * w, y0 + 1, w - px(1), max(px(4), y1 - y0 - 2))
                self.paint_block(p, rect, blk, cat_colors, t)
                self.hits.append((rect, blk, day))
            if is_today and len(days) >= 1:
                now = dt.datetime.now()
                m = now.hour * 60 + now.minute
                if first <= m <= b * 60:
                    y = top + (m - first) * per
                    p.setPen(QPen(QColor(t["red"]), px(2)))
                    p.drawLine(QPointF(x, y), QPointF(x + col, y))
                    p.setBrush(QColor(t["red"]))
                    p.drawEllipse(QPointF(x + px(2), y), px(3), px(3))

    def paint_block(self, p, r, blk, colors, t):
        cal = blk.get("calcat") is not None  # 캘린더에서 가져온 블록
        if cal:  # 캘린더 일정: 캘린더와 같은 분류 색의 점선 칸
            line = theme.cal_color(blk.get("calcat", -1), t["dark"])
            fill = QColor(theme.mix(line, t["body"], .62 if t["dark"] else .8))
        else:
            fill = QColor(colors.get(blk.get("cat"), t["soft"]))
        p.setBrush(fill)
        p.setPen(QPen(QColor(line), px(1.5), Qt.DashLine) if cal else Qt.NoPen)
        p.drawRoundedRect(r, px(3), px(3))
        if blk is self.over or (self.over and self.over.get("id") == blk.get("id")):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t["ink"]), px(1.5)))
            p.drawRoundedRect(r, px(3), px(3))
        ink = theme.ink_on(fill.name())
        p.setPen(QColor(ink))
        inner = r.adjusted(px(5), px(3), -px(4), -px(2))
        p.setFont(font(11, 700))
        fm = p.fontMetrics()
        title = blk["title"] + ("  · 캘린더" if cal and r.width() > px(120) else "")
        hovered = blk is self.over or (self.over and self.over.get("id") == blk.get("id"))
        if self.win.hide_titles and not hovered:  # 일코 모드 "블록 제목 가리기": 마우스를 올린 블록만 보인다
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.mix(ink, fill.name(), .7)))
            wide = min(inner.width(), px(30) + len(blk["title"]) * px(6))
            p.drawRoundedRect(QRectF(inner.x(), inner.y() + (fm.height() - px(7)) / 2, wide, px(7)), px(3.5), px(3.5))
            p.setPen(QColor(ink))
        else:
            p.drawText(inner, Qt.AlignLeft | Qt.AlignTop, fm.elidedText(title, Qt.ElideRight, int(inner.width())))
        if inner.height() > fm.height() + px(10):
            p.setFont(font(9))
            p.setPen(QColor(theme.mix(ink, fill.name(), .3)))
            when = f"{hm(blk['start'])}~{hm(blk['end'])}" + (" · 밀림" if blk.get("was") is not None else " · 잘림" if blk.get("cut") else "")
            p.drawText(inner.adjusted(0, fm.height(), 0, 0), Qt.AlignLeft | Qt.AlignTop,
                       p.fontMetrics().elidedText(when, Qt.ElideRight, int(inner.width())))

    # ── 마우스 ──
    def hit(self, pos):
        for r, blk, day in reversed(self.hits):
            if r.contains(pos):
                return blk, day
        return None, None

    def spot(self, pos, step=30):
        """누른 자리의 날짜와 시각(분, step 단위로 맞춤)."""
        left, top, col, per, first = self.frame()
        if pos.x() < left or pos.y() < top:
            return None, None
        days = self.days()
        i = min(len(days) - 1, int((pos.x() - left) // col))
        m = first + (pos.y() - top) / per
        return days[i], max(0, min(24 * 60 - step, int(m // step) * step))

    def mouseMoveEvent(self, e):
        blk, _ = self.hit(e.position())
        if blk is not self.over:
            self.over = blk if blk and "dropped" not in blk else None
            self.setCursor(Qt.PointingHandCursor if blk else Qt.ArrowCursor)
            self.update()
        if blk and "dropped" in blk:
            QToolTip.showText(e.globalPosition().toPoint(), "오늘 못 들어간 블록: " + ", ".join(d["title"] for d in blk["dropped"]), self)

    def leaveEvent(self, _):
        self.over = None
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        blk, day = self.hit(e.position())
        if blk and "dropped" not in blk:
            self.win.edit_block(blk, day)
        elif not blk:
            day, m = self.spot(e.position())
            if day:
                self.win.new_block(day, m)

    def contextMenuEvent(self, e):
        blk, day = self.hit(QPointF(e.pos()))
        m, w = QMenu(self), self.win
        if blk and "dropped" not in blk:
            if blk["source"] == "routine":
                m.addAction("고치기", lambda: w.edit_block(blk, day))
                m.addAction("이날만 빼기", lambda: self.store.change_day(day, blk["block"], "skip"))
                m.addAction("내일로 미루기", lambda: w.postpone(blk, day))
                if blk.get("was") is not None:
                    m.addAction("이날은 밀지 않기 (겹쳐 두기)", lambda: self.store.change_day(day, blk["block"], "keep"))
                m.addSeparator()
                m.addAction("루틴 지우기 (모든 날)", lambda: w.delete_routine(blk))
            elif blk["source"] == "once":
                m.addAction("고치기", lambda: w.edit_block(blk, day))
                m.addAction("내일로 미루기", lambda: w.postpone(blk, day))
                m.addAction("지우기", lambda: self.store.remove(blk["id"]))

        else:
            day, minute = self.spot(QPointF(e.pos()))
            if not day:
                return
            m.addAction(f"{hm(minute)}에 블록 넣기", lambda: w.new_block(day, minute))
            m.addAction("캘린더에서 가져오기", w.import_calendar)
            presets = self.store.presets()
            if presets:
                sub = m.addMenu("자주 쓰는 블록 넣기")
                for pr in presets:
                    sub.addAction(f"{pr['title']} ({pr['minutes'] // 60}시간 {pr['minutes'] % 60}분)".replace(" 0분", "").replace("0시간 ", ""),
                                  lambda pr=pr: w.place_preset(pr, day, minute))
        m.exec(e.globalPos())

    # ── 자주 쓰는 블록 끌어다 놓기 ──
    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(PRESET_MIME):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasFormat(PRESET_MIME):
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not e.mimeData().hasFormat(PRESET_MIME):
            return
        day, minute = self.spot(e.position(), 15)
        preset = self.store.one(bytes(e.mimeData().data(PRESET_MIME)).decode())
        if day and preset:
            e.acceptProposedAction()
            self.win.place_preset(preset, day, minute)
