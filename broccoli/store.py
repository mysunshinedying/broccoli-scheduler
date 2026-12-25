"""저장소(SQLite). 모든 것을 같은 모양의 줄(종류 + JSON 내용)로 저장해서 그대로 동기화한다.

종류
- cat     분류       {name, color(없으면 기본색), order}
- block   주간 루틴   {title, cat, start, end(분), rep, from, to, push}
          rep = {"kind": "week", "days": [0~6, 월=0], "every": 1|2, "anchor": 날짜}  또는 {"kind": "days", "n": N, "anchor": 날짜}
- once    그날만 넣은 블록 {date, title, cat, start, end}
- change  루틴을 그날만 바꾼 것 (id = 루틴id@날짜) {block, date, action: skip|move|push|keep, start, end}
- preset  자주 쓰는 블록 {title, cat, minutes}
- habit   작은 루틴   {title, icon, kind: count|check|number, goal, unit, days, order,
                       per: day|week, start: 한 주의 시작 요일(0=월), hide: 숨긴 주의 첫날}
                       per=week: 목표는 start 요일부터 7일 동안의 합. 기록(tick)은 그대로 날마다.
- calseen 캘린더에서 이미 가져온 일정 (id = calseen@캘린더id) {cal}. 가져온 일정은 once 블록이 된다 (from_cal, calcat)
- tick    작은 루틴 체크 (id = 작은루틴id@날짜) {habit, date, value}
"""
import datetime as dt
import json
import sqlite3
import time
import uuid
from pathlib import Path

FIELDS = ("id", "kind", "data", "created", "updated", "deleted")
DAY = 24 * 60


def hm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_hm(text):
    h, m = text.split(":")
    return int(h) * 60 + int(m)



def weekly(habit):
    """주마다 채우는 루틴인지 (예: 운동 주 3번)."""
    return habit.get("per") == "week"

class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "broccoli.db")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL,
                created REAL NOT NULL, updated REAL NOT NULL, deleted INTEGER NOT NULL DEFAULT 0, dirty INTEGER NOT NULL DEFAULT 1);
            CREATE INDEX IF NOT EXISTS items_kind ON items(kind, deleted);
            CREATE TABLE IF NOT EXISTS cal(id TEXT PRIMARY KEY, date TEXT, name TEXT, time TEXT, cat INTEGER,
                updated REAL, deleted INTEGER);
            CREATE INDEX IF NOT EXISTS cal_date ON cal(date);
        """)
        self.on_change = None
        self.undo_stack = []
        self._cache = {}

    # ── 설정 ──
    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, json.dumps(value, ensure_ascii=False)))

    # ── 줄 읽기·쓰기 ──
    def all(self, kind):
        if kind not in self._cache:
            rows = self.db.execute("SELECT id, data FROM items WHERE kind=? AND deleted=0", (kind,))
            self._cache[kind] = {i: dict(json.loads(d), id=i) for i, d in rows}
        return self._cache[kind]

    def one(self, item_id):
        r = self.db.execute("SELECT kind, data, deleted FROM items WHERE id=?", (item_id,)).fetchone()
        return dict(json.loads(r[1]), id=item_id, kind=r[0]) if r and not r[2] else None

    def _raw(self, item_id):
        r = self.db.execute(f"SELECT {','.join(FIELDS)} FROM items WHERE id=?", (item_id,)).fetchone()
        return dict(zip(FIELDS, r)) if r else None

    def _write(self, rows):
        with self.db:
            for r in rows:
                self.db.execute(f"INSERT OR REPLACE INTO items({','.join(FIELDS)},dirty) VALUES(?,?,?,?,?,?,1)",
                                [r[f] for f in FIELDS])
        self._cache.clear()
        if self.on_change:
            self.on_change()

    def put(self, kind, data, item_id=None, remember=True):
        """새로 넣거나(item_id 없음) 고친다. 고유번호를 돌려준다."""
        now, item_id = time.time(), item_id or uuid.uuid4().hex
        old = self._raw(item_id)
        body = {k: v for k, v in data.items() if k not in ("id", "kind")}
        if remember:
            self.undo_stack.append([old or {"id": item_id, "missing": True}])
            del self.undo_stack[:-100]
        self._write([dict(id=item_id, kind=kind, data=json.dumps(body, ensure_ascii=False),
                          created=old["created"] if old else now, updated=now, deleted=0)])
        return item_id

    def remove(self, *ids):
        rows, undo = [], []
        for i in ids:
            old = self._raw(i)
            if old and not old["deleted"]:
                undo.append(dict(old))
                rows.append(dict(old, deleted=1, updated=time.time()))
        if rows:
            self.undo_stack.append(undo)
            self._write(rows)

    def undo(self):
        if not self.undo_stack:
            return False
        rows = []
        for old in self.undo_stack.pop():
            now = self._raw(old["id"])
            if old.get("missing"):
                if now:
                    rows.append(dict(now, deleted=1, updated=time.time()))
            else:
                rows.append(dict(old, updated=time.time()))
        self._write(rows)
        return True

    # ── 분류·자주 쓰는 블록 ──
    def cats(self):
        return sorted(self.all("cat").values(), key=lambda c: (c.get("order", 0), c["name"]))

    def presets(self):
        return sorted(self.all("preset").values(), key=lambda p: (p.get("order", 0), p["title"]))

    def preset_minutes(self, title):
        for p in self.all("preset").values():
            if p["title"].strip() == title.strip():
                return p["minutes"]
        return None

    # ── 하루 ──
    @staticmethod
    def active(block, day):
        """주간 루틴 블록이 이 날에 있는지."""
        iso = day.isoformat()
        if block.get("from") and iso < block["from"] or block.get("to") and iso > block["to"]:
            return False
        rep = block.get("rep") or {"kind": "week", "days": list(range(7)), "every": 1}
        anchor = dt.date.fromisoformat(rep.get("anchor") or block.get("from") or "2026-01-05")
        if rep["kind"] == "days":
            gap = (day - anchor).days
            return gap >= 0 and gap % max(1, rep.get("n", 1)) == 0
        if day.weekday() not in rep.get("days", []):
            return False
        if rep.get("every", 1) == 2:
            weeks = ((day - dt.timedelta(day.weekday())) - (anchor - dt.timedelta(anchor.weekday()))).days // 7
            return weeks % 2 == 0
        return True

    def calendar_events(self, first, last):
        """가져오기 창에 보일 캘린더 일정: 고른 분류만, first~last 날짜. seen = 이미 가져온 적 있음.
        시간이 없는 일정은 start=None (가져올 때 사용자가 시각을 정한다)."""
        chosen, base = self.get("cal_cats"), self.get("cal_minutes", 60)
        cats = None if chosen is None else set(chosen)  # 고른 적 없으면 전부
        seen = {x["cal"] for x in self.all("calseen").values()}
        out = []
        for cid, date, name, time_, cat in self.db.execute(
                "SELECT id, date, name, time, cat FROM cal WHERE date BETWEEN ? AND ? AND deleted=0 ORDER BY date, time='', time",
                (first.isoformat(), last.isoformat())):
            if cats is not None and cat not in cats:
                continue
            try:
                start = parse_hm(time_) if time_ else None
            except ValueError:
                start = None
            length = self.preset_minutes(name) or base
            out.append(dict(cal=cid, date=date, title=name, calcat=cat, start=start, length=length,
                            end=None if start is None else min(DAY, start + length), seen=cid in seen))
        return out

    def import_calendar(self, events):
        """골라서 가져온 일정은 브로콜리의 '그날 블록'이 된다. 그 뒤로는 여기서 마음대로 고치고 지워도 되고,
        한 번 가져온 일정은 다시 가져오지 않는다 (지웠어도)."""
        for e in events:
            if e.get("start") is None:  # 시간 없는 일정은 시각을 정해야 가져온다
                continue
            self.put("once", {"date": e["date"], "title": e["title"], "cat": None, "calcat": e["calcat"],
                              "start": e["start"], "end": e["end"], "from_cal": e["cal"]})
            self.put("calseen", {"cal": e["cal"]}, f"calseen@{e['cal']}")

    def day(self, day, keep=False):
        """그날 보이는 블록들. 루틴 → 그날 바꾼 것 → 그날 넣은 것·캘린더 일정 → 겹치면 밀기.
        돌려주는 블록: {id, title, cat, start, end, source(routine|once|cal), block(루틴id), was(밀리기 전 시작), dropped}"""
        iso = day.isoformat()
        changes = {c["block"]: c for c in self.all("change").values() if c["date"] == iso}
        policy = self.get("overlap", "push")
        routine = []
        for b in self.all("block").values():
            if not self.active(b, day):
                continue
            c = changes.get(b["id"], {})
            if c.get("action") == "skip":
                continue
            r = dict(id=b["id"], block=b["id"], title=b["title"], cat=b.get("cat"), start=b["start"], end=b["end"], source="routine",
                     push=b.get("push", False), how=b.get("overlap") or ("push" if b.get("push") else "ask"), choice=c.get("action"))
            if c.get("action") == "move":
                r.update(start=c["start"], end=c["end"], choice="keep")
            routine.append(r)
        fixed = [dict(o, source="once") for o in self.all("once").values() if o["date"] == iso]
        placed, dropped = list(fixed), []
        hits = lambda a, b: a["start"] < b["end"] and b["start"] < a["end"]
        for r in sorted(routine, key=lambda r: (r["start"], r["end"])):
            want = "keep" if keep else r["choice"] or (r["how"] if r["how"] != "ask" else policy)
            if want == "keep" or not any(hits(r, f) for f in fixed + [p for p in placed if p.get("was") is not None]):
                placed.append(r)
                continue
            if want == "skip":
                dropped.append(dict(r, dropped=True))
                continue
            if want == "cover":  # 덮어쓰기: 겹친 부분만 잘라내고 나머지는 원래 시간 그대로
                pieces = [(r["start"], r["end"])]
                for f in fixed + [p for p in placed if p.get("was") is not None]:
                    pieces = [q for a, b in pieces for q in ((a, min(b, f["start"])), (max(a, f["end"]), b)) if q[0] < q[1]]
                pieces = [q for q in pieces if q[1] - q[0] >= 5]
                if not pieces:
                    dropped.append(dict(r, dropped=True))
                for n, (a, b) in enumerate(pieces):
                    placed.append(dict(r, id=r["id"] if n == 0 else f"{r['id']}#{n}", start=a, end=b, cut=True))
                continue
            length, was = r["end"] - r["start"], r["start"]
            moved = True
            while moved:  # 겹치는 것 뒤로 계속 민다
                moved = False
                for f in sorted(placed, key=lambda f: f["start"]):
                    if hits(r, f):
                        r["start"], r["end"], moved = f["end"], f["end"] + length, True
            if r["start"] >= DAY:
                dropped.append(dict(r, start=was, end=was + length, dropped=True))
                continue
            r.update(end=min(DAY, r["end"]), was=was)
            placed.append(r)
        return sorted(placed, key=lambda r: (r["start"], r["end"])), dropped

    def overlapped(self, day, start, end):
        """그날 이 시간과 겹치는 루틴 블록 (새로 넣을 때 물어보려고)."""
        shown, _ = self.day(day, keep=True)
        return [r for r in shown if r["source"] == "routine" and r["start"] < end and start < r["end"] and r.get("how", "ask") == "ask"]

    def choose(self, day, block_ids, action):
        """겹친 루틴을 그날만 어떻게 할지 정한다: push / cover / skip / keep."""
        for b in block_ids:
            self.put("change", {"block": b, "date": day.isoformat(), "action": action}, f"{b}@{day.isoformat()}")

    def change_day(self, day, block_id, action, start=None, end=None):
        data = {"block": block_id, "date": day.isoformat(), "action": action}
        if action == "move":
            data.update(start=start, end=end)
        self.put("change", data, f"{block_id}@{day.isoformat()}")

    def now_next(self, when=None):
        """지금 하는 블록과 다음 블록."""
        when = when or dt.datetime.now()
        minute = when.hour * 60 + when.minute
        shown, _ = self.day(when.date())
        now = next((b for b in shown if b["start"] <= minute < b["end"]), None)
        nxt = next((b for b in shown if b["start"] > minute), None)
        return now, nxt

    # ── 작은 루틴 ──
    def habits(self, day=None, hidden=False):
        """day가 있으면 그날 보일 루틴: 매일 루틴은 그 요일에, 주마다 루틴은 늘(이번 주를 숨겼으면 빼고)."""
        out = sorted(self.all("habit").values(), key=lambda h: (h.get("order", 0), h["title"]))
        if day is None:
            return out
        return [h for h in out if (weekly(h) and (hidden or h.get("hide") != self.period(h, day)[0].isoformat()))
                or (not weekly(h) and day.weekday() in h.get("days", list(range(7))))]

    def period(self, habit, day):
        """주마다 루틴에서 day가 든 한 주(첫날, 끝날)."""
        first = day - dt.timedelta((day.weekday() - habit.get("start", 0)) % 7)
        return first, first + dt.timedelta(6)

    def total(self, habit, day):
        """목표와 견줄 값: 매일 루틴은 그날 것, 주마다 루틴은 그 주(첫날~day)의 합."""
        if not weekly(habit):
            return self.tick(habit, day)
        first, _ = self.period(habit, day)
        return sum(self.tick(habit, first + dt.timedelta(n)) for n in range((day - first).days + 1))

    def add_week(self, habit, day, value):
        """주마다 루틴의 합을 value로 맞춘다. 오늘 것만 바꾸고, 모자라면(줄일 때) 앞의 날부터 뺀다."""
        first, _ = self.period(habit, day)
        diff = value - self.total(habit, day)
        today = self.tick(habit, day)
        if diff >= 0 or today + diff >= 0:
            return self.set_tick(habit, day, today + diff)
        self.set_tick(habit, day, 0)
        diff += today
        d = day - dt.timedelta(1)
        while diff < 0 and d >= first:
            v = self.tick(habit, d)
            if v:
                take = min(v, -diff)
                self.set_tick(habit, d, v - take)
                diff += take
            d -= dt.timedelta(1)

    def hide_week(self, habit, day, on=True):
        self.put("habit", dict({k: v for k, v in habit.items() if k != "id"}, hide=self.period(habit, day)[0].isoformat() if on else ""), habit["id"])

    def tick(self, habit, day):
        t = self.one(f"{habit['id']}@{day.isoformat()}")
        return t["value"] if t else 0

    def set_tick(self, habit, day, value):
        self.put("tick", {"habit": habit["id"], "date": day.isoformat(), "value": value}, f"{habit['id']}@{day.isoformat()}")

    def done(self, habit, value):
        return value >= max(1, habit.get("goal", 1))

    # ── 토마토 캘린더 일정 (읽기만) ──
    def apply_calendar(self, rows, cursor):
        with self.db:
            for r in rows:
                if r["id"] == "category-names" and r["name"]:
                    names = r["name"].split("\n")
                    if len(names) == 6:
                        self.set("cal_names", names)  # 캘린더에서 바꾼 분류 이름
                if r["date"] < "1000":  # 캘린더의 숨은 줄(분류 이름, 반복 목록 등)
                    continue
                old = self.db.execute("SELECT updated FROM cal WHERE id=?", (r["id"],)).fetchone()
                if old and old[0] >= r["updated"]:
                    continue
                self.db.execute("INSERT OR REPLACE INTO cal VALUES(?,?,?,?,?,?,?)",
                                (r["id"], r["date"], r["name"], r["time"], r["cat"], r["updated"], r["deleted"]))
        self.set("cal_cursor", cursor)
        return bool(rows)

    # ── 동기화 ──
    def dirty_rows(self):
        return [dict(zip(FIELDS, r)) for r in self.db.execute(f"SELECT {','.join(FIELDS)} FROM items WHERE dirty=1")]

    def apply_sync(self, remote, sent, cursor):
        """받은 것을 반영한다. 화면에 보이는 게 달라졌으면 True."""
        changed, pushed = False, {r["id"]: r["updated"] for r in sent}
        with self.db:
            for r in sent:  # 올리는 사이에 또 고친 것은 다음에 다시 올린다
                self.db.execute("UPDATE items SET dirty=0 WHERE id=? AND updated=?", (r["id"], r["updated"]))
            for r in remote:
                mine = self._raw(r["id"])
                if mine and mine["updated"] > r["updated"]:
                    if pushed.get(r["id"]) != mine["updated"]:
                        self.db.execute("UPDATE items SET dirty=1 WHERE id=?", (r["id"],))
                    continue
                if mine and mine["updated"] == r["updated"]:
                    self.db.execute("UPDATE items SET dirty=0 WHERE id=?", (r["id"],))
                    continue
                self.db.execute(f"INSERT OR REPLACE INTO items({','.join(FIELDS)},dirty) VALUES(?,?,?,?,?,?,0)", [r[f] for f in FIELDS])
                changed = True
        self.set("sync_cursor", cursor)
        if changed:
            self._cache.clear()
        return changed

    def reset_sync(self):
        with self.db:
            self.db.execute("UPDATE items SET dirty=1")
            self.db.execute("DELETE FROM cal")
        self.set("sync_cursor", None)
        self.set("cal_cursor", None)

    # ── 백업 ──
    def backup(self, keep=14):
        folder = self.folder / "backup"
        folder.mkdir(exist_ok=True)
        target = folder / f"broccoli-{dt.date.today():%Y%m%d}.db"
        if target.exists() or not self.db.execute("SELECT 1 FROM items WHERE kind<>'cat' LIMIT 1").fetchone():
            return
        part = target.with_suffix(".part")
        copy = sqlite3.connect(part)
        try:
            self.db.backup(copy)
        finally:
            copy.close()
        part.replace(target)
        for old in sorted(folder.glob("broccoli-*.db"))[:-keep]:
            old.unlink(missing_ok=True)

    def backups(self):
        out = []
        for f in sorted((self.folder / "backup").glob("broccoli-*.db"), reverse=True):
            try:
                out.append((dt.datetime.strptime(f.stem[9:], "%Y%m%d").date(), f))
            except ValueError:
                pass
        return out

    def restore_backup(self, path):
        """백업했던 때로 되돌린다. 지금 것은 지운 표시만 하므로 Ctrl+Z로 되돌릴 수 있다. 연동 중이면 다른 기기에도 반영된다."""
        db = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
        try:
            old = {r[0]: dict(zip(FIELDS, r)) for r in db.execute(f"SELECT {','.join(FIELDS)} FROM items WHERE deleted=0")}
        finally:
            db.close()
        now, undo, rows = time.time(), [], []
        for r in (dict(zip(FIELDS, x)) for x in self.db.execute(f"SELECT {','.join(FIELDS)} FROM items WHERE deleted=0")):
            if r["id"] not in old:
                undo.append(dict(r))
                rows.append(dict(r, deleted=1, updated=now))
        for r in old.values():
            mine = self._raw(r["id"])
            undo.append(dict(mine) if mine else {"id": r["id"], "missing": True})
            rows.append(dict(r, updated=now))
        self.undo_stack.append(undo)
        self._write(rows)
        return len(old)

    def close(self):
        self.db.close()
