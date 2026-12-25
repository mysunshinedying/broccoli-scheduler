package com.mango.broccoli

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.LocalDate
import java.util.UUID

/**
 * 저장소(SQLite). PC 앱의 broccoli/store.py와 같은 표·같은 규칙을 쓴다.
 * 모든 것을 같은 모양의 줄(종류 + JSON 내용)로 저장해서 그대로 동기화한다. 종류는 store.py 위쪽 설명과 같다.
 */
const val DAY = 24 * 60
val WEEK = listOf("월", "화", "수", "목", "금", "토", "일")  // 월=0 (PC와 같다)
val CAL_DEFAULT = listOf("마감", "일정", "약속", "취미", "기념일", "기타")

fun now() = System.currentTimeMillis() / 1000.0
fun hm(m: Int) = "%02d:%02d".format(m / 60, m % 60)
fun parseHm(text: String): Int? = text.split(":").takeIf { it.size == 2 }?.let { (h, m) ->
    val a = h.trim().toIntOrNull(); val b = m.trim().toIntOrNull()
    if (a != null && b != null) a * 60 + b else null
}
fun LocalDate.week() = dayOfWeek.value - 1  // 월=0

/** 주마다 채우는 루틴인지 (예: 운동 주 3번) */
fun weekly(h: JSONObject) = h.optString("per") == "week"

data class Row(val id: String, val kind: String, val data: String, val created: Double, val updated: Double, val deleted: Int)

/** 그날 보이는 블록 하나. source = routine | once */
data class Blk(
    val id: String, val title: String, val cat: String?, val start: Int, val end: Int, val source: String,
    val block: String? = null, val was: Int? = null, val cut: Boolean = false, val calcat: Int? = null,
    val how: String = "ask", val choice: String? = null, val dropped: Boolean = false,
)

/** SQLite를 쓰는 최소한의 창구. 폰에서는 안드로이드 것을, 시험에서는 컴퓨터용을 끼운다. */
interface Db {
    fun query(sql: String, args: List<Any?> = emptyList()): List<List<Any?>>
    fun exec(sql: String, args: List<Any?> = emptyList())
    fun <T> tx(block: () -> T): T
}

class Store(val folder: File, open: (File) -> Db) {
    private val db: Db
    var onChange: (() -> Unit)? = null
    private val cache = HashMap<String, List<JSONObject>>()
    private val undoStack = ArrayDeque<List<Row?>>()

    init {
        folder.mkdirs()
        db = open(File(folder, "broccoli.db"))
        db.query("PRAGMA journal_mode=WAL")
        db.exec("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.exec("""CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL,
            created REAL NOT NULL, updated REAL NOT NULL, deleted INTEGER NOT NULL DEFAULT 0, dirty INTEGER NOT NULL DEFAULT 1)""")
        db.exec("CREATE INDEX IF NOT EXISTS items_kind ON items(kind, deleted)")
        db.exec("CREATE TABLE IF NOT EXISTS cal(id TEXT PRIMARY KEY, date TEXT, name TEXT, time TEXT, cat INTEGER, updated REAL, deleted INTEGER)")
        db.exec("CREATE INDEX IF NOT EXISTS cal_date ON cal(date)")
    }

    // ── 설정 (값은 PC와 같게 JSON 글자로 저장) ──
    fun raw(key: String): Any? = db.query("SELECT value FROM settings WHERE key=?", listOf(key)).firstOrNull()?.get(0)
        ?.let { runCatching { JSONArray("[$it]").get(0) }.getOrNull() }?.takeIf { it != JSONObject.NULL }

    fun setRaw(key: String, value: Any?) =
        db.exec("INSERT OR REPLACE INTO settings VALUES(?,?)", listOf(key, JSONArray().put(value ?: JSONObject.NULL).toString().removeSurrounding("[", "]")))

    fun getString(key: String, default: String) = raw(key) as? String ?: default
    fun getInt(key: String, default: Int) = (raw(key) as? Number)?.toInt() ?: default
    fun getBool(key: String, default: Boolean) = raw(key) as? Boolean ?: default
    fun set(key: String, value: Any?) = setRaw(key, value)

    // ── 줄 읽기·쓰기 ──
    fun all(kind: String): List<JSONObject> = cache.getOrPut(kind) {
        db.query("SELECT id, data FROM items WHERE kind=? AND deleted=0", listOf(kind))
            .map { JSONObject(it[1] as String).put("id", it[0] as String) }
    }

    fun one(id: String): JSONObject? = db.query("SELECT kind, data, deleted FROM items WHERE id=?", listOf(id)).firstOrNull()
        ?.takeIf { (it[2] as Number).toInt() == 0 }?.let { JSONObject(it[1] as String).put("id", id).put("kind", it[0] as String) }

    private fun rawRow(id: String): Row? = db.query("SELECT id, kind, data, created, updated, deleted FROM items WHERE id=?", listOf(id))
        .firstOrNull()?.let { Row(it[0] as String, it[1] as String, it[2] as String, (it[3] as Number).toDouble(), (it[4] as Number).toDouble(), (it[5] as Number).toInt()) }

    private fun write(rows: List<Row>) {
        db.tx {
            for (r in rows) db.exec("INSERT OR REPLACE INTO items(id,kind,data,created,updated,deleted,dirty) VALUES(?,?,?,?,?,?,1)",
                listOf(r.id, r.kind, r.data, r.created, r.updated, r.deleted))
        }
        cache.clear()
        onChange?.invoke()
    }

    /** 새로 넣거나(id 없음) 고친다. 고유번호를 돌려준다. */
    fun put(kind: String, data: JSONObject, id: String? = null): String {
        val key = id ?: UUID.randomUUID().toString().replace("-", "")
        val old = rawRow(key)
        val body = JSONObject(data.toString()).apply { remove("id"); remove("kind") }
        undoStack.addLast(listOf(old ?: Row(key, "", "", 0.0, 0.0, -1)))
        while (undoStack.size > 100) undoStack.removeFirst()
        val t = now()
        write(listOf(Row(key, kind, body.toString(), old?.created ?: t, t, 0)))
        return key
    }

    fun remove(vararg ids: String) {
        val rows = ids.mapNotNull { rawRow(it) }.filter { it.deleted == 0 }
        if (rows.isEmpty()) return
        undoStack.addLast(rows)
        write(rows.map { it.copy(deleted = 1, updated = now()) })
    }

    fun undo(): Boolean {
        val last = undoStack.removeLastOrNull() ?: return false
        write(last.mapNotNull { old ->
            if (old == null) null
            else if (old.deleted == -1) rawRow(old.id)?.copy(deleted = 1, updated = now())
            else old.copy(updated = now())
        })
        return true
    }

    // ── 분류·자주 쓰는 블록 ──
    fun cats() = all("cat").sortedWith(compareBy({ it.optInt("order") }, { it.optString("name") }))
    fun presets() = all("preset").sortedWith(compareBy({ it.optInt("order") }, { it.optString("title") }))
    fun presetMinutes(title: String) = all("preset").firstOrNull { it.optString("title").trim() == title.trim() }?.optInt("minutes")

    // ── 하루 ──
    fun active(b: JSONObject, day: LocalDate): Boolean {
        val iso = day.toString()
        val from = b.optString("from"); val to = b.optString("to")
        if (from.isNotEmpty() && iso < from || to.isNotEmpty() && iso > to) return false
        val rep = b.optJSONObject("rep") ?: JSONObject().put("kind", "week").put("days", JSONArray((0..6).toList())).put("every", 1)
        val anchor = LocalDate.parse(rep.optString("anchor").ifEmpty { from.ifEmpty { "2026-01-05" } })
        if (rep.optString("kind") == "days") {
            val gap = day.toEpochDay() - anchor.toEpochDay()
            return gap >= 0 && gap % maxOf(1, rep.optInt("n", 1)) == 0L
        }
        val days = rep.optJSONArray("days") ?: JSONArray()
        if ((0 until days.length()).none { days.getInt(it) == day.week() }) return false
        if (rep.optInt("every", 1) == 2) {
            val a = day.minusDays(day.week().toLong()).toEpochDay(); val b2 = anchor.minusDays(anchor.week().toLong()).toEpochDay()
            return Math.floorDiv(a - b2, 7L) % 2 == 0L
        }
        return true
    }

    private fun opt(o: JSONObject, k: String): String? = if (o.isNull(k)) null else o.optString(k).ifEmpty { null }
    private fun optInt(o: JSONObject, k: String): Int? = if (o.isNull(k) || !o.has(k)) null else o.optInt(k)

    /** 그날 보이는 블록들과 빠진 블록들. store.py의 day()와 같은 순서·규칙. */
    fun day(day: LocalDate, keep: Boolean = false): Pair<List<Blk>, List<Blk>> {
        val iso = day.toString()
        val changes = all("change").filter { it.optString("date") == iso }.associateBy { it.optString("block") }
        val policy = getString("overlap", "push")
        val routine = mutableListOf<Blk>()
        for (b in all("block")) {
            if (!active(b, day)) continue
            val c = changes[b.getString("id")]
            val action = c?.optString("action")?.ifEmpty { null }
            if (action == "skip") continue
            val how = opt(b, "overlap") ?: if (b.optBoolean("push")) "push" else "ask"
            var r = Blk(b.getString("id"), b.optString("title"), opt(b, "cat"), b.optInt("start"), b.optInt("end"), "routine",
                block = b.getString("id"), how = how, choice = action)
            if (action == "move") r = r.copy(start = c.optInt("start"), end = c.optInt("end"), choice = "keep")
            routine += r
        }
        val fixed = all("once").filter { it.optString("date") == iso }.map {
            Blk(it.getString("id"), it.optString("title"), opt(it, "cat"), it.optInt("start"), it.optInt("end"), "once", calcat = optInt(it, "calcat"))
        }
        val placed = fixed.toMutableList()
        val dropped = mutableListOf<Blk>()
        fun hits(a: Blk, b: Blk) = a.start < b.end && b.start < a.end
        for (r0 in routine.sortedWith(compareBy({ it.start }, { it.end }))) {
            var r = r0
            val want = if (keep) "keep" else r.choice ?: if (r.how != "ask") r.how else policy
            val walls = fixed + placed.filter { it.was != null }
            if (want == "keep" || walls.none { hits(r, it) }) { placed += r; continue }
            if (want == "skip") { dropped += r.copy(dropped = true); continue }
            if (want == "cover") {
                var pieces = listOf(r.start to r.end)
                for (f in walls) pieces = pieces.flatMap { (a, b) -> listOf(a to minOf(b, f.start), maxOf(a, f.end) to b) }.filter { it.first < it.second }
                pieces = pieces.filter { it.second - it.first >= 5 }
                if (pieces.isEmpty()) dropped += r.copy(dropped = true)
                pieces.forEachIndexed { n, (a, b) -> placed += r.copy(id = if (n == 0) r.id else "${r.id}#$n", start = a, end = b, cut = true) }
                continue
            }
            val length = r.end - r.start; val was = r.start
            var moved = true
            while (moved) {  // 겹치는 것 뒤로 계속 민다
                moved = false
                for (f in placed.sortedBy { it.start }) if (hits(r, f)) { r = r.copy(start = f.end, end = f.end + length); moved = true }
            }
            if (r.start >= DAY) { dropped += r.copy(start = was, end = was + length, dropped = true); continue }
            placed += r.copy(end = minOf(DAY, r.end), was = was)
        }
        return placed.sortedWith(compareBy({ it.start }, { it.end })) to dropped
    }

    /** 그날 이 시간과 겹치는 루틴 블록 (새로 넣을 때 물어보려고) */
    fun overlapped(day: LocalDate, start: Int, end: Int) =
        day(day, keep = true).first.filter { it.source == "routine" && it.start < end && start < it.end && it.how == "ask" }

    fun choose(day: LocalDate, blocks: List<String>, action: String) {
        for (b in blocks) put("change", JSONObject().put("block", b).put("date", day.toString()).put("action", action), "$b@$day")
    }

    fun changeDay(day: LocalDate, block: String, action: String, start: Int? = null, end: Int? = null) {
        val data = JSONObject().put("block", block).put("date", day.toString()).put("action", action)
        if (action == "move") data.put("start", start).put("end", end)
        put("change", data, "$block@$day")
    }

    fun nowNext(minute: Int, day: LocalDate = LocalDate.now()): Pair<Blk?, Blk?> {
        val shown = day(day).first
        return shown.firstOrNull { it.start <= minute && minute < it.end } to shown.firstOrNull { it.start > minute }
    }

    // ── 루틴 (PC에서는 처음에 작은 루틴이라고 불렀다) ──
    /** day가 있으면 그날 보일 루틴: 매일 루틴은 그 요일에, 주마다 루틴은 늘(이번 주를 숨겼으면 빼고). PC store.habits와 같다. */
    fun habits(day: LocalDate? = null, hidden: Boolean = false) = all("habit").sortedWith(compareBy({ it.optInt("order") }, { it.optString("title") }))
        .filter { h ->
            when {
                day == null -> true
                weekly(h) -> hidden || h.optString("hide") != period(h, day).first.toString()
                else -> h.optJSONArray("days")?.let { d -> (0 until d.length()).any { d.getInt(it) == day.week() } } ?: true
            }
        }

    /** 주마다 루틴에서 day가 든 한 주 (첫날, 끝날) */
    fun period(h: JSONObject, day: LocalDate): Pair<LocalDate, LocalDate> {
        val first = day.minusDays(((day.week() - h.optInt("start", 0)) % 7 + 7).toLong() % 7)
        return first to first.plusDays(6)
    }

    /** 목표와 견줄 값: 매일 루틴은 그날 것, 주마다 루틴은 그 주(첫날~day)의 합 */
    fun total(h: JSONObject, day: LocalDate): Int {
        if (!weekly(h)) return tick(h, day)
        val first = period(h, day).first
        var sum = 0; var d = first
        while (!d.isAfter(day)) { sum += tick(h, d); d = d.plusDays(1) }
        return sum
    }

    /** 주마다 루틴의 합을 value로 맞춘다. 오늘 것만 바꾸고, 줄일 때 모자라면 앞의 날부터 뺀다. */
    fun addWeek(h: JSONObject, day: LocalDate, value: Int) {
        val first = period(h, day).first
        var diff = value - total(h, day)
        val today = tick(h, day)
        if (diff >= 0 || today + diff >= 0) { setTick(h, day, today + diff); return }
        setTick(h, day, 0); diff += today
        var d = day.minusDays(1)
        while (diff < 0 && !d.isBefore(first)) {
            val v = tick(h, d)
            if (v > 0) { val take = minOf(v, -diff); setTick(h, d, v - take); diff += take }
            d = d.minusDays(1)
        }
    }

    fun hideWeek(h: JSONObject, day: LocalDate, on: Boolean = true) {
        val data = JSONObject(h.toString()).put("hide", if (on) period(h, day).first.toString() else "")
        data.remove("id"); data.remove("kind")
        put("habit", data, h.getString("id"))
    }

    fun tick(h: JSONObject, day: LocalDate) = one("${h.getString("id")}@$day")?.optInt("value") ?: 0
    fun setTick(h: JSONObject, day: LocalDate, value: Int) =
        put("tick", JSONObject().put("habit", h.getString("id")).put("date", day.toString()).put("value", value), "${h.getString("id")}@$day")
    fun done(h: JSONObject, value: Int) = value >= maxOf(1, h.optInt("goal", 1))

    // ── 토마토 캘린더 (읽기만, 누를 때만 가져온다) ──
    /** start == null: 시간 없는 일정 (가져올 때 시각을 정한다). length: 정했을 때 쓸 길이. */
    data class CalEvent(val cal: String, val date: String, val title: String, val calcat: Int, val start: Int?, val end: Int?, val seen: Boolean, val length: Int = 60)

    fun calNames(): List<String> = (raw("cal_names") as? JSONArray)?.let { a -> (0 until a.length()).map { a.getString(it) } } ?: CAL_DEFAULT

    fun calendarEvents(first: LocalDate, last: LocalDate): List<CalEvent> {
        val chosen = (raw("cal_cats") as? JSONArray)?.let { a -> (0 until a.length()).map { a.getInt(it) }.toSet() }
        val base = getInt("cal_minutes", 60)
        val seen = all("calseen").map { it.optString("cal") }.toSet()
        return db.query("SELECT id, date, name, time, cat FROM cal WHERE date BETWEEN ? AND ? AND deleted=0 ORDER BY date, time='', time",
            listOf(first.toString(), last.toString())).mapNotNull { r ->
            val cat = (r[4] as Number).toInt()
            if (chosen != null && cat !in chosen) return@mapNotNull null
            val start = (r[3] as String).takeIf { it.isNotEmpty() }?.let { parseHm(it) }
            val length = presetMinutes(r[2] as String) ?: base
            CalEvent(r[0] as String, r[1] as String, r[2] as String, cat, start, start?.let { minOf(DAY, it + length) }, r[0] as String in seen, length)
        }
    }

    fun importCalendar(events: List<CalEvent>) {
        for (e in events) {
            if (e.start == null) continue  // 시간 없는 일정은 시각을 정해야 가져온다
            put("once", JSONObject().put("date", e.date).put("title", e.title).put("cat", JSONObject.NULL).put("calcat", e.calcat)
                .put("start", e.start).put("end", e.end).put("from_cal", e.cal))
            put("calseen", JSONObject().put("cal", e.cal), "calseen@${e.cal}")
        }
    }

    data class CalRow(val id: String, val date: String, val name: String, val time: String, val cat: Int, val updated: Double, val deleted: Int)

    fun applyCalendar(rows: List<CalRow>, cursor: JSONArray?): Boolean {
        db.tx {
            for (r in rows) {
                if (r.id == "category-names" && r.name.isNotEmpty()) {
                    val names = r.name.split("\n")
                    if (names.size == 6) set("cal_names", JSONArray(names))
                }
                if (r.date < "1000") continue
                val old = db.query("SELECT updated FROM cal WHERE id=?", listOf(r.id)).firstOrNull()
                if (old != null && (old[0] as Number).toDouble() >= r.updated) continue
                db.exec("INSERT OR REPLACE INTO cal VALUES(?,?,?,?,?,?,?)", listOf(r.id, r.date, r.name, r.time, r.cat, r.updated, r.deleted))
            }
        }
        set("cal_cursor", cursor)
        return rows.isNotEmpty()
    }

    // ── 동기화 ──
    fun dirtyRows(): List<Row> = db.query("SELECT id, kind, data, created, updated, deleted FROM items WHERE dirty=1").map {
        Row(it[0] as String, it[1] as String, it[2] as String, (it[3] as Number).toDouble(), (it[4] as Number).toDouble(), (it[5] as Number).toInt())
    }

    fun cursor(key: String) = raw(key) as? JSONArray

    /** 받은 것을 반영한다. 화면에 보이는 게 달라졌으면 true. */
    fun applySync(remote: List<Row>, sent: List<Row>, cursor: JSONArray?): Boolean {
        var changed = false
        val pushed = sent.associate { it.id to it.updated }
        db.tx {
            for (r in sent) db.exec("UPDATE items SET dirty=0 WHERE id=? AND updated=?", listOf(r.id, r.updated))
            for (r in remote) {
                val mine = rawRow(r.id)
                if (mine != null && mine.updated > r.updated) {
                    if (pushed[r.id] != mine.updated) db.exec("UPDATE items SET dirty=1 WHERE id=?", listOf(r.id))
                    continue
                }
                if (mine != null && mine.updated == r.updated) { db.exec("UPDATE items SET dirty=0 WHERE id=?", listOf(r.id)); continue }
                db.exec("INSERT OR REPLACE INTO items(id,kind,data,created,updated,deleted,dirty) VALUES(?,?,?,?,?,?,0)",
                    listOf(r.id, r.kind, r.data, r.created, r.updated, r.deleted))
                changed = true
            }
        }
        set("sync_cursor", cursor)
        if (changed) cache.clear()
        return changed
    }

    fun resetSync() {
        db.tx { db.exec("UPDATE items SET dirty=1"); db.exec("DELETE FROM cal") }
        set("sync_cursor", null); set("cal_cursor", null)
    }
}
