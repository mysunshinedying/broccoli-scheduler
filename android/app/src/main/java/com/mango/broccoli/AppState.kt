package com.mango.broccoli

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.LocalDateTime

/** 화면이 보는 상태. 저장소와 동기화는 Core가 맡고, 화면(Compose)은 rev가 바뀌면 다시 그린다. */
class AppState(private val context: Context, private val scope: CoroutineScope) {
    private val core = Core.init(context)
    val store get() = core.store

    var rev by mutableIntStateOf(0)        // 내용이 바뀔 때마다 올린다
    var lookRev by mutableIntStateOf(0)    // 화면 색 설정이 바뀔 때마다 올린다
    var tab by mutableIntStateOf(0)
    var editRoutine: String? by mutableStateOf(null)  // 고치는 중인 주간 루틴 ("" = 새로)
    var client: Sync.Client? by mutableStateOf(core.client)
    var error: String? by mutableStateOf(core.error)
    var last: LocalDateTime? by mutableStateOf(core.last)
    var awake = true
    private var soonJob: Job? = null
    private var widgetJob: Job? = null

    init {
        store.onChange = {
            rev++
            soonJob?.cancel()
            soonJob = scope.launch { delay(800); runSync() }
            widgets()
        }
    }

    fun widgets() {
        widgetJob?.cancel()
        widgetJob = scope.launch {
            delay(400)
            withContext(Dispatchers.IO) { Core.refreshWidgets(); runCatching { Notes.run(context) }.onFailure { log(it) } }  // 알림도 다시 예약
        }
    }

    fun palette(systemDark: Boolean) = core.palette(systemDark)

    fun setLook(key: String, value: Any) {
        store.set(key, value)
        lookRev++
        widgets()
    }

    // ── 연동 ──
    fun useKey(text: String) {
        val key = Sync.readKey(text)
        if (key.getString("project_id") != store.getString("sync_project", "")) {
            store.resetSync()
            store.set("sync_project", key.getString("project_id"))
        }
        core.keyFile.writeText(text)
        core.loadKey()
        pull()
        last = null
    }

    fun cut() {
        core.keyFile.delete()
        core.loadKey()
        core.error = null; core.last = null
        pull()
    }

    private fun pull() { client = core.client; error = core.error; last = core.last }

    fun log(e: Throwable) = core.log(e)

    suspend fun runSync(calendar: Boolean = false) {
        if (core.client == null) return pull()
        val changed = withContext(Dispatchers.IO) { core.syncOnce(calendar) }
        pull()
        if (changed) { rev++; widgets() }
    }

    /** 앱이 보이는 동안 20초마다 동기화. 지금/다음 표시는 화면이 1분마다 따로 새로 그린다. */
    suspend fun keep() {
        while (true) {
            if (awake) runSync()
            delay(20_000)
        }
    }
}
