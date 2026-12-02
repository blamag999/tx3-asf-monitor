import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cmdlog


class CmdlogTest(unittest.TestCase):
    def test_redact_secrets(self):
        samples = [
            ("curl -H 'Authorization: Bearer my-secret-jwt' https://example.com", "my-secret-jwt"),
            ("curl -H 'Cookie: tx3_session=abc123def; theme=dark'", "abc123def"),
            ("Set-Cookie: session_id=xyz987; HttpOnly", "xyz987"),
            ("KEY_API_SECRET=supersecret123 KEY_OTHER=\"quotedsecret\"", "supersecret123"),
            ("KEY_OTHER=\"quotedsecret\"", "quotedsecret"),
            ("python script.py --password=mypass --token mytok", "mypass"),
            ("python script.py --password=mypass --token mytok", "mytok"),
            ("https://admin:hunter2@panel.local/api", "hunter2"),
            ("pass = rcloneobscuredpass\ntoken = {\"access_token\":\"ya29.secret\",\"expiry\":\"2026\"}", "rcloneobscuredpass"),
            ("pass = rcloneobscuredpass\ntoken = {\"access_token\":\"ya29.secret\",\"expiry\":\"2026\"}", "ya29.secret"),
            ("ghp_1234567890abcdef123456", "ghp_1234567890abcdef123456"),
        ]
        for raw, secret in samples:
            redacted = cmdlog.redact(raw)
            self.assertNotIn(secret, redacted, f"Secret leaked in: {redacted}")
            self.assertIn("[REDACTED]", redacted)

    def test_record_read_filter_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_dir = Path(tmp)
            e1 = cmdlog.record(
                action="backup",
                command="rclone copy /data remote: --password=secretpass",
                status="succeeded",
                exit_code=0,
                duration_ms=120,
                output="A" * 5000,
                job_id="job-1",
                log_dir=log_dir,
            )
            e2 = cmdlog.record(
                action="update",
                command="curl -H 'Authorization: Bearer topsecret' https://x",
                status="failed",
                exit_code=1,
                duration_ms=45,
                output="Cookie: tx3_session=secretcookie\nerror occurred",
                job_id="job-2",
                log_dir=log_dir,
            )

            self.assertNotIn("secretpass", e1["command"])
            self.assertLessEqual(len(e1["output"]), cmdlog.MAX_OUTPUT_CHARS)
            self.assertTrue(e1["output"].endswith("...[truncated]"))
            self.assertNotIn("topsecret", e2["command"])
            self.assertNotIn("secretcookie", e2["output"])

            all_logs = cmdlog.read_logs(errors_only=False, limit=10, log_dir=log_dir)
            self.assertEqual(all_logs["total"], 2)
            self.assertEqual([e["action"] for e in all_logs["entries"]], ["update", "backup"])

            err_logs = cmdlog.read_logs(errors_only=True, limit=10, log_dir=log_dir)
            self.assertEqual(err_logs["total"], 1)
            self.assertEqual(err_logs["entries"][0]["job_id"], "job-2")

            limited = cmdlog.read_logs(errors_only=False, limit=1, log_dir=log_dir)
            self.assertEqual(limited["total"], 2)
            self.assertEqual(len(limited["entries"]), 1)

            exported = cmdlog.export_text(errors_only=True, log_dir=log_dir)
            lines = [json.loads(line) for line in exported.strip().splitlines()]
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["action"], "update")
            self.assertNotIn("topsecret", exported)

    def test_invalid_status_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                cmdlog.record("test", "echo hi", "unknown", log_dir=tmp)

    def test_rotation_1mib_and_max_3_rotated(self):
        self.assertEqual(cmdlog.MAX_BYTES, 1048576)
        self.assertEqual(cmdlog.MAX_ROTATED, 3)

        with tempfile.TemporaryDirectory() as tmp:
            log_dir = Path(tmp)
            # Use a smaller max_bytes in test to verify rotation mechanics quickly,
            # and also verify default MAX_BYTES is 1048576.
            payload = "X" * 3500
            for i in range(12):
                cmdlog.record(
                    action="rot",
                    command=f"cmd-{i}",
                    status="succeeded",
                    exit_code=0,
                    output=payload,
                    log_dir=log_dir,
                    max_bytes=4096,
                    max_rotated=3,
                )

            self.assertTrue((log_dir / "commands.jsonl").exists())
            self.assertTrue((log_dir / "commands.jsonl.1").exists())
            self.assertTrue((log_dir / "commands.jsonl.2").exists())
            self.assertTrue((log_dir / "commands.jsonl.3").exists())
            self.assertFalse((log_dir / "commands.jsonl.4").exists())

            logs = cmdlog.read_logs(limit=20, log_dir=log_dir)
            self.assertEqual(logs["entries"][0]["command"], "cmd-11")
            self.assertGreaterEqual(logs["total"], 4)

    def test_cli_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"TX3_PANEL_LOG_DIR": tmp}):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cmdlog.main([
                        "log",
                        "--action", "backup",
                        "--status", "succeeded",
                        "--exit-code", "0",
                        "--duration-ms", "250",
                        "--command", "backup.sh --password=abc",
                    ])
                self.assertEqual(rc, 0)
                out = json.loads(buf.getvalue())
                self.assertEqual(out["action"], "backup")
                self.assertNotIn("abc", out["command"])
                self.assertTrue((Path(tmp) / "commands.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
