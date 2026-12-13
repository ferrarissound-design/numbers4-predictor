# ナンバーズ4予想マシン

GitHub Pages で動く PWA。当せん番号は `data/draws.json`（1行1件、番号は4文字の文字列）。
GitHub Actions（`update-and-deploy`）が平日の夜に最新回を取得して追記し、そのまま再デプロイする。

## 構成
| パス | 中身 |
|---|---|
| `index.html` | ページ本体（予想・過去検証・表示） |
| `data/draws.json` / `data/meta.json` | 当せん番号 / 最終更新・最新回・メモ |
| `sw.js` / `manifest.webmanifest` / `icons/` | PWA |
| `scripts/convert_raw.py` | 元HTMLの `RAW` → `data/*.json`（検証つき） |
| `scripts/fetch_latest.py` | 最新回の取得・検証・追記 |
| `scripts/make_icons.py` | アイコン生成（標準ライブラリのみ） |
| `tests/` | `fetch_latest.py` のテスト（取得元の実ページを保存したHTMLを使う） |

## 取得元
楽天×宝くじ `https://takarakuji.rakuten.co.jp/backnumber/numbers4/YYYYMM/`（1ソースのみ）。
みずほ銀行は Actions からも 403、宝くじ公式サイトには当せん番号が無い（みずほ銀行へのリンクだけ）ため。
詳しくは `scripts/fetch_latest.py` の先頭のコメント。

## ローカルで
```sh
python -m http.server 8000          # http://localhost:8000/
python -m unittest discover -s tests
node --test tests/prediction.test.js
python scripts/fetch_latest.py --dry-run
```

## 最初にGitHub上でやること
1. Settings → Pages → Build and deployment → Source を **GitHub Actions** にする
2. Settings → Actions → General → Workflow permissions を **Read and write permissions** にして Save
3. Actions タブ → 左の `update-and-deploy` → **Run workflow**（Branch: main）→ 緑になるのを確認
4. `https://ferrarissound-design.github.io/numbers4-predictor/` をスマホで開いて、ホーム画面に追加
   - iPhone: Safari の共有ボタン → 「ホーム画面に追加」
   - Android: Chrome のメニュー → 「ホーム画面に追加」／「アプリをインストール」
5. 右上のアイコン → Settings → Notifications → **Actions** を「Only notify for failed workflows」＋ Email にする

## 予想と検証の見方
各回の抽せんが独立で全番号が等確率なら、ストレートはどの番号も1口で0.01%。
複数口の重複を避け、ボックスでは並び替えも同じ1口として扱う。
ボックスは初期設定で4桁がすべて異なる番号に限定し、5口で最大120通り（1.20%）をカバーする。
限定を外すとダブルなども対象になる。4桁同一はボックスの対象外。
固定・除外で口数が足りないときは実際の候補数を表示する。

過去検証では直近300回の各回について、その時点より前の履歴から合計範囲と重みを計算する。
合計範囲は過去全件、出現頻度は選択した期間を使う。的中率は1口以上当たった回数を300で割った値。
過去の順位は将来の的中や収益を保証しない。
