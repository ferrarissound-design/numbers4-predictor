"""fetch_latest.py のテスト（ネットに出ない。取得元の実ページを保存したHTMLを使う）。

実行: python -m unittest discover -s tests -v
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_latest as fl  # noqa: E402
from drawlib import JST  # noqa: E402

FX = ROOT / "tests" / "fixtures"
DEC = (FX / "rakuten_numbers4_202612.html").read_text(encoding="utf-8")
NOV = (FX / "rakuten_numbers4_202611.html").read_text(encoding="utf-8")
FIXTURE_LAST = 7129  # DEC に載っている最後の回


def jst(s):
    return datetime.fromisoformat(s).replace(tzinfo=JST)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        shutil.copy(ROOT / "data" / "draws.json", self.dir / "draws.json")
        shutil.copy(ROOT / "data" / "meta.json", self.dir / "meta.json")
        # 本物の data/ は毎晩伸びるので、保存したページ（第7129回まで）の時点にそろえる
        self.truncate(FIXTURE_LAST)

    def truncate(self, last_r):
        d = json.loads((self.dir / "draws.json").read_text())
        (self.dir / "draws.json").write_text(json.dumps([x for x in d if x["r"] <= last_r]))

    def run_fl(self, now, pages):
        out, err = io.StringIO(), io.StringIO()
        before = (self.dir / "draws.json").read_bytes(), (self.dir / "meta.json").read_bytes()
        with redirect_stdout(out), redirect_stderr(err):
            code = fl.run(self.dir, jst(now), pages, dry_run=False)
        changed = before != ((self.dir / "draws.json").read_bytes(), (self.dir / "meta.json").read_bytes())
        return code, changed, out.getvalue() + err.getvalue()

    def draws(self):
        return json.loads((self.dir / "draws.json").read_text())


class TestParse(Base):
    def test_real_pages(self):
        rows, probs = fl.parse_page(DEC)
        self.assertEqual(probs, [])
        self.assertEqual([x["r"] for x in rows], [7126, 7127, 7128, 7129])
        self.assertEqual(rows[-1], {"r": 7129, "d": "20261204", "n": "4686"})
        for x in rows + fl.parse_page(NOV)[0]:
            self.assertIsInstance(x["n"], str)
            self.assertEqual(len(x["n"]), 4)


class TestAppend(Base):
    def test_appends_missing_rounds_and_keeps_leading_zero(self):
        self.truncate(7124)  # 11月末と12月の回が足りない状態
        code, changed, log = self.run_fl("2026-12-04T21:00", {"202611": NOV, "202612": DEC})
        self.assertEqual(code, 0, log)
        self.assertTrue(changed)
        d = self.draws()
        self.assertEqual([x["r"] for x in d[-5:]], [7125, 7126, 7127, 7128, 7129])
        meta = json.loads((self.dir / "meta.json").read_text())
        self.assertEqual(meta["latest"], 7129)
        self.assertIn("第7125〜7129回を追加", meta["note"])
        self.assertIn("1ソースのみ", meta["note"])
        self.assertTrue(meta["updatedAt"].endswith("+09:00"))
        # 1行1件・n は文字列
        text = (self.dir / "draws.json").read_text()
        self.assertIn('{"r":3,"d":"19941021","n":"0097"}', text)

    def test_leading_zero_from_source(self):
        self.truncate(7128)
        page = DEC.replace("<td colspan=\"2\">4686</td>", "<td colspan=\"2\">0582</td>")
        code, changed, log = self.run_fl("2026-12-04T21:00", {"202612": page})
        # 既存の回は一致、第7129回は 0582 として追加される
        self.assertEqual(code, 0, log)
        self.assertEqual(self.draws()[-1], {"r": 7129, "d": "20261204", "n": "0582"})

    def test_no_new_round_within_grace(self):
        code, changed, log = self.run_fl("2026-12-07T21:00", {"202612": DEC})  # 月曜の夜：未取得は1日
        self.assertEqual((code, changed), (0, False), log)


class TestBroken(Base):
    """わざと壊したデータで検証が失敗し、何も書き込まないこと。"""

    def setUp(self):
        super().setUp()
        self.truncate(7127)

    def check_fails(self, page, expect):
        code, changed, log = self.run_fl("2026-12-04T21:00", {"202612": page})
        self.assertEqual(code, 1, log)
        self.assertFalse(changed, "検証NGなのに書き込んだ")
        self.assertIn(expect, log)

    def test_three_digit_number(self):
        self.check_fails(DEC.replace("<td colspan=\"2\">4686</td>", "<td colspan=\"2\">686</td>"), "4文字の数字でない")

    def test_saturday(self):
        self.check_fails(DEC.replace("2026/12/04", "2026/12/05"), "土日")

    def test_round_gap(self):
        self.check_fails(DEC.replace("第7128回", "第7130回"), "連続していない")

    def test_date_not_after_previous(self):
        self.check_fails(DEC.replace("2026/12/04", "2026/12/02"), "前回より後でない")

    def test_mismatch_with_existing(self):
        # 既存の回（第7126回）の番号を書き換えると、手元との照合で落ちる
        rows = fl.parse_page(DEC)[0]
        n7126 = next(x["n"] for x in rows if x["r"] == 7126)
        self.check_fails(DEC.replace(f'<td colspan="2">{n7126}</td>', '<td colspan="2">9999</td>', 1), "既存データと不一致")

    def test_page_structure_changed(self):
        self.check_fails("<html><body>メンテナンス中</body></html>", "読み取れなかった")


class TestStale(Base):
    """新しい回が無いとき、平日2日分以上取れていなければ失敗。"""

    def test_one_weekday_ok(self):
        self.assertEqual(self.run_fl("2026-12-07T21:00", {"202612": DEC})[0], 0)  # 月曜

    def test_two_weekdays_fail(self):
        code, changed, log = self.run_fl("2026-12-08T21:00", {"202612": DEC})  # 火曜の夜
        self.assertEqual((code, changed), (1, False), log)

    def test_today_counts_only_after_result_time(self):
        self.assertEqual(self.run_fl("2026-12-08T10:00", {"202612": DEC})[0], 0)  # 火曜の朝はまだ1日
        self.assertEqual(self.run_fl("2026-12-08T19:30", {"202612": DEC})[0], 1)

    def test_weekend_not_counted(self):
        self.assertEqual(self.run_fl("2026-12-06T23:00", {"202612": DEC})[0], 0)  # 日曜

    def test_year_end_excluded(self):
        from datetime import date
        # 2026-12-30(水)が最新 → 12/31, 1/1 は数えない → 2027-01-04(月)夜で1日
        miss = fl.missing_weekdays(date(2026, 12, 30), jst("2027-01-04T21:00"))
        self.assertEqual([d.isoformat() for d in miss], ["2027-01-04"])
        miss = fl.missing_weekdays(date(2026, 12, 30), jst("2027-01-05T21:00"))
        self.assertEqual(len(miss), 2)

    def test_months_between(self):
        from datetime import date
        self.assertEqual(fl.months_between(date(2026, 11, 30), date(2027, 1, 2)), ["202611", "202612", "202701"])


class PrizeTests(Base):
    def test_prices_and_round(self):
        code, _, _ = self.run_fl('2026-12-04T21:00', {'202612': DEC})
        self.assertEqual(code, 0)
        entry = json.loads((self.dir / 'prizes.json').read_text())['7126']
        self.assertEqual(entry, dict(d='20261201', n='4268', st=675600, bx=28100))

    def test_missing_price_does_not_use_set(self):
        prices = []
        fl.parse_page(DEC.replace('28,100円', '－'), prices)
        self.assertEqual(prices[0][1], {'st': 675600})


if __name__ == "__main__":
    unittest.main()
