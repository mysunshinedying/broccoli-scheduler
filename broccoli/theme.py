"""테마색. 파스텔은 바탕에, 같은 계열의 진한 색은 글자·아이콘에 쓴다. (에그투두와 같은 이름의 색을 쓴다)"""
# 이름, 채움(accent), 연한 칸(soft), 선(line), 아이콘·진한 색(icon), 왼쪽 판, 어두울 때 연한 칸
PRESETS = {
    "broccoli": ("브로콜리", "#B9DA98", "#EEF6E4", "#DBE9CC", "#5F8F3F", "#F7FBF2", "#2C3328"),
    "lavender": ("라벤더", "#DCCAE7", "#F0E6F5", "#E6D7F0", "#9C7BB3", "#FAF7FC", "#302B35"),
    "pink": ("분홍", "#FEB6C1", "#FFE4E1", "#FEC0CB", "#CF6E82", "#FFF8F7", "#372B2F"),
    "blue": ("하늘", "#B6D8FD", "#E1EDFE", "#C0DAFD", "#5E8DC2", "#F6FAFF", "#292F39"),
    "peach": ("살구", "#F7C4A5", "#FDEEE4", "#F9D3BC", "#C27A4F", "#FFF9F5", "#382E29"),
    "lemon": ("레몬", "#F3DC8C", "#FCF5D8", "#F6E6A9", "#AD862A", "#FFFCF0", "#37322A"),
    "beige": ("베이지", "#E2D3BE", "#F5EEE4", "#EADFCF", "#A5845C", "#FBF8F3", "#35302A"),
    "gray": ("회색", "#C9C5CD", "#EEEDF0", "#DAD7DE", "#6E6975", "#F8F7F9", "#2E2D31"),
}
KEYS = list(PRESETS)
CUSTOM = (("body", "바탕"), ("side", "왼쪽 판"), ("ink", "글자"), ("accent", "버튼·선"))
# 블록 분류 기본 색 (밝을 때 / 어두울 때)
CAT_COLORS = ["#FDE3AD", "#D8D2F7", "#BFE3C7", "#F6C9DC", "#CFE3FA", "#FDE3E3", "#E4E2E7", "#F3D9C4"]
DARK_CAT_COLORS = ["#8C7340", "#5E5690", "#4E7D5A", "#8F5470", "#4F6F94", "#8E5252", "#5C5A62", "#86664D"]


# 토마토 캘린더 분류 색 (마감, 일정, 약속, 취미, 기념일, 기타 / 미분류). 가져온 일정은 캘린더와 같은 색으로
CAL_COLORS = ["#9E0000", "#86B4EC", "#EDC67E", "#86CBAE", "#B795D1", "#B9B4BF"]
DARK_CAL_COLORS = ["#FF9FA2", "#9CC8FF", "#FFD98A", "#9BE3C4", "#D8B8F2", "#D9D5DF"]


def cal_color(cat, dark):
    colors = DARK_CAL_COLORS if dark else CAL_COLORS
    return colors[cat] if 0 <= cat < len(colors) else ("#8A8590" if not dark else "#B9B4BF")


def light(color):
    v = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


def ink_on(color, want="#2F3A2A"):
    """바탕색 위에서 읽히는 글자색. 고른 색이 안 읽히면 검정이나 흰색으로 바꾼다."""
    if contrast(color, want) >= 3.5:
        return want
    return max(("#1E1A24", "#FBF9FD"), key=lambda c: contrast(color, c))


def mix(a, b, k):
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k):02X}" for i in (1, 3, 5))


def make(key, dark=False, own=None):
    """own: 직접 고른 색 {"body", "side", "ink", "accent"} 중 일부."""
    own = own or {}
    _, accent, soft, line, icon, side, dim = PRESETS.get(key, PRESETS["broccoli"])
    accent = own.get("accent", accent)
    if own.get("accent"):
        soft, line, icon = mix(accent, "#FFFFFF", .7), mix(accent, "#FFFFFF", .45), mix(accent, "#000000", .35)
        side, dim = mix(accent, "#FFFFFF", .9), mix(accent, "#232326", .75)
    if dark:
        t = dict(accent=accent, soft=dim, line=mix("#232326", accent, .28), icon=accent, body="#232326", side="#1C1C1F",
                 ink="#FBF9FD", hover=mix("#232326", accent, .13))
    else:
        t = dict(accent=accent, soft=soft, line=line, icon=icon, body="#FFFFFF", side=side, ink="#2F3A2A", hover=soft)
    t["body"] = own.get("body", t["body"])
    t["side"] = own.get("side", t["side"])
    t["ink"] = ink_on(t["body"], own.get("ink", t["ink"]))
    dark = light(t["body"]) < 0.18
    red = "#FF9FA2" if dark else "#9E0000"
    t.update(dark=dark, red=red, blue="#9CC8FF" if dark else "#4A6E92", on_accent=ink_on(t["accent"]),
             on_soft=ink_on(t["soft"], t["ink"]), on_hover=ink_on(t["hover"], t["ink"]), sub=mix(t["ink"], t["body"], .42),
             faint=mix(t["ink"], t["body"], .8), grid=mix(t["ink"], t["body"], .9), side_ink=ink_on(t["side"], t["ink"]),
             box=t["icon"], strong=t["accent"])  # 캘린더처럼: 버튼은 파스텔 채움 + 진한 글자
    t["on_strong"] = "#2A272E" if light(t["strong"]) > .3 else "#FBF9FD"
    t["hover_red"] = red if contrast(red, t["hover"]) > 3 else t["on_hover"]
    return t


def cat_color(i, dark):
    return (DARK_CAT_COLORS if dark else CAT_COLORS)[i % len(CAT_COLORS)]
