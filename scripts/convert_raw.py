#!/usr/bin/env python3
"""legacy/numbers4.html の `const RAW="..."` を data/draws.json と data/meta.json に変換する。

RAW の形式: "YYYYMMDDnnnn" を ";" でつないだもの。回号は並び順（1始まり）。
番号は必ず4文字の文字列のまま扱う（int にしない）。

使い方: python scripts/convert_raw.py [legacy/numbers4.html]
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawlib import DATA, check_series, write_draws, write_meta, now_jst_iso  # noqa: E402


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA.parent / "legacy" / "numbers4.html"
    html = src.read_text(encoding="utf-8")
    m = re.search(r'const RAW="([0-9;]+)"', html)
    if not m:
        print("RAW が見つからない", file=sys.stderr)
        return 1
    draws = []
    for i, s in enumerate(m.group(1).split(";"), start=1):
        if not re.fullmatch(r"\d{12}", s):
            print(f"形式が違う要素: {i}件目 {s!r}", file=sys.stderr)
            return 1
        draws.append({"r": i, "d": s[:8], "n": s[8:12]})

    errors = check_series(draws, start_round=1)
    print(f"件数: {len(draws)}")
    print(f"回号: {draws[0]['r']} 〜 {draws[-1]['r']}")
    print(f"期間: {draws[0]['d']} 〜 {draws[-1]['d']}")
    print(f"先頭0の番号: {sum(1 for x in draws if x['n'][0] == '0')}件（例 {next(x for x in draws if x['n'][0]=='0')}）")
    if len(draws) != 7129:
        errors.append(f"件数が7129ではない: {len(draws)}")
    if errors:
        print("検証NG:", *errors[:20], sep="\n  ", file=sys.stderr)
        return 1
    print("検証OK: 7129件 / 回号連続 / nはすべて4桁の数字 / 日付は昇順 / 全て月〜金")
    write_draws(draws)
    write_meta(draws[-1]["r"], f"内蔵データ（第1回〜第{draws[-1]['r']}回）から作成", now_jst_iso())
    return 0


if __name__ == "__main__":
    sys.exit(main())
