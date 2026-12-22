package com.mango.broccoli

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private lateinit var app: AppState

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        app = AppState(applicationContext, lifecycleScope)
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.RESUMED) {
                app.awake = true
                app.rev++
                app.keep()
            }
        }
        SyncWorker.schedule(applicationContext)
        if (Build.VERSION.SDK_INT >= 33 && Core.init(this).store.getBool("note_on", true) && !Notes.canPost(this))
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)  // 알림 허락 (안드로이드 13부터)
        Notes.run(applicationContext)
        setContent {
            val systemDark = isSystemInDarkTheme()
            val pal = remember(app.lookRev, systemDark) { app.palette(systemDark) }
            val view = LocalView.current
            SideEffect {
                WindowCompat.getInsetsController(window, view).run {
                    isAppearanceLightStatusBars = !pal.dark
                    isAppearanceLightNavigationBars = !pal.dark
                }
            }
            Root(app, pal)
        }
    }

    override fun onPause() {
        app.awake = false
        super.onPause()
    }
}
