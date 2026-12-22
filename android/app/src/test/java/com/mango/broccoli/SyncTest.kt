package com.mango.broccoli

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.time.LocalDate

/** 가짜 Firestore(/tmp/bfake.json)로 PC(Python)와 주고받는다. PC 쪽은 /home/claude/broc_peer.py가 맡는다. */
class SyncTest {
    @Test fun syncWithPc() {
        val info = File("/tmp/bfake.json")
        assumeTrue(info.exists())
        val fake = JSONObject(info.readText())
        val folder = File("/tmp/kt-bsync").apply { deleteRecursively(); mkdirs() }
        val s = testStore(folder)
        val c = Sync.Client(Sync.readKey(fake.getJSONObject("key").toString()), fake.getString("url"))
        fun go() { val (r, sent, cur) = Sync.exchange(c, s.dirtyRows(), s.cursor("sync_cursor")); s.applySync(r, sent, cur) }
        go()
        assertEquals(listOf("PC 수업"), s.all("block").map { it.getString("title") })
        val day = LocalDate.parse("2026-12-23")
        s.put("once", JSONObject().put("date", "2026-12-23").put("title", "폰 약속").put("start", 600).put("end", 660).put("cat", JSONObject.NULL))
        s.setTick(s.habits().first(), day, 5)
        s.put("block", JSONObject().put("title", "폰 운동").put("start", 1140).put("end", 1200)
            .put("rep", JSONObject().put("kind", "week").put("days", JSONArray(listOf(2))).put("every", 1).put("anchor", "2026-12-21")))
        go()
        assertEquals(0, s.dirtyRows().size)
        go()
        assertEquals(0, s.dirtyRows().size)
        File("/tmp/bstep.done").writeText("ok")
    }

    @Test fun badKey() {
        assertEquals(true, runCatching { Sync.readKey("""{"type":"user"}""") }.exceptionOrNull() is SyncError)
    }
}
