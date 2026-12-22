package com.mango.broccoli

import kotlin.math.pow
import kotlin.math.roundToInt

/** 테마색. PC 앱의 broccoli/theme.py와 같은 값·같은 계산. */
object Theme {
    // 이름, 채움(accent), 연한 칸(soft), 선(line), 아이콘·진한 색(icon), 왼쪽 판, 어두울 때 연한 칸
    val PRESETS = linkedMapOf(
        "broccoli" to listOf("브로콜리", "#B9DA98", "#EEF6E4", "#DBE9CC", "#5F8F3F", "#F7FBF2", "#2C3328"),
        "lavender" to listOf("라벤더", "#DCCAE7", "#F0E6F5", "#E6D7F0", "#9C7BB3", "#FAF7FC", "#302B35"),
        "pink" to listOf("분홍", "#FEB6C1", "#FFE4E1", "#FEC0CB", "#CF6E82", "#FFF8F7", "#372B2F"),
        "blue" to listOf("하늘", "#B6D8FD", "#E1EDFE", "#C0DAFD", "#5E8DC2", "#F6FAFF", "#292F39"),
        "peach" to listOf("살구", "#F7C4A5", "#FDEEE4", "#F9D3BC", "#C27A4F", "#FFF9F5", "#382E29"),
        "lemon" to listOf("레몬", "#F3DC8C", "#FCF5D8", "#F6E6A9", "#AD862A", "#FFFCF0", "#37322A"),
        "beige" to listOf("베이지", "#E2D3BE", "#F5EEE4", "#EADFCF", "#A5845C", "#FBF8F3", "#35302A"),
        "gray" to listOf("회색", "#C9C5CD", "#EEEDF0", "#DAD7DE", "#6E6975", "#F8F7F9", "#2E2D31"),
    )
    val CAT_COLORS = listOf("#FDE3AD", "#D8D2F7", "#BFE3C7", "#F6C9DC", "#CFE3FA", "#FDE3E3", "#E4E2E7", "#F3D9C4")
    val DARK_CAT_COLORS = listOf("#8C7340", "#5E5690", "#4E7D5A", "#8F5470", "#4F6F94", "#8E5252", "#5C5A62", "#86664D")
    val CAL_COLORS = listOf("#9E0000", "#86B4EC", "#EDC67E", "#86CBAE", "#B795D1", "#B9B4BF")
    val DARK_CAL_COLORS = listOf("#FF9FA2", "#9CC8FF", "#FFD98A", "#9BE3C4", "#D8B8F2", "#D9D5DF")

    fun catColor(i: Int, dark: Boolean) = (if (dark) DARK_CAT_COLORS else CAT_COLORS)[Math.floorMod(i, CAT_COLORS.size)]
    fun calColor(cat: Int, dark: Boolean) = (if (dark) DARK_CAL_COLORS else CAL_COLORS).getOrNull(cat) ?: if (dark) "#B9B4BF" else "#8A8590"

    private fun ch(c: String, i: Int) = c.substring(i, i + 2).toInt(16)

    fun light(c: String): Double {
        val v = listOf(1, 3, 5).map { ch(c, it) / 255.0 }.map { if (it <= 0.03928) it / 12.92 else ((it + 0.055) / 1.055).pow(2.4) }
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    }

    fun contrast(a: String, b: String): Double {
        val (x, y) = listOf(light(a), light(b)).sorted()
        return (y + 0.05) / (x + 0.05)
    }

    fun inkOn(color: String, want: String = "#2F3A2A") =
        if (contrast(color, want) >= 3.5) want else listOf("#1E1A24", "#FBF9FD").maxBy { contrast(color, it) }

    fun mix(a: String, b: String, k: Double) =
        "#" + listOf(1, 3, 5).joinToString("") { "%02X".format((ch(a, it) * (1 - k) + ch(b, it) * k).roundToInt()) }

    fun make(key: String, dark: Boolean): Palette {
        val p = PRESETS[key] ?: PRESETS.getValue("broccoli")
        val accent = p[1]
        val body: String; val soft: String; val line: String; val icon: String; val side: String; val ink: String
        if (dark) {
            body = "#232326"; soft = p[6]; line = mix("#232326", accent, .28); icon = accent; side = "#1C1C1F"; ink = "#FBF9FD"
        } else {
            body = "#FFFFFF"; soft = p[2]; line = p[3]; icon = p[4]; side = p[5]; ink = "#2F3A2A"
        }
        return Palette(
            dark = dark, accent = accent, onAccent = if (light(accent) > .3) "#2A272E" else "#FBF9FD", soft = soft,
            onSoft = inkOn(soft, ink), line = line, icon = icon, body = body, side = side, ink = ink,
            sub = mix(ink, body, .42), faint = mix(ink, body, .8), grid = mix(ink, body, .9),
            red = if (dark) "#FF9FA2" else "#9E0000",
        )
    }
}

data class Palette(
    val dark: Boolean, val accent: String, val onAccent: String, val soft: String, val onSoft: String, val line: String,
    val icon: String, val body: String, val side: String, val ink: String, val sub: String, val faint: String, val grid: String,
    val red: String,
)
