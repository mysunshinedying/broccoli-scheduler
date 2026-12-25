package com.mango.broccoli

import android.app.DatePickerDialog
import android.app.TimePickerDialog
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.Icon
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

val Suit = FontFamily(
    Font(R.font.suit_regular, FontWeight.W400),
    Font(R.font.suit_medium, FontWeight.W500),
    Font(R.font.suit_bold, FontWeight.W700),
)

fun c(hex: String) = Color(android.graphics.Color.parseColor(hex))

@Composable
fun T(
    text: String, size: Int = 14, color: String, weight: Int = 500, modifier: Modifier = Modifier,
    align: TextAlign? = null, lines: Int = Int.MAX_VALUE,
) = Text(
    text, modifier, color = c(color), fontSize = size.sp, fontFamily = Suit, fontWeight = FontWeight(weight),
    textAlign = align, maxLines = lines, overflow = TextOverflow.Ellipsis, lineHeight = (size * 1.3).sp,
)

private val R8 = RoundedCornerShape(8.dp)
private val R6 = RoundedCornerShape(6.dp)

/** 둥근 단추. main = 테마색 채움 */
@Composable
fun Btn(pal: Palette, text: String, main: Boolean = false, danger: Boolean = false, modifier: Modifier = Modifier, act: () -> Unit) {
    val bg = when { danger -> "#9E0000"; main -> pal.accent; else -> pal.body }
    Box(modifier.clip(R8).background(c(bg)).border(1.dp, c(if (main || danger) bg else pal.line), R8).clickable { act() }
        .padding(14.dp, 9.dp), Alignment.Center) {
        T(text, 13, if (danger) "#FFFFFF" else if (main) pal.onAccent else pal.ink, if (main || danger) 700 else 500)
    }
}

@Composable
fun Pick(pal: Palette, text: String, on: Boolean, modifier: Modifier = Modifier, act: () -> Unit) =
    Box(modifier.clip(R8).background(c(if (on) pal.soft else pal.body)).border(if (on) 2.dp else 1.dp, c(if (on) pal.icon else pal.line), R8)
        .clickable { act() }.padding(12.dp, 8.dp), Alignment.Center) { T(text, 13, pal.ink, if (on) 700 else 500) }

@Composable
fun Field(pal: Palette, value: String, hint: String, number: Boolean = false, modifier: Modifier = Modifier, done: () -> Unit = {}, change: (String) -> Unit) {
    Box(modifier.clip(R8).border(1.dp, c(pal.line), R8).padding(12.dp, 10.dp)) {
        if (value.isEmpty()) T(hint, 15, pal.faint)
        BasicTextField(value, change, Modifier.fillMaxWidth(),
            textStyle = TextStyle(color = c(pal.ink), fontSize = 15.sp, fontFamily = Suit, fontWeight = FontWeight.W500),
            cursorBrush = SolidColor(c(pal.ink)), singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done, keyboardType = if (number) KeyboardType.Number else KeyboardType.Text),
            keyboardActions = KeyboardActions { done() })
    }
}

/** 시각 단추: 누르면 시계가 뜬다 (5분 단위로 맞춘다) */
@Composable
fun TimeBtn(pal: Palette, minute: Int, end: Boolean = false, set: (Int) -> Unit) {
    val context = LocalContext.current
    Box(Modifier.clip(R8).border(1.dp, c(pal.line), R8).clickable {
        TimePickerDialog(context, { _, h, m ->
            var v = h * 60 + (m + 2) / 5 * 5
            if (end && v == 0) v = DAY
            set(v.coerceAtMost(DAY))
        }, minute / 60 % 24, minute % 60, true).show()
    }.padding(14.dp, 9.dp)) { T(hm(minute), 15, pal.ink, 700) }
}

@Composable
fun Panel(pal: Palette, title: String, close: () -> Unit, buttons: @Composable RowScope.() -> Unit = {}, body: @Composable ColumnScope.() -> Unit) {
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.padding(18.dp).fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(c(pal.body)).padding(20.dp, 18.dp, 14.dp, 10.dp)) {
            T(title, 18, pal.ink, 700)
            Spacer(Modifier.height(12.dp))
            Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(end = 6.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp), content = body)
            Row(Modifier.fillMaxWidth().padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.End),
                verticalAlignment = Alignment.CenterVertically, content = buttons)
        }
    }
}

fun colorsOf(store: Store, pal: Palette) =
    store.cats().mapIndexed { n, c -> c.getString("id") to c.optString("color").ifEmpty { Theme.catColor(n, pal.dark) } }.toMap()

fun blockColor(b: Blk, colors: Map<String, String>, pal: Palette): Pair<String, String?> = b.calcat?.let {
    val line = Theme.calColor(it, pal.dark)
    Theme.mix(line, pal.body, if (pal.dark) .62 else .8) to line  // 캘린더에서 가져온 블록: 캘린더 분류 색 점선
} ?: ((colors[b.cat] ?: pal.soft) to null)

// ── 바탕 ──
@Composable
fun Root(app: AppState, pal: Palette) {
    Column(Modifier.fillMaxSize().background(c(pal.body)).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))) {
        Box(Modifier.weight(1f).fillMaxWidth()) {
            when (app.tab) {
                0 -> TodayScreen(app, pal)
                1 -> RoutinesScreen(app, pal)
                2 -> HabitsScreen(app, pal)
                else -> SettingsScreen(app, pal)
            }
        }
        Row(Modifier.fillMaxWidth().background(c(pal.side)).drawBehind { drawLine(c(pal.line), Offset(0f, 0f), Offset(size.width, 0f), 1.dp.toPx()) }
            .windowInsetsPadding(WindowInsets.navigationBars)) {
            listOf("오늘", "주간 루틴", "루틴", "설정").forEachIndexed { i, name ->
                val on = app.tab == i
                Box(Modifier.weight(1f).height(52.dp).clickable { app.tab = i }, Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        T(name, 13, if (on) pal.ink else pal.sub, if (on) 700 else 500)
                        Spacer(Modifier.height(4.dp))
                        Box(Modifier.size(18.dp, 3.dp).clip(R6).background(if (on) c(pal.icon) else Color.Transparent))
                    }
                }
            }
        }
    }
}

// ── 오늘 ──
private const val SPAN = 3650  // 앞뒤로 넘겨볼 수 있는 날 수

/** 오늘 화면. 좌우로 밀면 날짜가 넘어간다 (캘린더 앱의 달 넘기기처럼 부드럽게). */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun TodayScreen(app: AppState, pal: Palette) {
    var clock by remember { mutableStateOf(LocalDateTime.now()) }
    LaunchedEffect(Unit) {
        while (true) {  // 분이 바뀔 때마다 지금/다음과 지금 선을 새로 그린다
            clock = LocalDateTime.now()
            delay((60 - clock.second) * 1000L + 50)
        }
    }
    val base = remember { LocalDate.now().minusDays(SPAN.toLong()) }
    val today = clock.toLocalDate()
    val todayPage = (today.toEpochDay() - base.toEpochDay()).toInt()
    val pager = rememberPagerState(initialPage = todayPage) { SPAN * 2 + 1 }
    val scope = rememberCoroutineScope()
    val day = base.plusDays(pager.currentPage.toLong())
    val minute = clock.hour * 60 + clock.minute
    var editing by remember { mutableStateOf<Edit?>(null) }
    var acting by remember { mutableStateOf<Pair<LocalDate, Blk>?>(null) }
    fun go(page: Int) = scope.launch {
        if (kotlin.math.abs(page - pager.currentPage) <= 3) pager.animateScrollToPage(page) else pager.scrollToPage(page)
    }
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.padding(16.dp, 8.dp, 16.dp, 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(36.dp).clickable { go(pager.currentPage - 1) }, Alignment.Center) {
                    Icon(Icons.AutoMirrored.Filled.KeyboardArrowLeft, "전날", tint = c(pal.ink))
                }
                T("${day.monthValue}월 ${day.dayOfMonth}일 ${WEEK[day.week()]}요일", 17, pal.ink, 700)
                Box(Modifier.size(36.dp).clickable { go(pager.currentPage + 1) }, Alignment.Center) {
                    Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, "다음날", tint = c(pal.ink))
                }
                if (day != today) Btn(pal, "오늘") { go(todayPage) }
                Spacer(Modifier.weight(1f))
                T("%02d:%02d".format(clock.hour, clock.minute), 15, pal.ink, 700)
            }
            HorizontalPager(pager, Modifier.weight(1f).fillMaxWidth(), beyondViewportPageCount = 1) { page ->
                DayPage(app, pal, base.plusDays(page.toLong()), today, minute, clock,
                    add = { editing = it }, act = { d, b -> acting = d to b })
            }
        }
        Box(Modifier.align(Alignment.BottomEnd).padding(18.dp).size(56.dp).clip(RoundedCornerShape(16.dp)).background(c(pal.accent))
            .clickable {
                val start = if (day == today) (minute + 29) / 30 * 30 else 9 * 60
                editing = Edit(day, null, minOf(start, DAY - 60), minOf(DAY, start + 60))
            }, Alignment.Center) {
            Icon(Icons.Filled.Add, "블록 넣기", tint = c(pal.onAccent))
        }
    }
    editing?.let { EditOnce(app, pal, it) { editing = null } }
    acting?.let { (d, b) -> BlockActions(app, pal, d, b, edit = { editing = it }) { acting = null } }
}

@Composable
fun DayPage(app: AppState, pal: Palette, day: LocalDate, today: LocalDate, minute: Int, clock: LocalDateTime,
            add: (Edit) -> Unit, act: (LocalDate, Blk) -> Unit) {
    val store = app.store
    val (shown, dropped) = remember(app.rev, day, clock) { store.day(day) }
    val colors = remember(app.rev, pal) { colorsOf(store, pal) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp, 6.dp, 16.dp, 90.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (day == today) NowCard(pal, store.nowNext(minute, today), minute, colors)
        if (dropped.isNotEmpty()) T("밀려서 이날 빠진 블록: " + dropped.joinToString { it.title }, 12, pal.red)
        HabitChips(app, pal, day)
        Timeline(app, pal, day, shown, colors, if (day == today) minute else null,
            tapEmpty = { m -> add(Edit(day, null, m, minOf(DAY, m + 60))) }, tapBlock = { act(day, it) })
    }
}

data class Edit(val day: LocalDate, val id: String?, val start: Int, val end: Int, val title: String = "", val cat: String? = null)

@Composable
fun NowCard(pal: Palette, nn: Pair<Blk?, Blk?>, minute: Int, colors: Map<String, String>) {
    val (now, next) = nn
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(c(pal.soft)).padding(14.dp, 10.dp)) {
        T(if (now != null) "지금 · ~${hm(now.end)}" else "지금", 11, pal.sub)
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (now != null) {
                Box(Modifier.size(4.dp, 18.dp).clip(R6).background(c(blockColor(now, colors, pal).let { it.second ?: Theme.mix(it.first, "#000000", .15) })))
                Spacer(Modifier.width(8.dp))
            }
            T(now?.title ?: "비어 있는 시간", 19, pal.onSoft, 700, Modifier.weight(1f), lines = 1)
            if (now != null) T(left(now.end - minute), 12, pal.sub)
        }
        if (now != null) {
            Spacer(Modifier.height(6.dp))
            val part = (minute - now.start).toFloat() / maxOf(1, now.end - now.start)
            Box(Modifier.fillMaxWidth().height(3.dp).clip(R6).background(c(pal.line))) {
                Box(Modifier.fillMaxWidth(part.coerceIn(0f, 1f)).fillMaxHeight().background(c(pal.icon)))
            }
        }
        Spacer(Modifier.height(6.dp))
        T(next?.let { "다음  ${hm(it.start)} ${it.title}" + if (now == null) " (${left(it.start - minute).removeSuffix(" 남음")} 뒤)" else "" }
            ?: "오늘 남은 블록 없음", 13, pal.sub, lines = 1)
    }
}

fun left(m: Int) = if (m >= 60) "${m / 60}시간 ${m % 60}분 남음".replace(" 0분", "") else "${m}분 남음"

/** 루틴 칩: 횟수는 누를 때마다 +1, 체크는 켜고 끄기, 숫자는 적기. 길게 누르면 하나 빼기·비우기.
 *  위에 "오늘 루틴 / 이번 주 루틴" 탭 (PC 왼쪽 판과 같다). 주마다 루틴은 그 주의 합을 보여 준다. */
@OptIn(ExperimentalFoundationApi::class, ExperimentalLayoutApi::class)
@Composable
fun HabitChips(app: AppState, pal: Palette, day: LocalDate) {
    val store = app.store
    var tab by remember { mutableStateOf(store.getString("habit_tab", "day")) }
    val all = remember(app.rev, day) { store.habits(day) }
    val hiddenCount = remember(app.rev, day) { store.habits(day, hidden = true).count { weekly(it) } - all.count { weekly(it) } }
    if (all.isEmpty() && hiddenCount == 0) return
    val week = tab == "week"
    val habits = all.filter { weekly(it) == week }
    var number by remember { mutableStateOf<JSONObject?>(null) }
    var menu by remember { mutableStateOf<JSONObject?>(null) }
    Row(horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.CenterVertically) {
        for ((k, text) in listOf("day" to "오늘 루틴", "week" to "이번 주 루틴")) {
            val on = k == tab
            Column(Modifier.clickable { tab = k; store.set("habit_tab", k) }) {
                T(text, 13, if (on) pal.ink else pal.sub, 700)
                Box(Modifier.padding(top = 3.dp).height(2.dp).width(if (on) 56.dp else 0.dp).background(c(pal.icon)))
            }
        }
        Spacer(Modifier.weight(1f))
        if (week && hiddenCount > 0) T("숨긴 것 다시 보기 ($hiddenCount)", 12, pal.sub, modifier = Modifier.clickable {
            store.habits(day, hidden = true).filter { weekly(it) && it.optString("hide") == store.period(it, day).first.toString() }.forEach { store.hideWeek(it, day, false) }
            app.rev++
        })
    }
    if (habits.isEmpty()) {
        T(if (week) "주마다 루틴이 없어요. 루틴 탭에서 '주마다'로 넣어보세요." else "오늘 할 루틴이 없어요.", 12, pal.sub)
    }
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        for (h in habits) {
            val v = remember(app.rev, day) { store.total(h, day) }
            val done = store.done(h, v)
            val how = h.optString("how", "count")
            val goal = maxOf(1, h.optInt("goal", 1))
            val text = when {
                how == "check" -> (if (done) "✓ " else "") + h.optString("title")
                week && done -> "✓ ${h.optString("title")} 완료"
                else -> "${h.optString("title")} ${"%,d".format(v)}/${"%,d".format(goal)}${h.optString("unit")}"
            }
            Box(Modifier.clip(RoundedCornerShape(20.dp)).background(c(if (done) pal.accent else pal.body))
                .border(1.dp, c(if (done) pal.accent else pal.line), RoundedCornerShape(20.dp))
                .combinedClickable(onLongClick = { menu = h }) {
                    when {
                        how == "number" -> number = h
                        week && how == "check" -> store.addWeek(h, day, if (v > 0) 0 else 1)
                        week -> store.addWeek(h, day, v + 1)
                        how == "check" -> store.setTick(h, day, if (v > 0) 0 else 1)
                        else -> store.setTick(h, day, v + 1)
                    }
                }.padding(12.dp, 7.dp)) { T(text, 13, if (done) pal.onAccent else pal.ink, if (done) 700 else 500) }
        }
    }
    number?.let { h ->
        var text by remember { mutableStateOf(store.tick(h, day).toString()) }
        fun save() { store.setTick(h, day, text.filter { it.isDigit() }.toIntOrNull() ?: 0); number = null }
        Panel(pal, h.optString("title"), { number = null }, buttons = { Btn(pal, "취소") { number = null }; Btn(pal, "저장", true) { save() } }) {
            if (weekly(h)) T("이번 주 합 ${"%,d".format(store.total(h, day))}/${"%,d".format(maxOf(1, h.optInt("goal", 1)))}${h.optString("unit")}", 13, pal.sub)
            Field(pal, text, "이날 ${h.optString("unit")}", number = true, done = { save() }) { text = it }
        }
    }
    menu?.let { h ->
        Panel(pal, h.optString("title"), { menu = null }, buttons = { Btn(pal, "닫기") { menu = null } }) {
            val wide = Modifier.fillMaxWidth()
            if (h.optString("how") == "count") Btn(pal, "하나 빼기", modifier = wide) {
                if (weekly(h)) store.addWeek(h, day, maxOf(0, store.total(h, day) - 1)) else store.setTick(h, day, maxOf(0, store.tick(h, day) - 1))
                menu = null
            }
            Btn(pal, "이날 것 비우기", modifier = wide) { store.setTick(h, day, 0); menu = null }
            if (weekly(h)) {
                Btn(pal, "이번 주 것 비우기", modifier = wide) { store.addWeek(h, day, 0); menu = null }
                if (store.done(h, store.total(h, day))) Btn(pal, "이번 주는 숨기기", modifier = wide) { store.hideWeek(h, day); menu = null }
            }
        }
    }
}

/** 겹치는 블록을 칸으로 나눈다: (블록, 몇 번째 칸, 칸 수) */
fun columns(blocks: List<Blk>): List<Triple<Blk, Int, Int>> {
    val out = mutableListOf<Triple<Blk, Int, Int>>()
    var group = mutableListOf<Pair<Blk, Int>>(); var ends = mutableListOf<Int>(); var groupEnd = -1
    fun flush() { val n = ends.size; group.forEach { (b, i) -> out += Triple(b, i, n) }; group = mutableListOf(); ends = mutableListOf() }
    for (b in blocks.sortedWith(compareBy({ it.start }, { it.end }))) {
        if (b.start >= groupEnd) { flush(); groupEnd = -1 }
        val i = ends.indexOfFirst { it <= b.start }.let { if (it < 0) { ends += b.end; ends.size - 1 } else { ends[it] = b.end; it } }
        group += b to i
        groupEnd = maxOf(groupEnd, b.end)
    }
    flush()
    return out
}

@Composable
fun Timeline(app: AppState, pal: Palette, day: LocalDate, shown: List<Blk>, colors: Map<String, String>, now: Int?,
             tapEmpty: (Int) -> Unit, tapBlock: (Blk) -> Unit) {
    val hours = (app.store.raw("hours") as? JSONArray)?.let { it.optInt(0, 7) to it.optInt(1, 24) } ?: (7 to 24)
    var first = hours.first; var last = hours.second
    shown.forEach { first = minOf(first, it.start / 60); last = maxOf(last, (it.end + 59) / 60) }  // 보이는 시간 밖의 블록도 보이게
    val hourH = 56.dp; val labelW = 44.dp
    val density = LocalDensity.current
    BoxWithConstraints(Modifier.fillMaxWidth().height(hourH * (last - first))) {
        val width = maxWidth - labelW
        Box(Modifier.fillMaxSize().pointerInput(day, first) {
            detectTapGestures { pos ->
                if (pos.x < labelW.toPx()) return@detectTapGestures
                val m = first * 60 + (pos.y / hourH.toPx() * 60).toInt()
                tapEmpty((m / 30 * 30).coerceIn(0, DAY - 30))
            }
        }.drawBehind {
            val h = hourH.toPx()
            for (i in 0..(last - first)) drawLine(c(pal.grid), Offset(labelW.toPx(), i * h), Offset(size.width, i * h), 1.dp.toPx())
        })
        for (i in 0 until (last - first)) {
            T("%02d:00".format(first + i), 11, pal.sub, modifier = Modifier.offset(y = hourH * i - 7.dp).width(labelW - 6.dp), align = TextAlign.End)
        }
        for ((b, i, n) in columns(shown)) {
            val top = hourH * ((b.start - first * 60) / 60f)
            val h = hourH * ((b.end - b.start) / 60f)
            val w = width / n
            val (fill, dash) = blockColor(b, colors, pal)
            val ink = Theme.inkOn(fill, "#2F3A2A")
            Box(Modifier.offset(labelW + w * i + 1.dp, top + 1.dp).size(w - 3.dp, maxOf(h - 2.dp, 14.dp)).clip(R6).background(c(fill))
                .drawBehind {
                    if (dash != null) drawRoundRect(c(dash), cornerRadius = CornerRadius(6.dp.toPx()),
                        style = Stroke(1.5.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(8f, 6f))))
                }.clickable { tapBlock(b) }.padding(6.dp, 3.dp)) {
                Column {
                    T(b.title, 13, ink, 700, lines = 1)
                    if (h > 34.dp) T("${hm(b.start)}~${hm(b.end)}" + when { b.was != null -> " · 밀림"; b.cut -> " · 잘림"; else -> "" },
                        11, Theme.mix(ink, fill, .3), lines = 1)
                }
            }
        }
        if (now != null && now / 60 in first until last) {
            val y = with(density) { (hourH * ((now - first * 60) / 60f)).toPx() }
            Box(Modifier.fillMaxSize().drawBehind {
                drawLine(c(pal.red), Offset(labelW.toPx(), y), Offset(size.width, y), 2.dp.toPx())
                drawCircle(c(pal.red), 4.dp.toPx(), Offset(labelW.toPx(), y))
            })
        }
    }
}

/** 그날만 넣는 블록 만들기·고치기 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun EditOnce(app: AppState, pal: Palette, e: Edit, close: () -> Unit) {
    val store = app.store
    val old = remember(e) { e.id?.let { store.one(it) } }
    var title by remember { mutableStateOf(old?.optString("title") ?: e.title) }
    var start by remember { mutableIntStateOf(old?.optInt("start") ?: e.start) }
    var end by remember { mutableIntStateOf(old?.optInt("end") ?: e.end) }
    var cat by remember { mutableStateOf(old?.let { if (it.isNull("cat")) null else it.optString("cat") } ?: e.cat) }
    var problem by remember { mutableStateOf("") }
    var ask by remember { mutableStateOf<List<Blk>>(emptyList()) }
    var date by remember { mutableStateOf(old?.optString("date")?.let { runCatching { LocalDate.parse(it) }.getOrNull() } ?: e.day) }
    val context = LocalContext.current
    fun save() {
        if (title.isBlank()) { problem = "이름을 적어주세요."; return }
        if (end <= start) { problem = "끝나는 시간이 시작보다 늦어야 해요."; return }
        val data = JSONObject().put("date", date.toString()).put("title", title.trim()).put("cat", cat ?: JSONObject.NULL)
            .put("start", start).put("end", end)
        if (old?.has("from_cal") == true) {  // 캘린더에서 가져온 블록: 분류를 안 고르면 캘린더 색을 그대로
            data.put("from_cal", old.optString("from_cal"))
            if (cat == null && !old.isNull("calcat")) data.put("calcat", old.optInt("calcat"))
        }
        store.put("once", data, e.id)
        val hits = store.overlapped(date, start, end)
        if (hits.isEmpty()) close() else ask = hits
    }
    if (ask.isNotEmpty()) {
        AskOverlap(pal, ask, store.getString("overlap", "push")) { choice ->
            if (choice != null) store.choose(date, ask.mapNotNull { it.block }, choice)
            close()
        }
        return
    }
    Panel(pal, if (e.id == null) "${e.day.monthValue}월 ${e.day.dayOfMonth}일에 블록 넣기" else "블록 고치기", close, buttons = {
        if (e.id != null) Btn(pal, "지우기", danger = true) { store.remove(e.id); close() }
        Spacer(Modifier.weight(1f))
        Btn(pal, "취소") { close() }
        Btn(pal, "저장", true) { save() }
    }) {
        Field(pal, title, "예: 세션, 병원", done = { save() }) { title = it; problem = "" }
        val presets = remember(app.rev) { store.presets() }
        if (presets.isNotEmpty() && e.id == null) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            for (p in presets) Pick(pal, "${p.optString("title")} ${length(p.optInt("minutes"))}", false) {
                title = p.optString("title"); end = minOf(DAY, start + p.optInt("minutes"))
                cat = if (p.isNull("cat")) null else p.optString("cat").ifEmpty { null }
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TimeBtn(pal, start) { val len = end - start; start = it; end = minOf(DAY, it + len) }
            T("~", 15, pal.ink)
            TimeBtn(pal, end, end = true) { end = it }
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {  // 날짜: 다른 날로 옮기기·미루기
            Pick(pal, "${date.monthValue}/${date.dayOfMonth}(${WEEK[date.week()]})", true) {
                DatePickerDialog(context, { _, y, m, dd -> date = LocalDate.of(y, m + 1, dd) }, date.year, date.monthValue - 1, date.dayOfMonth).show()
            }
            Pick(pal, "내일", false) { date = e.day.plusDays(1) }
            Pick(pal, "+1주", false) { date = e.day.plusDays(7) }
        }
        CatChips(app, pal, cat) { cat = it }
        if (problem.isNotEmpty()) T(problem, 13, pal.red)
    }
}

fun length(m: Int) = if (m % 60 == 0) "${m / 60}시간" else if (m > 60) "${m / 60}시간 ${m % 60}분" else "${m}분"

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CatChips(app: AppState, pal: Palette, now: String?, set: (String?) -> Unit) {
    val cats = remember(app.rev) { app.store.cats() }
    val colors = remember(app.rev, pal) { colorsOf(app.store, pal) }
    if (cats.isEmpty()) { T("분류는 설정에서 만들 수 있어요.", 12, pal.sub); return }
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Pick(pal, "분류 없음", now == null) { set(null) }
        for (cat in cats) {
            val id = cat.getString("id"); val on = now == id
            Box(Modifier.clip(R8).background(c(colors[id] ?: pal.soft)).border(if (on) 2.dp else 0.dp, if (on) c(pal.ink) else Color.Transparent, R8)
                .clickable { set(id) }.padding(12.dp, 8.dp)) { T(cat.optString("name"), 13, Theme.inkOn(colors[id] ?: pal.soft), if (on) 700 else 500) }
        }
    }
}

/** 새로 넣은 것이 루틴과 겹칠 때 한 번 묻는다. 고른 것은 그날 한 번만. */
@Composable
fun AskOverlap(pal: Palette, hits: List<Blk>, base: String, done: (String?) -> Unit) {
    Panel(pal, "${hits.joinToString { it.title }}와(과) 겹쳐요", { done(null) }) {
        T("이번 한 번만 바뀌어요. 주간 루틴은 그대로예요.", 13, pal.sub)
        for ((key, name, tip) in listOf(
            Triple("push", "뒤로 밀기", "겹친 루틴을 뒤로 민다 (뒤 일정도 따라 밀림)"),
            Triple("cover", "덮어쓰기", "겹친 시간만 비우고, 다른 일정은 안 밀림"),
            Triple("skip", "오늘은 빼기", "겹친 루틴을 그날만 통째로 뺀다"),
            Triple("keep", "겹쳐 두기", "그대로 나란히 둔다"))) {
            Column(Modifier.fillMaxWidth().clip(R8).background(c(if (key == base) pal.soft else pal.body)).border(1.dp, c(pal.line), R8)
                .clickable { done(key) }.padding(14.dp, 10.dp)) {
                T(name, 15, pal.ink, 700); T(tip, 12, pal.sub)
            }
        }
    }
}

@Composable
fun BlockActions(app: AppState, pal: Palette, day: LocalDate, b: Blk, edit: (Edit) -> Unit, close: () -> Unit) {
    val store = app.store
    val context = LocalContext.current
    var moving by remember { mutableStateOf(false) }
    /** 다른 날로: 그날만 블록은 날짜만 바꾸고, 루틴은 이날을 빼고 그날에 한 번 넣는다 (PC postpone과 같다) */
    fun moveTo(to: LocalDate) {
        if (b.source == "once") {
            val item = store.one(b.id) ?: return
            val data = JSONObject(item.toString()).put("date", to.toString()); data.remove("id"); data.remove("kind")
            store.put("once", data, b.id)
        } else {
            val item = store.one(b.block!!) ?: return
            store.changeDay(day, b.block, "skip")
            store.put("once", JSONObject().put("date", to.toString()).put("title", item.optString("title"))
                .put("cat", if (item.isNull("cat")) JSONObject.NULL else item.optString("cat")).put("start", b.start).put("end", b.end), null)
        }
        close()
    }
    fun pickDay() = DatePickerDialog(context, { _, y, m, dd -> moveTo(LocalDate.of(y, m + 1, dd)) }, day.year, day.monthValue - 1, day.dayOfMonth).show()
    if (moving) {
        var start by remember { mutableIntStateOf(b.start) }
        var end by remember { mutableIntStateOf(b.end) }
        Panel(pal, "이날만 이 시간으로", close, buttons = {
            Btn(pal, "취소") { close() }
            Btn(pal, "저장", true) { if (end > start) { store.changeDay(day, b.block!!, "move", start, end); close() } }
        }) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TimeBtn(pal, start) { val len = end - start; start = it; end = minOf(DAY, it + len) }
                T("~", 15, pal.ink)
                TimeBtn(pal, end, end = true) { end = it }
            }
        }
        return
    }
    Panel(pal, b.title, close, buttons = { Btn(pal, "닫기") { close() } }) {
        T("${hm(b.start)}~${hm(b.end)}" + when { b.was != null -> " · 원래 ${hm(b.was)}에서 밀림"; b.cut -> " · 겹친 시간만 잘림"; else -> "" }, 13, pal.sub)
        val wide = Modifier.fillMaxWidth()
        if (b.source == "once") {
            Btn(pal, "고치기", modifier = wide) { close(); edit(Edit(day, b.id, b.start, b.end)) }
            Btn(pal, "내일로 미루기", modifier = wide) { moveTo(day.plusDays(1)) }
            Btn(pal, "다른 날로 옮기기", modifier = wide) { pickDay() }
            Btn(pal, "지우기", danger = true, modifier = wide) { store.remove(b.id); close() }
        } else {
            Btn(pal, "이날만 시간 바꾸기", modifier = wide) { moving = true }
            Btn(pal, "이날만 빼기", modifier = wide) { store.changeDay(day, b.block!!, "skip"); close() }
            Btn(pal, "내일로 미루기", modifier = wide) { moveTo(day.plusDays(1)) }
            Btn(pal, "다른 날로 옮기기", modifier = wide) { pickDay() }
            if (b.was != null || b.cut) Btn(pal, "이날은 겹쳐 두기 (밀거나 자르지 않기)", modifier = wide) { store.changeDay(day, b.block!!, "keep"); close() }
            Btn(pal, "주간 루틴 고치기", modifier = wide) { close(); app.editRoutine = b.block; app.tab = 1 }
        }
    }
}

// ── 주간 루틴 ──
fun repText(b: JSONObject): String {
    val rep = b.optJSONObject("rep")
    val text = when {
        rep == null -> "매일"
        rep.optString("kind") == "days" -> "${rep.optInt("n", 1)}일마다"
        else -> {
            val d = rep.optJSONArray("days")?.let { a -> (0 until a.length()).map { a.getInt(it) }.sorted() } ?: (0..6).toList()
            val days = when (d) { (0..6).toList() -> "매일"; (0..4).toList() -> "평일"; listOf(5, 6) -> "주말"; else -> d.joinToString("") { WEEK[it] } }
            if (rep.optInt("every", 1) == 2) "격주 $days" else days
        }
    }
    val from = b.optString("from"); val to = b.optString("to")
    return text + if (from.isNotEmpty() || to.isNotEmpty()) " · ${from.ifEmpty { "처음" }}~${to.ifEmpty { "계속" }}" else ""
}

@Composable
fun RoutinesScreen(app: AppState, pal: Palette) {
    val store = app.store
    val blocks = remember(app.rev) { store.all("block").sortedWith(compareBy({ it.optInt("start") }, { it.optString("title") })) }
    val colors = remember(app.rev, pal) { colorsOf(store, pal) }
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp, 14.dp, 16.dp, 90.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            T("주간 루틴", 20, pal.ink, 700)
            T("요일마다 되풀이하는 블록이에요. 누르면 고쳐요.", 13, pal.sub)
            if (blocks.isEmpty()) T("아직 없어요. + 를 눌러 수업, 공부 같은 걸 넣어보세요.", 14, pal.sub, modifier = Modifier.padding(top = 20.dp))
            for (b in blocks) {
                val color = colors[if (b.isNull("cat")) null else b.optString("cat")] ?: pal.soft
                Row(Modifier.fillMaxWidth().clip(R8).background(c(pal.body)).border(1.dp, c(pal.line), R8).clickable { app.editRoutine = b.getString("id") }
                    .padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(6.dp, 34.dp).clip(R6).background(c(color)))
                    Spacer(Modifier.width(10.dp))
                    Column(Modifier.weight(1f)) {
                        T(b.optString("title"), 15, pal.ink, 700, lines = 1)
                        T(repText(b), 12, pal.sub, lines = 1)
                    }
                    T("${hm(b.optInt("start"))}~${hm(b.optInt("end"))}", 13, pal.ink)
                }
            }
        }
        Box(Modifier.align(Alignment.BottomEnd).padding(18.dp).size(56.dp).clip(RoundedCornerShape(16.dp)).background(c(pal.accent))
            .clickable { app.editRoutine = "" }, Alignment.Center) { Icon(Icons.Filled.Add, "루틴 넣기", tint = c(pal.onAccent)) }
    }
    app.editRoutine?.let { id -> RoutineEditor(app, pal, id.ifEmpty { null }) { app.editRoutine = null } }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun RoutineEditor(app: AppState, pal: Palette, id: String?, close: () -> Unit) {
    val store = app.store
    val context = LocalContext.current
    val old = remember(id) { id?.let { store.one(it) } }
    val rep = old?.optJSONObject("rep")
    var title by remember { mutableStateOf(old?.optString("title") ?: "") }
    var start by remember { mutableIntStateOf(old?.optInt("start") ?: 9 * 60) }
    var end by remember { mutableIntStateOf(old?.optInt("end") ?: 10 * 60) }
    var cat by remember { mutableStateOf(old?.let { if (it.isNull("cat")) null else it.optString("cat").ifEmpty { null } }) }
    var kind by remember { mutableIntStateOf(when { rep?.optString("kind") == "days" -> 2; rep?.optInt("every", 1) == 2 -> 1; else -> 0 }) }
    var days by remember { mutableStateOf(rep?.optJSONArray("days")?.let { a -> (0 until a.length()).map { a.getInt(it) }.toSet() } ?: setOf(LocalDate.now().week())) }
    var n by remember { mutableIntStateOf(rep?.optInt("n", 2) ?: 2) }
    var from by remember { mutableStateOf(old?.optString("from") ?: "") }
    var to by remember { mutableStateOf(old?.optString("to") ?: "") }
    var how by remember { mutableStateOf(old?.optString("overlap")?.ifEmpty { null } ?: if (old?.optBoolean("push") == true) "push" else "ask") }
    var problem by remember { mutableStateOf("") }
    fun save() {
        if (title.isBlank()) { problem = "이름을 적어주세요."; return }
        if (end <= start) { problem = "끝나는 시간이 시작보다 늦어야 해요."; return }
        if (kind < 2 && days.isEmpty()) { problem = "요일을 하나 이상 골라주세요."; return }
        val anchor = rep?.optString("anchor")?.ifEmpty { null } ?: LocalDate.now().toString()
        val r = if (kind == 2) JSONObject().put("kind", "days").put("n", n).put("anchor", anchor)
        else JSONObject().put("kind", "week").put("days", JSONArray(days.sorted())).put("every", if (kind == 1) 2 else 1).put("anchor", anchor)
        store.put("block", JSONObject().put("title", title.trim()).put("cat", cat ?: JSONObject.NULL).put("start", start).put("end", end)
            .put("rep", r).put("overlap", how).put("push", how == "push").put("from", from).put("to", to), id)
        close()
    }
    fun date(now: String, set: (String) -> Unit) {
        val d = runCatching { LocalDate.parse(now) }.getOrDefault(LocalDate.now())
        DatePickerDialog(context, { _, y, m, dd -> set(LocalDate.of(y, m + 1, dd).toString()) }, d.year, d.monthValue - 1, d.dayOfMonth).show()
    }
    Panel(pal, if (id == null) "주간 루틴 넣기" else "주간 루틴 고치기", close, buttons = {
        if (id != null) Btn(pal, "지우기", danger = true) { store.remove(id); close() }
        Spacer(Modifier.weight(1f))
        Btn(pal, "취소") { close() }
        Btn(pal, "저장", true) { save() }
    }) {
        Field(pal, title, "예: 수업, 공부") { title = it; problem = "" }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TimeBtn(pal, start) { val len = end - start; start = it; end = minOf(DAY, it + len) }
            T("~", 15, pal.ink)
            TimeBtn(pal, end, end = true) { end = it }
        }
        CatChips(app, pal, cat) { cat = it }
        T("반복", 13, pal.ink, 700)
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf("요일마다", "격주", "N일마다").forEachIndexed { i, s -> Pick(pal, s, kind == i) { kind = i } }
        }
        if (kind < 2) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                for (d in 0..6) Pick(pal, WEEK[d], d in days) { days = if (d in days) days - d else days + d }
                Pick(pal, "평일", days == (0..4).toSet()) { days = (0..4).toSet() }
                Pick(pal, "매일", days == (0..6).toSet()) { days = (0..6).toSet() }
            }
        } else Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Btn(pal, "−") { n = maxOf(2, n - 1) }; T("${n}일마다", 15, pal.ink, 700); Btn(pal, "+") { n = minOf(30, n + 1) }
        }
        T("기간 (학기·방학만 할 때)", 13, pal.ink, 700)
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Pick(pal, from.ifEmpty { "처음부터" }, from.isNotEmpty()) { date(from) { from = it } }
            T("~", 14, pal.ink)
            Pick(pal, to.ifEmpty { "계속" }, to.isNotEmpty()) { date(to) { to = it } }
            if (from.isNotEmpty() || to.isNotEmpty()) Btn(pal, "기간 없애기") { from = ""; to = "" }
        }
        T("다른 일정이 끼면", 13, pal.ink, 700)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            for ((k, s) in listOf("ask" to "물어보기", "push" to "묻지 않고 밀기", "cover" to "묻지 않고 덮어쓰기")) Pick(pal, s, how == k) { how = k }
        }
        if (problem.isNotEmpty()) T(problem, 13, pal.red)
    }
}

// ── 루틴 (물 마시기 같은 작은 습관) ──
@Composable
fun HabitsScreen(app: AppState, pal: Palette) {
    val store = app.store
    val today = LocalDate.now()
    val habits = remember(app.rev) { store.habits() }
    var editing by remember { mutableStateOf<String?>(null) }
    val monday = today.minusDays(today.week().toLong())
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp, 14.dp, 16.dp, 90.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            T("루틴", 20, pal.ink, 700)
            T("물 마시기처럼 매일, 운동 주 3번처럼 주마다 하는 작은 것들. 오늘 화면에서 눌러 채워요.", 13, pal.sub)
            if (habits.isEmpty()) T("아직 없어요. + 를 눌러 넣어보세요.", 14, pal.sub, modifier = Modifier.padding(top = 20.dp))
            for (h in habits) {
                val goal = maxOf(1, h.optInt("goal", 1)); val how = h.optString("how", "count")
                Column(Modifier.fillMaxWidth().clip(R8).border(1.dp, c(pal.line), R8).clickable { editing = h.getString("id") }.padding(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        T(h.optString("title"), 15, pal.ink, 700, Modifier.weight(1f), lines = 1)
                        val per = if (weekly(h)) "주" else "하루"
                        T(when (how) { "check" -> if (weekly(h)) "주에 한 번" else "한 번 체크"; "number" -> "$per 목표 ${"%,d".format(goal)}${h.optString("unit")}"; else -> "$per ${goal}${h.optString("unit")}" } +
                            if (weekly(h)) " · ${WEEK[h.optInt("start", 0)]}부터 · 이번 주 ${"%,d".format(store.total(h, today))}" else "", 12, pal.sub)
                    }
                    Spacer(Modifier.height(8.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {  // 이번 주
                        for (d in 0..6) {
                            val date = monday.plusDays(d.toLong())
                            val v = remember(app.rev) { store.tick(h, date) }
                            val on = weekly(h) || (h.optJSONArray("days")?.let { a -> (0 until a.length()).any { a.getInt(it) == d } } ?: true)
                            val done = if (weekly(h)) v > 0 else store.done(h, v)
                            Column(Modifier.weight(1f).clip(R6).background(c(when { !on || date > today -> pal.body; done -> pal.accent; v > 0 -> pal.soft; else -> pal.body }))
                                .border(1.dp, c(if (date == today) pal.icon else pal.grid), R6).padding(vertical = 4.dp),
                                horizontalAlignment = Alignment.CenterHorizontally) {
                                T(WEEK[d], 11, pal.sub)
                                T(if (!on) "·" else if (date > today) "" else if (how == "check" || weekly(h)) (if (done) "✓" else "") else "$v", 12,
                                    if (done) pal.onAccent else pal.ink, 700)
                            }
                        }
                    }
                }
            }
        }
        Box(Modifier.align(Alignment.BottomEnd).padding(18.dp).size(56.dp).clip(RoundedCornerShape(16.dp)).background(c(pal.accent))
            .clickable { editing = "" }, Alignment.Center) { Icon(Icons.Filled.Add, "루틴 넣기", tint = c(pal.onAccent)) }
    }
    editing?.let { HabitEditor(app, pal, it.ifEmpty { null }) { editing = null } }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun HabitEditor(app: AppState, pal: Palette, id: String?, close: () -> Unit) {
    val store = app.store
    val old = remember(id) { id?.let { store.one(it) } }
    var title by remember { mutableStateOf(old?.optString("title") ?: "") }
    var how by remember { mutableStateOf(old?.optString("how")?.ifEmpty { null } ?: "count") }
    var goal by remember { mutableStateOf((old?.optInt("goal", 8) ?: 8).toString()) }
    var unit by remember { mutableStateOf(old?.optString("unit") ?: "잔") }
    var days by remember { mutableStateOf(old?.optJSONArray("days")?.let { a -> (0 until a.length()).map { a.getInt(it) }.toSet() } ?: (0..6).toSet()) }
    var per by remember { mutableStateOf(if (old != null && weekly(old)) "week" else "day") }
    var start by remember { mutableIntStateOf(old?.optInt("start", 0) ?: 0) }
    fun save() {
        if (title.isBlank()) return
        val data = JSONObject(old?.toString() ?: "{}").put("title", title.trim()).put("how", how)
            .put("goal", if (how == "check") 1 else maxOf(1, goal.filter { it.isDigit() }.toIntOrNull() ?: 1))
            .put("unit", if (how == "check") "" else unit.trim()).put("days", JSONArray(days.sorted().ifEmpty { (0..6).toList() }))
            .put("order", old?.optInt("order") ?: store.habits().size).put("per", per).put("start", start)
        store.put("habit", data, id)
        close()
    }
    Panel(pal, if (id == null) "루틴 추가" else "루틴 고치기", close, buttons = {
        if (id != null) Btn(pal, "지우기", danger = true) { store.remove(id); close() }
        Spacer(Modifier.weight(1f))
        Btn(pal, "취소") { close() }
        Btn(pal, if (id == null) "추가" else "저장", true) { save() }
    }) {
        Field(pal, title, "예: 물 마시기, 영양제, 걷기", done = { save() }) { title = it }
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            for ((k, s, g, u) in listOf(listOf("count", "횟수", "8", "잔"), listOf("check", "한 번 체크", "1", ""), listOf("number", "숫자 목표", "1000", "보")))
                Pick(pal, s, how == k) { if (how != k) { how = k; goal = g; unit = u } }
        }
        if (how != "check") Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            T("목표", 14, pal.ink)
            Field(pal, goal, "8", number = true, modifier = Modifier.width(110.dp)) { goal = it }
            Field(pal, unit, "잔, 보", modifier = Modifier.width(90.dp)) { unit = it }
        }
        T("주기", 13, pal.ink, 700)
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Pick(pal, "매일", per == "day") { per = "day" }
            Pick(pal, "주마다", per == "week") { per = "week" }
        }
        if (per == "day") {
            T("요일", 13, pal.ink, 700)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                for (d in 0..6) Pick(pal, WEEK[d], d in days) { days = if (d in days) days - d else days + d }
            }
        } else {
            T("한 주 시작 요일 · ${WEEK[start]}~${WEEK[(start + 6) % 7]} 동안 목표를 채워요", 13, pal.ink, 700)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                for (d in 0..6) Pick(pal, WEEK[d], d == start) { start = d }
            }
        }
    }
}

// ── 설정 ──
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun SettingsScreen(app: AppState, pal: Palette) {
    val store = app.store
    val scope = rememberCoroutineScope()
    var link by remember { mutableStateOf(false) }
    var importing by remember { mutableStateOf(false) }
    var catEdit by remember { mutableStateOf<String?>(null) }
    var presetEdit by remember { mutableStateOf<String?>(null) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp, 14.dp, 16.dp, 30.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        T("설정", 20, pal.ink, 700)

        @Suppress("UNUSED_VARIABLE") val look = app.lookRev  // 고른 칸이 바로 켜지게 (색이 그대로여도 다시 그린다)
        T("화면 색", 15, pal.ink, 700)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val now = store.getString("theme", "broccoli")
            for ((key, p) in Theme.PRESETS) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.clickable { app.setLook("theme", key) }) {
                    Row(Modifier.size(52.dp, 30.dp).clip(R6).border(if (key == now) 2.dp else 1.dp, c(if (key == now) pal.ink else pal.line), R6)) {
                        Box(Modifier.weight(1f).fillMaxHeight().background(c(p[1]))); Box(Modifier.weight(1f).fillMaxHeight().background(c(p[2])))
                    }
                    T(p[0], 11, pal.sub)
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            val now = store.getString("bright", "system")
            for ((k, s) in listOf("system" to "폰 설정 따라", "light" to "밝게", "dark" to "어둡게")) Pick(pal, s, now == k) { app.setLook("bright", k) }
        }

        Divider(pal)
        T("분류", 15, pal.ink, 700)
        val cats = remember(app.rev) { store.cats() }
        val colors = remember(app.rev, pal) { colorsOf(store, pal) }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            for (cat in cats) Box(Modifier.clip(R8).background(c(colors[cat.getString("id")] ?: pal.soft)).clickable { catEdit = cat.getString("id") }
                .padding(12.dp, 8.dp)) { T(cat.optString("name"), 13, Theme.inkOn(colors[cat.getString("id")] ?: pal.soft)) }
            Pick(pal, "+ 새 분류", false) { catEdit = "" }
        }
        T("블록 색은 분류를 따라가요. PC와 같이 쓰여요.", 12, pal.sub)

        T("자주 쓰는 블록", 15, pal.ink, 700)
        val presets = remember(app.rev) { store.presets() }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            for (p in presets) Pick(pal, "${p.optString("title")} ${length(p.optInt("minutes"))}", false) { presetEdit = p.getString("id") }
            Pick(pal, "+ 새로", false) { presetEdit = "" }
        }
        T("블록을 넣을 때 눌러서 이름과 길이를 바로 채워요.", 12, pal.sub)

        T("루틴과 겹치면 기본으로", 15, pal.ink, 700)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            val now = store.getString("overlap", "push")
            for ((k, s) in listOf("push" to "뒤로 밀기", "cover" to "덮어쓰기", "skip" to "그날은 빼기", "keep" to "겹쳐 두기"))
                Pick(pal, s, now == k) { store.set("overlap", k); app.rev++ }
        }

        Divider(pal)
        NoteSettings(app, pal)

        Divider(pal)
        T("연동", 15, pal.ink, 700)
        T(app.error ?: if (app.client != null) (app.last?.format(DateTimeFormatter.ofPattern("HH:mm"))?.let { "$it 동기화됨" } ?: "연결 중") else "아직 연동하지 않았어요.",
            13, if (app.error != null) pal.red else pal.sub)
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Btn(pal, "연동 설정") { link = true }
            if (app.client != null) Btn(pal, "지금 동기화") { scope.launch { app.runSync() } }
        }
        T("캘린더에서 가져오기", 15, pal.ink, 700)
        T("누를 때만 토마토 캘린더에서 시간이 있는 일정을 골라 가져와요. 가져온 건 여기서 고치거나 지워도 다시 가져오지 않아요.", 12, pal.sub)
        Btn(pal, "지금 가져오기") { importing = true }

        Divider(pal)
        T("위젯 바탕", 15, pal.ink, 700)
        var alpha by remember { mutableFloatStateOf(store.getInt("widget_alpha", 100).toFloat()) }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Slider(alpha, { alpha = it }, Modifier.weight(1f), valueRange = 0f..100f, steps = 19,
                onValueChangeFinished = { app.setLook("widget_alpha", alpha.toInt()) },
                colors = SliderDefaults.colors(thumbColor = c(pal.icon), activeTrackColor = c(pal.accent), inactiveTrackColor = c(pal.line),
                    activeTickColor = Color.Transparent, inactiveTickColor = Color.Transparent))
            Spacer(Modifier.width(10.dp))
            T("진하기 ${alpha.toInt()}%", 13, pal.ink, modifier = Modifier.width(84.dp))
        }
        val habits = remember(app.rev) { store.habits() }
        if (habits.isNotEmpty()) {
            T("위젯에 나올 루틴", 13, pal.ink, 700)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                val now = widgetHabit(store, LocalDate.now())?.getString("id")
                for (h in habits) Pick(pal, h.optString("title"), now == h.getString("id")) { app.setLook("widget_habit", h.getString("id")) }
            }
        }

        Divider(pal)
        T(About.TITLE, 15, pal.ink, 700)
        T(About.STORY, 13, pal.sub)
        T(About.BUGS, 13, pal.sub)
        SelectionContainer { T(About.CONTACT, 14, pal.ink, 700) }
    }
    if (link) LinkDialog(app, pal) { link = false }
    if (importing) CalImport(app, pal) { importing = false }
    catEdit?.let { CatEditor(app, pal, it.ifEmpty { null }) { catEdit = null } }
    presetEdit?.let { PresetEditor(app, pal, it.ifEmpty { null }) { presetEdit = null } }
}

@Composable
fun OnOff(pal: Palette, text: String, on: Boolean, sub: String = "", set: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().clickable { set(!on) }.padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) { T(text, 14, pal.ink); if (sub.isNotEmpty()) T(sub, 12, pal.sub) }
        Box(Modifier.size(44.dp, 26.dp).clip(RoundedCornerShape(13.dp)).background(c(if (on) pal.accent else pal.line)).padding(3.dp),
            if (on) Alignment.CenterEnd else Alignment.CenterStart) {
            Box(Modifier.size(20.dp).clip(RoundedCornerShape(10.dp)).background(c(if (on) pal.icon else pal.body)))
        }
    }
}

/** 설정 → 알림 (PC와 같은 이름의 설정, 이 폰에만 저장) */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NoteSettings(app: AppState, pal: Palette) {
    val store = app.store
    var rev by remember { mutableIntStateOf(0) }
    fun set(k: String, v: Any?) { store.set(k, v); rev++; app.widgets() }
    key(rev) {
        T("알림", 15, pal.ink, 700)
        val on = store.getBool("note_on", true)
        OnOff(pal, "알림 켜기", on, "블록 시작·다음 블록·못 채운 루틴을 알려줘요") { set("note_on", it) }
        if (on) {
            OnOff(pal, "블록 시작 알림", store.getBool("note_start", true)) { set("note_start", it) }
            if (store.getBool("note_start", true)) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                val now = store.getInt("note_before", 5)
                for ((m, s) in listOf(0 to "시작할 때", 5 to "5분 전", 10 to "10분 전", 15 to "15분 전")) Pick(pal, s, now == m) { set("note_before", m) }
            }
            OnOff(pal, "다음 블록 미리 알림", store.getBool("note_next", true), "지금 블록이 끝나기 5분 전에") { set("note_next", it) }
            OnOff(pal, "루틴 알림", store.getBool("note_habit", true), "정한 시각까지 못 채운 루틴만") { set("note_habit", it) }
            if (store.getBool("note_habit", true)) Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                T("알림 시각", 14, pal.ink)
                TimeBtn(pal, parseHm(store.getString("note_habit_time", "21:00")) ?: (21 * 60)) { set("note_habit_time", hm(minOf(it, DAY - 1))) }
            }
            val off = Notes.off(store)
            if (off.isNotEmpty()) {
                val names = store.all("block").associate { it.getString("id") to it.optString("title") } + store.habits().associate { it.getString("id") to it.optString("title") }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    T("알림 끈 것: " + off.joinToString { names[it] ?: "지운 것" }, 13, pal.sub, modifier = Modifier.weight(1f))
                    Btn(pal, "다시 켜기") { set("note_off", JSONArray()) }
                }
            }
            if (store.getString("note_mute", "") == LocalDate.now().toString()) Row(verticalAlignment = Alignment.CenterVertically) {
                T("오늘은 알림 그만", 13, pal.sub, modifier = Modifier.weight(1f))
                Btn(pal, "다시 켜기") { set("note_mute", null) }
            }
        }
    }
}

@Composable
fun Divider(pal: Palette) = Box(Modifier.fillMaxWidth().padding(vertical = 4.dp).height(1.dp).background(c(pal.line)))

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CatEditor(app: AppState, pal: Palette, id: String?, close: () -> Unit) {
    val store = app.store
    val old = remember(id) { id?.let { store.one(it) } }
    var name by remember { mutableStateOf(old?.optString("name") ?: "") }
    var color by remember { mutableStateOf(old?.optString("color") ?: "") }
    fun save() {
        if (name.isBlank()) return
        store.put("cat", JSONObject(old?.toString() ?: "{}").put("name", name.trim()).put("color", color)
            .put("order", old?.optInt("order") ?: store.cats().size), id)
        close()
    }
    Panel(pal, if (id == null) "새 분류" else "분류 고치기", close, buttons = {
        if (id != null) Btn(pal, "지우기", danger = true) { store.remove(id); close() }
        Spacer(Modifier.weight(1f)); Btn(pal, "취소") { close() }; Btn(pal, "저장", true) { save() }
    }) {
        Field(pal, name, "예: 공부, 운동", done = { save() }) { name = it }
        T("색", 13, pal.ink, 700)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            for (cc in Theme.CAT_COLORS) Box(Modifier.size(36.dp).clip(R6).background(c(cc))
                .border(if (color == cc) 2.dp else 1.dp, c(if (color == cc) pal.ink else pal.line), R6).clickable { color = cc })
        }
    }
}

@Composable
fun PresetEditor(app: AppState, pal: Palette, id: String?, close: () -> Unit) {
    val store = app.store
    val old = remember(id) { id?.let { store.one(it) } }
    var title by remember { mutableStateOf(old?.optString("title") ?: "") }
    var minutes by remember { mutableIntStateOf(old?.optInt("minutes", 60) ?: 60) }
    var cat by remember { mutableStateOf(old?.let { if (it.isNull("cat")) null else it.optString("cat").ifEmpty { null } }) }
    fun save() {
        if (title.isBlank()) return
        store.put("preset", JSONObject().put("title", title.trim()).put("minutes", minutes).put("cat", cat ?: JSONObject.NULL)
            .put("order", old?.optInt("order") ?: store.presets().size), id)
        close()
    }
    Panel(pal, "자주 쓰는 블록", close, buttons = {
        if (id != null) Btn(pal, "지우기", danger = true) { store.remove(id); close() }
        Spacer(Modifier.weight(1f)); Btn(pal, "취소") { close() }; Btn(pal, "저장", true) { save() }
    }) {
        Field(pal, title, "예: 세션", done = { save() }) { title = it }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Btn(pal, "−30분") { minutes = maxOf(10, minutes - 30) }
            T(length(minutes), 15, pal.ink, 700)
            Btn(pal, "+30분") { minutes = minOf(600, minutes + 30) }
        }
        CatChips(app, pal, cat) { cat = it }
    }
}

@Composable
fun LinkDialog(app: AppState, pal: Palette, close: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var message by remember { mutableStateOf<String?>(null) }
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        try {
            val text = context.contentResolver.openInputStream(uri)!!.use { it.readBytes().toString(Charsets.UTF_8) }
            app.useKey(text)
            message = "연결하는 중입니다..."
            scope.launch {
                app.runSync()
                message = if (app.error == null) "연동됐습니다." else app.error
            }
        } catch (e: SyncError) {
            message = e.message
        } catch (e: Exception) {
            app.log(e); message = "파일을 읽지 못했습니다."
        }
    }
    val on = app.client != null
    Panel(pal, "연동", close, buttons = {
        if (on) Btn(pal, "연동 끊기") { app.cut(); message = null }
        Btn(pal, "키 파일 고르기", true) { pick.launch(arrayOf("application/json", "application/octet-stream", "text/plain", "*/*")) }
        Btn(pal, "닫기") { close() }
    }) {
        T(message ?: app.error ?: if (on) "연동되어 있습니다." else "아직 연동하지 않았습니다.", 15, pal.ink, 700)
        T("PC 브로콜리(또는 토마토 캘린더)에서 쓴 것과 같은 Firebase 키 파일(.json)을 골라주세요. 고른 뒤에는 폰에 받아둔 파일을 지워도 됩니다.", 13, pal.sub)
    }
}

/** 토마토 캘린더에서 골라서 가져오기. 열 때 캘린더 일정을 새로 받는다. */
@Composable
fun CalImport(app: AppState, pal: Palette, close: () -> Unit) {
    val store = app.store
    var range by remember { mutableIntStateOf(0) }
    var loading by remember { mutableStateOf(app.client != null) }
    LaunchedEffect(Unit) { if (app.client != null) { app.runSync(calendar = true); loading = false } }
    val today = LocalDate.now(); val monday = today.minusDays(today.week().toLong())
    val (first, last) = listOf(today to monday.plusDays(6), monday.plusDays(7) to monday.plusDays(13), today to today.plusDays(27))[range]
    val events = remember(loading, range, app.rev) { store.calendarEvents(first, last) }
    val names = remember(app.rev, loading) { store.calNames() }
    var off by remember { mutableStateOf(setOf<String>()) }
    var times by remember { mutableStateOf(mapOf<String, Int>()) }  // 시간 없는 일정에 고른 시작 시각
    val context = LocalContext.current
    val picked = events.filter { !it.seen && it.cal !in off && (it.start != null || it.cal in times) }.map { e ->
        if (e.start != null) e else times.getValue(e.cal).let { s -> e.copy(start = s, end = minOf(DAY, s + e.length)) }
    }
    Panel(pal, "캘린더에서 가져오기", close, buttons = {
        Btn(pal, "취소") { close() }
        Btn(pal, "가져오기 ${picked.size}", true) { if (picked.isNotEmpty()) { store.importCalendar(picked); close() } }
    }) {
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf("이번 주", "다음 주", "앞으로 4주").forEachIndexed { i, s -> Pick(pal, s, range == i) { range = i } }
        }
        when {
            loading -> T("캘린더 일정을 받는 중이에요.", 13, pal.sub)
            app.client == null -> T("연동하지 않아서 받은 캘린더 일정이 없어요. 설정 → 연동에서 캘린더와 같은 키를 골라주세요.", 13, pal.sub)
            events.isEmpty() -> T("이 기간에는 가져올 일정이 없어요.", 13, pal.sub)
            events.any { !it.seen && it.start == null } -> T("시간이 없는 일정은 시작 시각을 고르면 같이 가져와요.", 13, pal.sub)
        }
        for (e in events) {
            val d = LocalDate.parse(e.date)
            val chosen = e.start ?: times[e.cal]
            val on = !e.seen && e.cal !in off && chosen != null
            val pickTime = {
                TimePickerDialog(context, { _, h, m -> times = times + (e.cal to (h * 60 + (m + 2) / 5 * 5).coerceAtMost(DAY - 5)); off = off - e.cal },
                    (chosen ?: 540) / 60, (chosen ?: 540) % 60, true).show()
            }
            Row(Modifier.fillMaxWidth().clip(R8).border(1.dp, c(pal.line), R8).clickable(enabled = !e.seen) {
                    if (chosen == null) pickTime() else off = if (e.cal in off) off - e.cal else off + e.cal }
                .padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(18.dp).clip(RoundedCornerShape(4.dp)).background(c(if (on) pal.icon else pal.body))
                    .border(1.dp, c(if (e.seen) pal.grid else pal.icon), RoundedCornerShape(4.dp)), Alignment.Center) { if (on) T("✓", 11, "#FFFFFF", 700) }
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    T("${d.monthValue}/${d.dayOfMonth}(${WEEK[d.week()]}) ${e.start?.let { hm(it) } ?: "시간 없음"}  ${e.title}", 14, if (e.seen) pal.sub else pal.ink, 700, lines = 1)
                    T((names.getOrNull(e.calcat) ?: "미분류") + if (e.seen) " · 가져옴" else "", 12, pal.sub)
                }
                if (e.start == null && !e.seen) {
                    Box(Modifier.padding(end = 8.dp).clip(R8).border(1.dp, c(if (chosen != null) pal.icon else pal.line), R8).clickable { pickTime() }
                        .padding(10.dp, 6.dp)) { T(chosen?.let { hm(it) } ?: "시작 시각", 13, if (chosen != null) pal.ink else pal.sub, 700) }
                }
                Box(Modifier.size(10.dp).clip(RoundedCornerShape(5.dp)).background(c(Theme.calColor(e.calcat, pal.dark))))
            }
        }
    }
}

object About {
    val VERSION: String = BuildConfig.VERSION_NAME
    val TITLE = "브로콜리 스케줄러 $VERSION"
    const val STORY = "만든 사람 @mysunshinedying\n아이콘 Phosphor Icons (MIT)\n개발은 Python으로 Claude를 통하여 바이브코딩으로 만들었습니다.\n유지보수는 정기적으로 이루어질 예정입니다."
    const val BUGS = "버그를 발견하면 아래 주소로 메일을 보내주세요. 쓰는 버전과 언제, 무엇을 하다가 생겼는지, 화면 캡처를 함께 보내주시면 큰 도움이 됩니다."
    const val CONTACT = "bizecommission@gmail.com"
}
