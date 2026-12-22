package com.mango.broccoli

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.time.LocalDate

/** PC(Python)가 만든 저장소 파일을 그대로 열어서, 하루 계산 결과가 PC와 같은지 본다. 기준 자료: /home/claude/broc_ref.py */
class CompatTest {
    @Test fun sameDayAsPc() {
        val ref = File("/tmp/bref/day.json")
        assumeTrue(ref.exists())
        val want = JSONObject(ref.readText())
        val s = testStore(File("/tmp/bref"))
        for (key in want.keys()) {
            if (!key.startsWith("2")) continue
            val (shown, dropped) = s.day(LocalDate.parse(key))
            val w = want.getJSONObject(key)
            val ws = w.getJSONArray("shown")
            val got = shown.map { listOf(it.id, it.title, it.start, it.end, it.was, it.cut).toString() }
            val exp = (0 until ws.length()).map { i -> ws.getJSONArray(i).let { a ->
                listOf(a.getString(0), a.getString(1), a.getInt(2), a.getInt(3), if (a.isNull(4)) null else a.getInt(4), a.getBoolean(5)).toString() } }
            assertEquals(key, exp, got)
            val wd = w.getJSONArray("dropped")
            assertEquals(key, (0 until wd.length()).map { wd.getString(it) }, dropped.map { it.title })
        }
        val ov = want.getJSONArray("overlap")
        assertEquals((0 until ov.length()).map { ov.getString(it) }, s.overlapped(LocalDate.parse("2026-12-22"), 540, 700).map { it.title })
        val h = s.habits().first()
        assertEquals(want.getInt("tick"), s.tick(h, LocalDate.parse("2026-12-23")))
    }
}

/** 알림 시각·종류가 PC(notes.py)와 같은지 */
class NotesCompatTest {
    @Test fun sameNotesAsPc() {
        val ref = File("/tmp/bref/notes.json")
        assumeTrue(ref.exists())
        val want = JSONObject(ref.readText())
        val s = testStore(File("/tmp/bref"))
        for (key in want.keys()) {
            val a = want.getJSONArray(key)
            val exp = (0 until a.length()).map { a.getJSONArray(it).let { r -> "${r.getInt(0)} ${r.getString(1)} ${r.getString(2)}" } }
            val got = Notes.triggers(s, LocalDate.parse(key)).map { "${it.at} ${it.key} ${it.kind}" }
            assertEquals(key, exp, got)
        }
    }
}
