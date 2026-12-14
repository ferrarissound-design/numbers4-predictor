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

## 事前記録とシミュレーション
- `engine.js` は画面と自動予想で共用する。GitHub Actions は結果更新後に `node scripts/forecast.js` を実行する。次回の日本時間18時より前に限り、直近300回を集計して各方式ボックスのシングル5口を `data/forecasts.json` に追記する。既存の回は上書きせず、欠けた回を後から埋めない。端末の設定・手動追加は含めない。
- 画面は事前記録を自動取得した回号と日付で照合する。保存時刻はUTCで記録し、日本時間で表示する。年末年始は12月31日〜1月3日を休みとして扱う。
- 過去検証は100、300、1,000、3,000回または全期間（第2回以降）。合計範囲は各回より前の全履歴、出現頻度はそのうち選択期間を使う。的中率は1口以上当たった回数を検証回数で割った値。乱数を回号ごとに固定したため、旧版の結果とは異なる。過去検証と事前記録の乱数は独立。
- `data/prizes.json` は2023年1月以降の楽天×宝くじ月別ページから取得。日付・番号・回号を照合した回のストレートとボックスの1口あたり払戻額を円で保存。4桁同一のボックスは必ず外れ。未確認の回は購入額も払戻額も集計しない。回収率は払戻総額÷購入総額×100。各方式を独立にシミュレーションし、購入は行わない。
- 結果には偶然のばらつきがあり、予想法の順位は将来の的中や利益を保証しない。

## 乱数によるばらつきの確認
「過去の抽せんでシミュレーション」の試行数を「20回で比較」にすると、同じ履歴・買い方・口数で乱数だけを変えて比較できる。
1試行目は従来の単発検証と一致する。試行番号と回号で乱数を固定しており、同じ条件で再実行できる。
各試行の的中回数が最も多い方式を首位とし、同点は該当する全方式の同率首位に数える。全方式が0回の場合も同様。
回収率の対象回と購入額は各試行で共通。20試行は同じ過去の結果を再利用するため、独立した抽せんが20倍に増えるわけではない。

## 的中回数のばらつき
固定口数のストレートとシングル限定ボックスでは、独立・一様な抽せんを仮定して、二項分布から平均、2.5%・97.5%分位点、ゼロ的中の確率、実績以上の的中確率を求める。各回の確率は重複を除いた対象通り数÷10,000。分布が離散的なため、中央の範囲に入る確率は95%以上になる。
20回比較では1試行目だけが対象。各方式の確率はあらかじめその方式と検証条件を選んだ場合の値で、複数の候補から選んだ首位に対する確率ではない。ボックスの限定なしでは毎回の対象通り数が変わるため表示しない。
