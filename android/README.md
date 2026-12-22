# 브로콜리 스케줄러 폰 앱 (Kotlin)

PC 앱(`broccoli/`)과 같은 Firebase로 연동하는 안드로이드 앱. 뽀모도로는 PC에만 있다.

- 화면: 오늘(지금/다음, 루틴 칩, 하루 시간표) / 주간 루틴 / 루틴 / 설정
- 위젯 2×2: 지금·다음 + 루틴 하나(+1 / 체크)
- `Store.kt`·`Sync.kt`·`Theme.kt`는 PC의 `store.py`·`sync.py`·`theme.py`와 같은 규칙이다. 한쪽을 고치면 다른 쪽도 고친다.
- 시험: `CompatTest`는 PC(Python)가 만든 저장소 파일을 열어 하루 계산이 같은지 보고(기준 자료는 PC 저장소로 만든다), `SyncTest`는 가짜 Firestore로 PC와 주고받는다.

빌드: Android SDK, JDK 17 이상에서 `gradle assembleRelease`. 서명 키는 저장소에 두지 않고 환경 변수 `BROCCOLI_KEYSTORE`, `BROCCOLI_KEY_ALIAS`, `BROCCOLI_KEYSTORE_PASSWORD`로 넘긴다.
