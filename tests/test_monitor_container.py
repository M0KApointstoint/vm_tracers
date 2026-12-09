"""Exercise the monitor CLI and child process lifecycle without Docker."""

from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest


MONITOR = Path(__file__).resolve().parents[1] / "monitor_container.py"


class MonitorTests(unittest.TestCase):
    def run_monitor(self, *args):
        return subprocess.run([sys.executable, str(MONITOR), *args],
                              capture_output=True, text=True, timeout=10)

    def test_requires_container_id(self):
        self.assertEqual(self.run_monitor().returncode, 2)

    def test_missing_script_fails_before_starting(self):
        result = self.run_monitor("example", "--file-tracker", "/missing/tracker.py")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Starting", result.stdout)

    def test_placeholders_stop_on_interrupt_and_termination(self):
        for stop_signal in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=stop_signal):
                self.check_shutdown(stop_signal)

    def check_shutdown(self, stop_signal, extra_args=(), ready="no events or metrics", count=2):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "output.txt"
            with output_path.open("w") as output:
                process = subprocess.Popen(
                    [sys.executable, str(MONITOR), "test-container", *extra_args],
                    stdout=output, stderr=subprocess.STDOUT, cwd=directory,
                )
                try:
                    deadline = time.monotonic() + 5
                    while output_path.read_text().count(ready) < count:
                        if process.poll() is not None or time.monotonic() >= deadline:
                            self.fail(output_path.read_text())
                        time.sleep(0.02)
                    process.send_signal(stop_signal)
                    self.assertEqual(process.wait(timeout=8), 0)
                finally:
                    if process.poll() is None:
                        process.send_signal(signal.SIGTERM)
                        process.wait(timeout=8)
            return output_path.read_text()

    def test_real_scripts_receive_id_and_both_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "tracker with spaces.py"
            script.write_text(
                "import signal, sys, threading\n"
                "stopped = threading.Event()\n"
                "signal.signal(signal.SIGINT, lambda *_: stopped.set())\n"
                "print('READY ' + sys.argv[1], flush=True)\n"
                "stopped.wait()\n"
                "print('CLEANED', flush=True)\n"
            )
            output = self.check_shutdown(
                signal.SIGINT,
                ("--file-tracker", str(script), "--resource-tracker", str(script)),
                ready="READY test-container",
            )
            self.assertEqual(output.count("CLEANED"), 2)
            self.assertNotIn("PLACEHOLDER", output)

    def test_tracker_exit_stops_peer(self):
        with tempfile.TemporaryDirectory() as directory:
            failing = Path(directory) / "exit.py"
            peer = Path(directory) / "peer.py"
            marker = Path(directory) / "ready"
            peer.write_text(
                "import signal, threading\n"
                "from pathlib import Path\n"
                "stopped = threading.Event()\n"
                "signal.signal(signal.SIGINT, lambda *_: stopped.set())\n"
                f"Path({str(marker)!r}).touch()\n"
                "stopped.wait()\n"
                "print('PEER STOPPED', flush=True)\n"
            )
            # Wait for the peer before exiting, so cleanup is checked reliably.
            failing.write_text(
                f"from pathlib import Path\nimport time, sys\n"
                f"while not Path({str(marker)!r}).exists(): time.sleep(0.01)\n"
                "sys.exit(3)\n"
            )
            result = self.run_monitor("example", "--file-tracker", str(failing),
                                      "--resource-tracker", str(peer))
            self.assertEqual(result.returncode, 1)
            self.assertIn("code 3", result.stderr)
            self.assertIn("PEER STOPPED", result.stdout)


if __name__ == "__main__":
    unittest.main()
