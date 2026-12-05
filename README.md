# ナンバーズ4予想マシン

GitHub Pages で動く PWA。当せん番号は `data/draws.json`（1行1件、番号は4文字の文字列）。
GitHub Actions（`update-and-deploy`）が平日の夜に最新回を取得して追記し、そのまま再デプロイする。

## 構成
| パス | 中身 |
|---|---|
| `index.html` | ページ本体（予想ロジック・検証・デザインは元の `legacy/numbers4.html` のまま） |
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
