# AlphaGUARD Monitor

Genitron / Bertin **AlphaGUARD PQ2000 PRO**（"overdrive" 版, S/N `EF1479`, FW `E250`）を
RS232（USB-Serial CH340）経由で読む Windows GUI モニター／ロガー。

**ダウンロード**: [Releases](https://github.com/tsubotan1985/alphaguard-monitor/releases) に実行ファイル `AlphaGuardMonitor.exe`（venv 不要）を置いています。

- ライブ取得：Rn 濃度・温度・相対湿度・気圧、装置時刻、測定時刻、周期、S/N、FW
- グラフ：Rn 濃度（時系列）、環境（温度・湿度／気圧 の 2 段）
- ログ：10 分ごとの新規測定を自動で CSV 追記。起動時に履歴を読み込んで描画
- CSV：`CSVを開く`（既定アプリで開く）／`別名でCSV保存…`

## 起動

`run.bat` をダブルクリック（内部で `.venv\Scripts\pythonw.exe run.py`）。
コマンドラインからは `.venv\Scripts\python.exe run.py`。

1. ポートは CH340 を自動選択（前回のポートを記憶）。ボーレートは「自動」でよい（38400 を検出）。
2. 「接続」を押すと即座に 1 回取得し、以降は既定 30 秒間隔で自動更新（装置の測定は 10 分周期）。
3. グラフ上でマウスを動かすと十字線と値のツールチップが出る。

## データの保存先

`C:\Users\youichi\Documents\AlphaGuardMonitor\alphaguard_log.csv`

列: `acquired_at, device_time, meas_time, cycle_min, radon_bq_m3, temperature_c,
humidity_rh, pressure_mbar, serial, firmware, raw_hex`

- `acquired_at` は PC 時刻、`device_time` / `meas_time` は装置の時計・測定確定時刻。
- **装置の時計は PC より約 +3 時間 47 分進んでいる**（装置の時刻設定がずれている。本体メニュー
  `Settings menu → Set date & time` で直せる。タイムゾーンは `Set time zone`）。
  時刻を変更すると測定シリーズが新規に切れる（本体メニューでも同じ）。
- `raw_hex` は 139 バイトの生フレーム。後から再解析できる。

## 実測で確定したプロトコル（38400 8N1）

要求: `02` → 100 ms → `03 53 03 5B`（`'S'`=現在値要求、`5B` は `02 03 53 03` の総和 mod 256）

応答: `06`(ACK) + 139 バイトフレーム。`0x15`(NAK) は不正バイトへの返答なので無視する。

フレーム（0 始まり・ACK を除く 139 バイト）:

| offset | 内容 |
|---|---|
| 0..4 | `02 89 53 08 5B` ヘッダ |
| 5..10 | 装置の現在時刻 YY MM DD hh mm ss（各バイトは 2 桁 10 進をそのまま 1 バイトに入れた BCD 相当。例 `26`=2026） |
| 11..16 | 最後に確定した測定の時刻（同上） |
| 25 | 測定周期 [分]（`0x0a`=10 分） |
| 52..53 | **Rn 濃度** FLP2 [Bq/m³]（exp=52, mant=53） |
| 59..60 | **温度** FLP2 [°C] |
| 61..64 | **気圧** FLP4 [mbar]（exp=61, mant 62..64 ビッグエンディアン） |
| 65..66 | **相対湿度** FLP2 [%RH] |
| 127..132 | シリアル番号 ASCII (`EF1479`) |
| 133..136 | ファームウェア ASCII (`E250`) |
| 137 | `03` (ETX) |
| 138 | チェックサム = offset 0..137 の総和 mod 256 |

FLP2: `sign * (mant/256) * 2**((exp & 0x7F) - 64)`、符号は exp の bit7 が 1 で +。
FLP4: `sign * (m1*65536 + m2*256 + m3)/16777216 * 2**((exp & 0x7F) - 64)`。

検証（画面表示との一致）: 14:10 測定 3 Bq/m³・26 ℃・42 %RH・1017 mbar / 14:30 測定 14.8 Bq/m³・27.4 ℃・39.5 %RH・1016.6 mbar。

### 本体メモリ（貯蔵シリーズ）の読み出し — 実装済み

DataEXPERT の通信モジュール `CCM_AG04.exe`（Visual J++ 製、クラス名 `SerialInstrumentAG` /
`fConnectInsRS`）を抽出・逆アセンブルして確定したコマンド:

| コマンド | 内容 |
|---|---|
| `S` | 現在値・ステータス（ライブ表示） |
| `D` | 貯蔵シリーズ一覧。応答 payload = 13バイト×件数 `[No][開始 YYMMDDhhmmss][終了 YYMMDDhhmmss]` |
| `V` + 1バイト | シリーズ読出（ヘッダ 'H' → 06(ACK) ごとに 'B' ブロック → 'E' 終端。下記） |
| `P` + 設定値 | 日時等の設定（`P`+`yyMMddhhmmss`+…、DataEXPERT の Set date & time が使用） |
| `L` | Hold The Line（通信中に送り続けて回線を保持するキープアライブ） |

`V` の手順:

1. `V`+No を送ると `06` + ヘッダフレーム `02 CA 48 <199B> 03 chk` が返る。
   payload = `[No 1B][開始 6B][終了 6B][開始ワード番地 2B][終了ワード番地 2B][記述子 16B][周期 1B][165B 未解明ブロック]`
2. これ以降 **06(ACK) を送るごとに** データブロック `02 len 42 <ワード番地 2B><data ≤250B> 03 chk` が続き、
   最後に終端フレーム `02 03 45 03 4d`（'E'）が来る。各ブロックの data 部を連結したものが値ストリーム。
   ヘッダだけでは値は取れない（1 ブロック目を取り切ったら必ず 06 で次を促す）。
3. 値ストリームは 1 点 = 24 バイト = 記述子の fmt に従う可変長フィールド（合計 23B）+ 余白 1B。
   点数 = (終了番地 − 開始番地) × 2 ÷ 24、点 i の時刻 = 終了時刻 − (N−1−i) × 周期。
   番地は 2 バイト単位（ワード）。

記述子 16B: 各バイト `fmt = b & 7`、`dt = b >> 3`。
fmt: 1=FLP2(2B), 2=FLP4(4B), 3=符号なし 1B, 4=2B 読み飛ばし, 5=int32 BE, 6=1B 読み飛ばし,
0=未使用（末尾 2 枠は fmt=0, dt=0）。dt は DTName テーブル
（`RADON`, `RADON ERROR`, `TEMPERATURE`, `PRESSURE`, `HUMIDITY`, `QA_CNT`, ...）の添字。

応答フレームは `06`(ACK) + `02 len type payload 03 chk`、`chk` は `02`..`03` の総和 mod 256。
装置は応答直後しばらく（実測: 5秒では NG、30秒で OK）次の要求を NAK するため、
シリーズ読出は **D → 31 秒待つ → V+No** の順で送る（`alphaguard/memory.py`）。

GUI の「本体データ読出…」ボタン: 接続を切断 → D で一覧取得 → シリーズ選択 → 31 秒待って V →
`Documents\AlphaGuardMonitor\alphaguard_series_<No>_<日時>.hex`（生フレーム）と
`.csv`（`time` + 項目名の列）を保存。

実機確認（2026-12-24）: 系列 No.1 = 2025-11-17 13:22:47〜14:30:00（7 点、Rn 58→45.5）、
系列 No.2 = 2026-05-25 11:48:02〜16:40:00（30 点、Rn 11.3→8.7・温度 20.6→22.6・湿度 74.5→69.5）。
系列 No.0/3 以降は NAK。

### 未確定・未実装

- ヘッダ末尾 165 バイトのブロックの意味（82 個の 16bit 小整数。点データではない）。
- `P` コマンドのペイロード全文（時刻設定の実装はこれから）。
- 応答は問い合わせ後 0.1〜0.5 秒で届く。5 秒間隔の連続問い合わせでは装置時刻が更新されない
  ことがあったが、20〜30 秒間隔では毎回更新され、10 分周期の測定更新も正しく反映された。

## ファイル構成

```
alphaguard/protocol.py   フレーム解析（テスト付き）
alphaguard/device.py     シリアル接続・自動ボーレート・クエリ
alphaguard/storage.py    CSV 追記・読込
alphaguard/gui.py        PySide6 + pyqtgraph の GUI
run.py / run.bat         起動
tests/test_protocol.py   実機フレーム 2 本での回帰テスト
tests/test_memory.py     V 応答ブロックのデコード回帰テスト（fixture: tests/resp_V_*_blocks.hex）
tests/run_tests.py       pytest なしの簡易ランナー（tests/ の test_* を全部呼ぶ）
e2e_test.py              実機 COM9 での GUI 結合テスト
shot_qt.py               GUI の見た目 QA（サンプルデータで PNG 保存）
probe_*.py, poll*.py, frame_latest.hex  プロトコル解析時の実測スクリプト・生データ
```

## スタンドアロン exe

```
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name AlphaGuardMonitor run.py
```

`dist\AlphaGuardMonitor.exe`（venv 不要の単体実行ファイル）ができる。

## テスト

```
.venv\Scripts\python.exe tests\run_tests.py   # 7 件 PASS
.venv\Scripts\python.exe e2e_test.py          # COM9 実機で 25 秒
```

依存: PySide6-Essentials, pyqtgraph, pyserial（`.venv` に導入済み）。
