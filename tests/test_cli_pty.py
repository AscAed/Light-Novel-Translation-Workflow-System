import os
import subprocess
import sys
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux PTY smoke test")
class UnifiedCliPtyTests(unittest.TestCase):
    def test_narrow_tui_exits_and_restores_terminal_state(self):
        import fcntl
        import pty
        import select
        import struct
        import termios

        master_fd, slave_fd = pty.openpty()
        original_attributes = termios.tcgetattr(slave_fd)
        fcntl.ioctl(
            slave_fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", 16, 42, 0, 0),
        )
        original_size = (16, 42, 0, 0)
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        environment.setdefault("TERM", "xterm-256color")
        process = subprocess.Popen(
            [sys.executable, str(ROOT / "run_translator.py")],
            cwd=ROOT,
            env=environment,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
        )
        output = bytearray()
        end_sent = False
        deadline = time.monotonic() + 15

        try:
            while process.poll() is None and time.monotonic() < deadline:
                readable, _, _ = select.select([master_fd], [], [], 0.1)
                if not readable:
                    continue
                try:
                    chunk = os.read(master_fd, 8192)
                except OSError:
                    break
                output.extend(chunk)
                if (
                    not end_sent
                    and b"Type to filter" in output
                    and "配置 API 池".encode("utf-8") in output
                ):
                    os.write(master_fd, b"\x1b[F\r")
                    end_sent = True

            try:
                return_code = process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                self.fail("TUI did not exit after End and Enter.")

            self.assertTrue(
                end_sent,
                output.decode("utf-8", errors="replace"),
            )
            self.assertEqual(return_code, 0, output.decode("utf-8", errors="replace"))
            self.assertIn("退出".encode("utf-8"), output)
            self.assertEqual(termios.tcgetattr(slave_fd), original_attributes)
            size = struct.unpack(
                "HHHH",
                fcntl.ioctl(slave_fd, termios.TIOCGWINSZ, b"\0" * 8),
            )
            self.assertEqual(size, original_size)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(master_fd)
            os.close(slave_fd)


if __name__ == "__main__":
    unittest.main()
