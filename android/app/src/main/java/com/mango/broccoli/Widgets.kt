package com.mango.broccoli

import android.content.Context
import android.content.Intent
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.appwidget.updateAll
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.size
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.time.Duration
import java.time.LocalDate
import java.time.LocalDateTime
import java.util.concurrent.TimeUnit

/*
 * 홈 화면 위젯 2×2: 지금 블록과 다음 블록, 아래에 루틴 하나(+1 / 체크).
 * 앱이 꺼져 있어도 SyncWorker가 30분마다 동기화하고, 블록이 바뀌는 시각에 맞춰 새로 그린다.
 */

private fun col(hex: String, alpha: Float = 1f) = Color(android.graphics.Color.parseColor(hex)).copy(alpha = alpha)
private fun cp(hex: String, alpha: Float = 1f) = ColorProvider(col(hex, alpha))

fun widgetAlpha(store: Store) = store.getInt("widget_alpha", 100).coerceIn(0, 100) / 100f

/** 위젯에 나올 루틴: 고른 것, 없으면 오늘 있는 첫 번째 횟수 루틴, 없으면 첫 번째 루틴 */
fun widgetHabit(store: Store, day: LocalDate) = store.habits(day).filter { !weekly(it) }.let { list ->  // 위젯은 매일 루틴만
    list.firstOrNull { it.getString("id") == store.getString("widget_habit", "") }
        ?: list.firstOrNull { it.optString("how") == "count" } ?: list.firstOrNull()
}

@Composable
private fun Label(text: String, size: TextUnit, color: String, bold: Boolean = false, modifier: GlanceModifier = GlanceModifier) =
    Text(text, modifier, style = TextStyle(cp(color), size, if (bold) FontWeight.Bold else FontWeight.Medium), maxLines = 1)

class NowWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val core = Core.init(context)
        val store = core.store
        val pal = core.palette()
        val now = LocalDateTime.now()
        val today = now.toLocalDate()
        val (cur, nxt) = store.nowNext(now.hour * 60 + now.minute, today)
        val habit = widgetHabit(store, today)
        val value = habit?.let { store.tick(it, today) } ?: 0
        val alpha = widgetAlpha(store)
        val open = actionStartActivity(Intent(context, MainActivity::class.java))
        val colors = store.cats().mapIndexed { n, c -> c.getString("id") to (c.optString("color").ifEmpty { Theme.catColor(n, pal.dark) }) }.toMap()
        provideContent {
            Column(GlanceModifier.fillMaxSize().background(cp(pal.body, alpha)).cornerRadius(16.dp).padding(12.dp).clickable(open)) {
                Label("지금", 11.sp, pal.sub)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (cur != null) {
                        val c = cur.calcat?.let { Theme.calColor(it, pal.dark) } ?: colors[cur.cat] ?: pal.accent
                        Box(GlanceModifier.width(4.dp).height(16.dp).background(cp(c)).cornerRadius(2.dp)) {}
                        Spacer(GlanceModifier.width(6.dp))
                    }
                    Label(cur?.title ?: "비어 있는 시간", 17.sp, pal.ink, true)
                }
                if (cur != null) Label("~${hm(cur.end)}", 11.sp, pal.sub)
                Spacer(GlanceModifier.defaultWeight())
                Box(GlanceModifier.fillMaxWidth().background(cp(pal.soft, maxOf(alpha, .6f))).cornerRadius(8.dp).padding(horizontal = 8.dp, vertical = 5.dp)) {
                    Label(nxt?.let { "다음 ${hm(it.start)} ${it.title}" } ?: "오늘 남은 블록 없음", 12.sp, pal.onSoft)
                }
                if (habit != null) {
                    Spacer(GlanceModifier.height(6.dp))
                    Row(GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        val check = habit.optString("how") == "check"
                        val goal = maxOf(1, habit.optInt("goal", 1))
                        Label(habit.optString("title"), 12.sp, pal.ink, modifier = GlanceModifier.defaultWeight())
                        Label(if (check) (if (value > 0) "완료" else "") else "$value/$goal", 12.sp, pal.sub)
                        Spacer(GlanceModifier.width(6.dp))
                        Box(GlanceModifier.size(30.dp, 26.dp).background(cp(pal.accent)).cornerRadius(6.dp)
                            .clickable(actionRunCallback<PlusOne>()), Alignment.Center) {
                            Label(if (check) "✓" else "+1", 12.sp, pal.onAccent, true)
                        }
                    }
                }
            }
        }
    }
}

class NowReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = NowWidget()
}

/** 위젯의 +1 / 체크 단추 */
class PlusOne : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        val store = Core.init(context).store
        val today = LocalDate.now()
        val h = widgetHabit(store, today) ?: return
        val v = store.tick(h, today)
        store.setTick(h, today, if (h.optString("how") == "check") (if (v > 0) 0 else 1) else v + 1)
        NowWidget().updateAll(context)
        SyncWorker.pushSoon(context)
        Notes.run(context)
    }
}

class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val core = Core.init(applicationContext)
        core.syncOnce()
        Core.refreshWidgets()
        Notes.run(applicationContext)  // 다른 기기에서 바뀐 블록으로 알림을 다시 예약
        scheduleNext(applicationContext)
        return Result.success()
    }

    companion object {
        /** 위젯·알림에서 고친 것을 곧 올린다 */
        fun pushSoon(context: Context) = WorkManager.getInstance(context).enqueueUniqueWork("push", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<SyncWorker>().setInitialDelay(5, TimeUnit.SECONDS).build())

        fun schedule(context: Context) {
            WorkManager.getInstance(context).enqueueUniquePeriodicWork("sync", ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<SyncWorker>(30, TimeUnit.MINUTES).build())
            scheduleNext(context)
        }

        /** 다음에 블록이 바뀌는 시각(지금 블록이 끝나거나 다음 블록이 시작할 때, 아니면 자정)에 위젯을 새로 그린다 */
        fun scheduleNext(context: Context) {
            val store = Core.init(context).store
            val now = LocalDateTime.now()
            val minute = now.hour * 60 + now.minute
            val (cur, nxt) = store.nowNext(minute, now.toLocalDate())
            val at = listOfNotNull(cur?.end, nxt?.start).filter { it > minute }.minOrNull()
            val target = if (at != null && at < DAY) now.toLocalDate().atStartOfDay().plusMinutes(at.toLong()).plusSeconds(5)
            else now.toLocalDate().plusDays(1).atStartOfDay().plusSeconds(30)
            val wait = Duration.between(now, target).toMillis().coerceAtLeast(1000)
            WorkManager.getInstance(context).enqueueUniqueWork("next", ExistingWorkPolicy.REPLACE,
                OneTimeWorkRequestBuilder<SyncWorker>().setInitialDelay(wait, TimeUnit.MILLISECONDS).build())
        }
    }
}
