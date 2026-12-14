#!/usr/bin/env python3
"""ナンバーズ4の最新の当せん番号を取得して data/draws.json と data/meta.json を更新する。

標準ライブラリだけで動く（Python 3.12）。

■ 取得元（調べた結果、2026-12-05）
  楽天×宝くじ  https://takarakuji.rakuten.co.jp/backnumber/numbers4/YYYYMM/
    - ナンバーズ4専用のページ（ナンバーズ3とは別ページ）。月ごとに、その月の全回が
      <table class="tblType02 tblNumberGuid"> 1つにつき1回分、HTMLに直接書かれている。
      JavaScriptでの後読みは無い（GitHub Actions の runner から取得して確認）。
  ※ 1ソースのみ。公式2ソースは次の理由で使えなかった。
    - みずほ銀行（www.mizuhobank.co.jp）: GitHub Actions の runner からも、開発環境からも
      Akamai が 403 Access Denied を返す（ブラウザのUser-Agentでも同じ）。
    - 宝くじ公式サイト（www.takarakuji-official.jp）: ナンバーズ4の当せん番号は載っていない。
      /kuji/numbers/numbers4/ に「当せん番号は、みずほ銀行の当せん番号案内で確認できます」
      とあり、みずほ銀行へのリンクだけ。JS（common.js 等）が読むデータもキャリーオーバーの
      バナー用だけだった。
    そのため 1ソースであることを meta.json の note にも残す。代わりに、取得元に載っている
    既存の回（data/draws.json に入っている回）が手元のデータと一致するかも照合する。

■ 終了コード
  0: 新しい回を追記した／新しい回は無いが、まだ遅れの範囲内
  1: 取得失敗・検証NG（何も書き込まない）／平日2日分以上、新しい回が取れていない
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawlib import DATA, JST, check_series, load_draws, now_jst_iso, to_date, write_draws, write_meta  # noqa: E402
from prizes import parse_prizes, save_prizes

SOURCE_NAME = "楽天×宝くじ"
MONTH_URL = "https://takarakuji.rakuten.co.jp/backnumber/numbers4/{ym}/"
UA = "Mozilla/5.0 (compatible; numbers4-predictor/1.0; +https://github.com/)"
RESULT_TIME = (19, 30)  # この時刻を過ぎたら、その日の結果が出ているはず（ページ側の判定と同じ）


# ---------------------------------------------------------------- 取得
def fetch(url: str, tries: int = 3) -> str:
    last: Exception | None = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja"})
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"取得失敗: {url}: {last}")


def months_between(start: date, end: date) -> list[str]:
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append(f"{y}{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---------------------------------------------------------------- 解析
TABLE_RE = re.compile(r'<table[^>]*class="[^"]*tblNumberGuid[^"]*"[^>]*>(.*?)</table>', re.S)
TAG_RE = re.compile(r"<[^>]+>")


def cell(block: str, label: str) -> str | None:
    """<th>label</th> の次のセルのテキスト。"""
    m = re.search(r"<th[^>]*>\s*" + re.escape(label) + r"\s*</th>\s*<t[hd][^>]*>(.*?)</t[hd]>", block, re.S)
    return html.unescape(TAG_RE.sub("", m.group(1))).strip() if m else None


def parse_page(text: str, prizes=None) -> tuple[list[dict], list[str]]:
    """1ページ分を解析する。戻り値: (回のリスト, 問題のリスト)

    番号のセルに数字が1つも無い回は「まだ発表前」として飛ばす。数字があるのに4桁ちょうど
    でなければ、そのまま返して検証で落とす（ナンバーズ3の3桁と取り違えたときもここで落ちる）。
    """
    out, problems = [], []
    for block in TABLE_RE.findall(text):
        r_txt, d_txt, n_txt = cell(block, "回号"), cell(block, "抽せん日"), cell(block, "当せん番号")
        if r_txt is None and d_txt is None and n_txt is None:
            continue
        rm = re.fullmatch(r"第\s*(\d+)\s*回", r_txt or "")
        dm = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", d_txt or "")
        if not rm or not dm:
            problems.append(f"回号・抽せん日が読めない表: 回号={r_txt!r} 抽せん日={d_txt!r}")
            continue
        n_txt = (n_txt or "").translate(str.maketrans("０１２３４５６７８９", "0123456789"))
        if not re.search(r"\d", n_txt):
            print(f"  第{rm.group(1)}回は当せん番号がまだ無いので飛ばす（{n_txt!r}）")
            continue
        n = re.sub(r"\s", "", n_txt)
        out.append({"r": int(rm.group(1)), "d": f"{dm.group(1)}{int(dm.group(2)):02d}{int(dm.group(3)):02d}", "n": n})
        if prizes is not None:
            prizes.append((out[-1], parse_prizes(block)))
    return out, problems


# ---------------------------------------------------------------- 遅れの判定
def is_year_end(d: date) -> bool:
    return (d.month, d.day) in ((12, 31), (1, 1), (1, 2), (1, 3))


def missing_weekdays(last_draw: date, now: datetime) -> list[date]:
    """最新回の翌日から今日までの、結果が出ているはずの平日（12/31〜1/3を除く）。
    今日は RESULT_TIME を過ぎていれば数える。"""
    out, d = [], last_draw + timedelta(days=1)
    today = now.date()
    while d <= today:
        if d.weekday() < 5 and not is_year_end(d):
            if d < today or (now.hour, now.minute) >= RESULT_TIME:
                out.append(d)
        d += timedelta(days=1)
    return out


# ---------------------------------------------------------------- 本体
def run(data_dir: Path, now: datetime, pages: dict[str, str] | None, dry_run: bool) -> int:
    draws = load_draws(data_dir)
    last = draws[-1]
    have = {x["r"]: x for x in draws}
    print(f"手元の最新: 第{last['r']}回 {last['d']} {last['n']}（{len(draws)}件）")

    # 1. 取得（最新回の月〜今月の月別ページ）
    prizes = []
    got: dict[int, dict] = {}
    problems: list[str] = []
    for ym in months_between(to_date(last["d"]), now.date()):
        url = MONTH_URL.format(ym=ym)
        if pages is not None:
            text = pages.get(ym)
            if text is None:
                print(f"  {ym}: テスト用HTMLなし（飛ばす）")
                continue
        else:
            try:
                text = fetch(url)
            except RuntimeError as e:
                print(f"NG {e}", file=sys.stderr)
                return 1
        rows, probs = parse_page(text, prizes)
        problems += [f"{ym}: {p}" for p in probs]
        print(f"  {url}: {len(rows)}回分（{', '.join(str(x['r']) for x in rows) or 'なし'}）")
        for x in rows:
            if x["r"] in got and got[x["r"]] != x:
                problems.append(f"同じ回が違う内容で2回出てきた: {got[x['r']]} / {x}")
            got[x["r"]] = x

    if not got and not problems:
        problems.append("取得元から1回分も読み取れなかった（ページの構造が変わった可能性）")

    # 2. 既存の回と照合（取得元が正しく読めているかの確認）
    checked = 0
    for r, x in sorted(got.items()):
        if r in have:
            checked += 1
            if (have[r]["d"], have[r]["n"]) != (x["d"], x["n"]):
                problems.append(f"既存データと不一致: 第{r}回 手元={have[r]['d']} {have[r]['n']} / 取得元={x['d']} {x['n']}")
    if checked:
        print(f"  既存の{checked}回分は手元のデータと照合した")

    # 3. 新しい回の検証（1つでも通らなければ何も書かない）
    new = [got[r] for r in sorted(got) if r > last["r"]]
    problems += check_series(new, start_round=last["r"] + 1, prev=last)
    if problems:
        print("検証NG。何も書き込まない:", *problems, sep="\n  ", file=sys.stderr)
        return 1

    # 4. 追記
    if not dry_run:
        save_prizes(data_dir, prizes)
    if new:
        draws += [{"r": x["r"], "d": x["d"], "n": x["n"]} for x in new]
        rs = [x["r"] for x in new]
        label = f"第{rs[0]}回" if len(rs) == 1 else f"第{rs[0]}〜{rs[-1]}回"
        note = f"{label}を追加（取得元：{SOURCE_NAME}の1ソースのみ）"
        for x in new:
            print(f"  追加: 第{x['r']}回 {x['d']} {x['n']}")
        if dry_run:
            print(f"[dry-run] 書き込まない: {note}")
        else:
            write_draws(draws, data_dir)
            write_meta(draws[-1]["r"], note, now.replace(microsecond=0).isoformat(), data_dir)
            print(f"書き込んだ: {note}")
        return 0

    # 5. 新しい回なし
    miss = missing_weekdays(to_date(last["d"]), now)
    print(f"新しい回なし。最新回の後で結果が出ているはずの平日: {len(miss)}日 {[d.isoformat() for d in miss]}")
    if len(miss) >= 2:
        print(f"NG 平日{len(miss)}日分、新しい回が取れていない", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA, help="draws.json と meta.json のあるフォルダ")
    ap.add_argument("--now", help="現在時刻を上書き（テスト用, 例 2026-12-08T21:00）。JSTとみなす")
    ap.add_argument("--page", action="append", default=[], metavar="YYYYMM=FILE",
                    help="ネットに取りに行かず、このHTMLを使う（テスト用。複数指定可）")
    ap.add_argument("--dry-run", action="store_true", help="書き込まない")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now).replace(tzinfo=JST) if a.now else datetime.now(JST)
    pages = None
    if a.page:
        pages = {}
        for spec in a.page:
            ym, _, f = spec.partition("=")
            pages[ym] = Path(f).read_text(encoding="utf-8")
    return run(a.data_dir, now, pages, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
