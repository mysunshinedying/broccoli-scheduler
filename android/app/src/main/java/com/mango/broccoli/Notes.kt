package com.mango.broccoli

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId

/**
 * 알림: 블록 시작(N분 전), 다음 블록 미리(지금 블록이 끝나기 5분 전), 루틴(정한 시각까지 못 채웠으면).
 * PC의 broccoli/notes.py와 같은 규칙. 설정도 같은 이름(이 폰에만 저장).
 */
object Notes {
    const val WINDOW = 10  // 놓친 알림은 10분 안이면 띄운다
    private const val CHANNEL = "notes"

    data class Trig(val at: Int, val key: String, val kind: String, val title: String, val text: String, val habit: String? = null, val check: Boolean = false)

    private fun blockKey(b: Blk) = b.block ?: b.id

    fun off(store: Store) = (store.raw("note_off") as? JSONArray)?.let { a -> (0 until a.length()).map { a.getString(it) }.toSet() } ?: emptySet()

    fun triggers(store: Store, day: LocalDate): List<Trig> {
        if (!store.getBool("note_on", true) || store.getString("note_mute", "") == day.toString()) return emptyList()
        val off = off(store)
        val out = mutableListOf<Trig>()
        val shown = store.day(day).first
        val before = store.getInt("note_before", 5)
        val startOn = store.getBool("note_start", true)
        fun span(b: Blk) = "${hm(b.start)}~${hm(b.end)}" + when { b.was != null -> " · 밀림"; b.cut -> " · 잘림"; else -> "" }
        if (startOn) for (b in shown) if (blockKey(b) !in off)
            out += Trig(b.start - before, "s|${blockKey(b)}|$day|${b.start}", "start", b.title, span(b))
        if (store.getBool("note_next", true)) for (b in shown) {  // 시작 알림과 거의 같은 때면 하나만 (시작 알림)
            val n = shown.firstOrNull { it.start >= b.end - 1 && it !== b } ?: continue
            val same = startOn && kotlin.math.abs((n.start - before) - (b.end - 5)) <= 5
            if (!same && n.start - b.end <= 30 && blockKey(n) !in off && b.end - b.start > 10)
                out += Trig(b.end - 5, "n|${blockKey(n)}|$day|${n.start}", "next", "다음: ${n.title}", "${span(n)} · 지금 ${b.title} ~${hm(b.end)}")
        }
        if (store.getBool("note_habit", true)) {
            val at = parseHm(store.getString("note_habit_time", "21:00")) ?: (21 * 60)
            for (h in store.habits(day)) {
                if (weekly(h) && day != store.period(h, day).second) continue  // 주마다 루틴은 그 주 마지막 날에만
                val id = h.getString("id"); val v = store.total(h, day)
                if (id in off || store.done(h, v)) continue
                val whenText = if (weekly(h)) "이번 주" else "오늘"
                val goal = maxOf(1, h.optInt("goal", 1)); val unit = h.optString("unit")
                val check = h.optString("how") == "check"
                out += Trig(at, "h|$id|$day", "habit", if (check) h.optString("title") else "${h.optString("title")} ${"%,d".format(v)}/${"%,d".format(goal)}$unit",
                    if (check) "$whenText 아직 안 했어요" else "$whenText ${"%,d".format(goal - v)}$unit 남았어요", id, check)
            }
        }
        return out
    }

    private fun fired(store: Store, day: LocalDate): MutableSet<String> {
        val o = store.raw("note_fired") as? JSONObject ?: return mutableSetOf()
        if (o.optString("day") != day.toString()) return mutableSetOf()
        val a = o.optJSONArray("keys") ?: return mutableSetOf()
        return (0 until a.length()).map { a.getString(it) }.toMutableSet()
    }

    private fun remember(store: Store, day: LocalDate, keys: Set<String>) =
        store.set("note_fired", JSONObject().put("day", day.toString()).put("keys", JSONArray(keys.sorted())))

    /** 다시 알릴 것(5분 뒤 다시): [{at: epoch초, key, kind, title, text, habit, check}] */
    private fun snoozed(store: Store) = (store.raw("note_snooze") as? JSONArray) ?: JSONArray()

    fun canPost(context: Context) = Build.VERSION.SDK_INT < 33 ||
        ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    /** 지금 띄울 것을 띄우고, 다음 알림 시각에 깨우도록 예약한다. 앱·알람·재부팅·동기화 뒤에 부른다. */
    fun run(context: Context) {
        val store = Core.init(context).store
        val now = LocalDateTime.now()
        val day = now.toLocalDate(); val minute = now.hour * 60 + now.minute
        val list = triggers(store, day)
        val fired = fired(store, day)
        for (t in list) if (t.at <= minute && minute < t.at + WINDOW && t.key !in fired) { post(context, t); fired += t.key }
        remember(store, day, fired)
        val nowSec = System.currentTimeMillis() / 1000
        val sn = snoozed(store); val keep = JSONArray()
        for (i in 0 until sn.length()) {
            val o = sn.getJSONObject(i)
            if (o.optLong("at") <= nowSec) {
                if (store.getBool("note_on", true)) post(context, Trig(0, o.optString("key"), o.optString("kind"), o.optString("title"), o.optString("text"),
                    o.optString("habit").ifEmpty { null }, o.optBoolean("check")))
            } else keep.put(o)
        }
        store.set("note_snooze", keep)
        // 다음 깨울 때: 오늘 남은 알림 · 다시 알릴 것 · 자정 직후(다음날 알림을 다시 계산)
        val zone = ZoneId.systemDefault()
        val midnight = day.plusDays(1).atStartOfDay(zone).toEpochSecond() + 30
        var next = midnight
        for (t in list) if (t.at > minute && t.key !in fired) next = minOf(next, day.atStartOfDay(zone).toEpochSecond() + t.at * 60L)
        for (i in 0 until keep.length()) next = minOf(next, keep.getJSONObject(i).optLong("at"))
        schedule(context, next * 1000)
    }

    private fun schedule(context: Context, atMillis: Long) {
        val am = context.getSystemService(AlarmManager::class.java) ?: return
        val pi = PendingIntent.getBroadcast(context, 1, Intent(context, NoteReceiver::class.java).setAction("tick"),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val exact = Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()
        if (exact) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMillis, pi)
        else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMillis, pi)  // 정확한 알람이 막혀 있으면 조금 늦을 수 있다
    }

    private fun channel(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java)
        if (nm.getNotificationChannel(CHANNEL) == null)
            nm.createNotificationChannel(NotificationChannel(CHANNEL, "블록·루틴 알림", NotificationManager.IMPORTANCE_HIGH))
    }

    private fun action(context: Context, what: String, t: Trig, id: Int) = PendingIntent.getBroadcast(context, id * 10 + what.hashCode() % 10,
        Intent(context, NoteReceiver::class.java).setAction(what).putExtra("key", t.key).putExtra("kind", t.kind).putExtra("title", t.title)
            .putExtra("text", t.text).putExtra("habit", t.habit).putExtra("check", t.check).putExtra("id", id),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

    fun post(context: Context, t: Trig) {
        if (!canPost(context)) return
        channel(context)
        val id = t.key.hashCode()
        val small = when (t.kind) {
            "habit" -> "${Core.init(context).store.getString("note_habit_time", "21:00")} 루틴 알림"
            "next" -> "곧 끝나요"
            else -> "곧 시작"
        }
        val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val b = NotificationCompat.Builder(context, CHANNEL).setSmallIcon(R.drawable.ic_note)
            .setContentTitle(t.title).setContentText(t.text).setSubText(small).setContentIntent(open).setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH).setCategory(NotificationCompat.CATEGORY_REMINDER)
        if (t.kind == "habit") b.addAction(0, if (t.check) "✓ 했어요" else "+1", action(context, "plus", t, id))
        if (t.kind != "next") b.addAction(0, "5분 뒤 다시", action(context, "snooze", t, id))
        b.addAction(0, if (t.kind == "habit") "이 루틴 알림 끄기" else "이 블록 알림 끄기", action(context, "off", t, id))
        runCatching { NotificationManagerCompat.from(context).notify(id, b.build()) }
    }
}

/** 알람이 울릴 때, 알림 단추를 눌렀을 때, 폰을 켰을 때 */
class NoteReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val store = Core.init(context).store
        val id = intent.getIntExtra("id", 0)
        when (intent.action) {
            "plus" -> {
                val h = intent.getStringExtra("habit")?.let { store.one(it) }
                if (h != null) {
                    val day = LocalDate.now(); val check = intent.getBooleanExtra("check", false)
                    if (weekly(h)) store.addWeek(h, day, if (check) 1 else store.total(h, day) + 1)
                    else store.setTick(h, day, if (check) 1 else store.tick(h, day) + 1)
                }
                NotificationManagerCompat.from(context).cancel(id)
                SyncWorker.pushSoon(context)
            }
            "snooze" -> {
                val o = JSONObject().put("at", System.currentTimeMillis() / 1000 + 300).put("key", intent.getStringExtra("key"))
                    .put("kind", intent.getStringExtra("kind")).put("title", intent.getStringExtra("title")).put("text", intent.getStringExtra("text"))
                    .put("habit", intent.getStringExtra("habit") ?: "").put("check", intent.getBooleanExtra("check", false))
                store.set("note_snooze", ((store.raw("note_snooze") as? JSONArray) ?: JSONArray()).put(o))
                NotificationManagerCompat.from(context).cancel(id)
            }
            "off" -> {
                val key = intent.getStringExtra("key")?.split("|")?.getOrNull(1)
                if (key != null) store.set("note_off", JSONArray((Notes.off(store) + key).sorted()))
                NotificationManagerCompat.from(context).cancel(id)
            }
        }
        Notes.run(context)
    }
}
