"""data/draws.json の読み書きと検証の共通処理（標準ライブラリのみ）。"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DRAWS = DATA / "draws.json"
META = DATA / "meta.json"
JST = timezone(timedelta(hours=9))


def now_jst_iso() -> str:
    return datetime.now(JST).replace(microsecond=0).isoformat()


def to_date(d: str) -> date:
    return date(int(d[:4]), int(d[4:6]), int(d[6:8]))


def load_draws(data_dir: Path = DATA) -> list[dict]:
    return json.loads((data_dir / "draws.json").read_text(encoding="utf-8"))


def write_draws(draws: list[dict], data_dir: Path = DATA) -> None:
    """1行1件のJSON配列で書く。n は文字列のまま。"""
    lines = [json.dumps({"r": x["r"], "d": x["d"], "n": x["n"]}, ensure_ascii=False, separators=(",", ":")) for x in draws]
    (data_dir / "draws.json").write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def write_meta(latest: int, note: str, updated_at: str, data_dir: Path = DATA) -> None:
    (data_dir / "meta.json").write_text(
        json.dumps({"updatedAt": updated_at, "latest": latest, "note": note}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )


def check_draw(x: dict) -> list[str]:
    """1件分の形式チェック。"""
    errs = []
    if not isinstance(x.get("r"), int) or isinstance(x.get("r"), bool) or x["r"] < 1:
        errs.append(f"回号が正の整数でない: {x!r}")
    n = x.get("n")
    if not (isinstance(n, str) and re.fullmatch(r"[0-9]{4}", n)):
        errs.append(f"番号が4文字の数字でない: {x!r}")
    d = x.get("d")
    if not (isinstance(d, str) and re.fullmatch(r"[0-9]{8}", d)):
        errs.append(f"日付がYYYYMMDDでない: {x!r}")
    else:
        try:
            if to_date(d).weekday() >= 5:
                errs.append(f"抽せん日が土日: {x!r}")
        except ValueError:
            errs.append(f"日付として不正: {x!r}")
    return errs


def check_series(draws: list[dict], start_round: int, prev: dict | None = None) -> list[str]:
    """回号の連続・日付の昇順（前回より後）・各件の形式をまとめて検証する。"""
    errs: list[str] = []
    expect = start_round
    last = prev
    for x in draws:
        e = check_draw(x)
        errs += e
        if isinstance(x.get("r"), int) and x["r"] != expect:
            errs.append(f"回号が連続していない: 期待 {expect}, 実際 {x.get('r')}")
        expect = (x["r"] if isinstance(x.get("r"), int) else expect) + 1
        if last is not None and not e and x["d"] <= last["d"]:
            errs.append(f"日付が前回より後でない: 第{last['r']}回 {last['d']} → 第{x['r']}回 {x['d']}")
        if not e:
            last = x
    return errs
