import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from memoryport.cli import main


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pack = str(self.root / "mypack")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(list(argv))
        return code, out.getvalue()

    def test_full_flow(self):
        code, _ = self.run_cli("init", self.pack, "--name", "我的记忆")
        self.assertEqual(code, 0)
        code, out = self.run_cli(
            "add", self.pack, "喜欢", "像素艺术", "-c", "preferences", "-t", "美术,像素"
        )
        self.assertEqual(code, 0)
        self.assertIn("喜欢 像素艺术", out)
        code, out = self.run_cli("list", self.pack)
        self.assertIn("像素艺术", out)
        code, out = self.run_cli("search", self.pack, "像素")
        self.assertIn("像素艺术", out)
        code, out = self.run_cli("validate", self.pack)
        self.assertEqual(code, 0)
        self.assertIn("校验通过", out)

    def test_export_and_import_prompt_to_file(self):
        self.run_cli("init", self.pack)
        self.run_cli("add", self.pack, "时区北京时间", "-c", "facts")
        export_file = self.root / "export.md"
        code, _ = self.run_cli("export", self.pack, "-o", str(export_file))
        self.assertEqual(code, 0)
        self.assertIn("时区北京时间", export_file.read_text(encoding="utf-8"))
        prompt_file = self.root / "prompt.md"
        code, _ = self.run_cli(
            "import-prompt", self.pack, "--platform", "chatgpt",
            "-o", str(prompt_file),
        )
        self.assertEqual(code, 0)
        self.assertIn("时区北京时间", prompt_file.read_text(encoding="utf-8"))

    def test_merge_cli(self):
        other = str(self.root / "other")
        merged = str(self.root / "merged")
        self.run_cli("init", self.pack)
        self.run_cli("init", other)
        self.run_cli("add", self.pack, "共同记忆", "-c", "facts")
        self.run_cli("add", other, "共同记忆", "-c", "facts")
        self.run_cli("add", other, "另一条", "-c", "facts")
        code, out = self.run_cli("merge", self.pack, other, "-o", merged)
        self.assertEqual(code, 0)
        self.assertIn("共 2 条", out)
        self.assertIn("去掉重复 1 条", out)

    def test_validate_failure_exit_code(self):
        code, _ = self.run_cli("validate", str(self.root / "missing"))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
