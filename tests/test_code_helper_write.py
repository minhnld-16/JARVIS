import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plugins import code_helper as helper


class CodeHelperWriteTests(unittest.TestCase):
    def test_log_request_saves_exact_markdown_at_file_path(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "bao-cao-egs.md"
            content = "# EGS (Escrow Gig-Shift)\n\nTiếng Việt\n"
            with patch.object(helper, "_get_gemini") as model:
                result = helper.run({"action": "write", "file_path": str(target),
                                     "code": content, "language": "markdown",
                                     "description": "Tạo báo cáo"})
            model.assert_not_called()
            self.assertEqual(target.read_bytes(), content.encode("utf-8"))
            self.assertIn(str(target), result)

    def test_output_path_wins_and_content_alias_preserves_whitespace(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.md"
            other = Path(folder) / "ignored.md"
            result = helper.run({"action": "write", "output_path": str(target),
                                 "file_path": str(other), "content": "  text\r\n"})
            self.assertEqual(target.read_bytes(), b"  text\r\n")
            self.assertFalse(other.exists())
            self.assertIn(str(target), result)

    def test_markdown_default_extension(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(helper, "_save_dir", return_value=Path(folder)):
                result = helper.run({"action": "write", "language": "markdown",
                                     "code": "# Report"})
            target = Path(folder) / f"{helper.APP_ID.lower()}_code.md"
            self.assertTrue(target.is_file())
            self.assertIn(str(target), result)

    def test_write_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as folder:
            result = helper.run({"action": "write", "file_path": folder, "code": "x"})
            self.assertTrue(result.startswith("Could not save:"), result)

    def test_generated_write_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(helper, "_get_gemini") as model:
                model.return_value.generate_content.return_value.text = "# Report"
                result = helper.run({"action": "write", "file_path": folder,
                                     "description": "Generate report"})
            self.assertTrue(result.startswith("Could not generate code:"), result)
            self.assertNotIn("Code written.", result)

    def test_readback_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(Path, "read_bytes", return_value=b"wrong"):
                result = helper.run({"action": "write", "file_path": str(Path(folder) / "a.md"),
                                     "code": "# Report"})
            self.assertTrue(result.startswith("Could not save:"), result)


if __name__ == "__main__":
    unittest.main()
