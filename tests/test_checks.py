"""回归检查只在临时目录构造坏样本。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = (ROOT / "examples/prop-sheet.html").read_text(encoding="utf-8")
PROMPT = ROOT / "examples/tea-cup.txt"


class ValidationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def check(self, script, *args, code=0):
        run = subprocess.run(
            [sys.executable, "-X", "utf8", ROOT / "scripts" / script, *args],
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(run.returncode, code, run.stderr or run.stdout)
        self.assertNotIn("Traceback", run.stderr)

    def test_text_rules_are_opt_in(self):
        draft = self.folder / "短稿.txt"
        draft.write_text("纯灰无影墙，无铅釉，无纹饰，无衬线字。", encoding="utf-8")
        self.check("lint_prop_prompt.py", draft)
        self.check("lint_prop_prompt.py", draft, "--require", "无铅釉", "--exclude", "木纹")
        self.check("lint_prop_prompt.py", draft, "--require", "木纹", code=1)
        self.check("lint_prop_prompt.py", draft, "--exclude", "无纹饰", code=1)
        self.check("lint_prop_prompt.py", draft, "--max-chars", "3", code=1)

    def test_prompt_roundtrip(self):
        self.check("verify_prop_html.py", ROOT / "examples/prop-sheet.html", "--expect", f"p1={PROMPT}")
        page = self.folder / "转义.html"
        source = self.folder / "原文.txt"
        cup = PROMPT.read_text(encoding="utf-8").rstrip("\n")
        self.assertIn(cup, EXAMPLE)
        page.write_text(EXAMPLE.replace(cup, "A &amp; B &lt;片名&gt;"), encoding="utf-8")
        source.write_text("A & B <片名>\n", encoding="utf-8-sig")
        self.check("verify_prop_html.py", page, "--expect", f"p1={source}")
        self.check("verify_prop_html.py", page, "--expect", f"p1={PROMPT}", code=1)

    def test_invalid_targets_and_totals(self):
        page = self.folder / "错位.html"
        for before, after in [
            ("copyPre('p1'", "copyPre('p99'"),
            ("copyText('n1'", "copyText('p1'"),
            ('id="notes"', 'id="n1"'),
            ('href="#notes"', 'href="#missing"'),
            ("本版 1 卡", "本版 2 卡"),
            ("3 个视图", "2 个视图"),
            ("3 个视图", ""),
            ("<td>P-01</td>", "<td>P-07</td>"),
        ]:
            with self.subTest(before=before):
                self.assertIn(before, EXAMPLE)
                page.write_text(EXAMPLE.replace(before, after, 1), encoding="utf-8")
                self.check("verify_prop_html.py", page, code=1)


if __name__ == "__main__":
    unittest.main()
