#!/usr/bin/env python3
"""Run the file and resource trackers together for one container."""

import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
PLACEHOLDER = ROOT / "tracers" / "container_tracker_placeholder.py"


def tracker_command(component: str, script: Path | None, container_id: str) -> list[str]:
    if script is not None:
        return [sys.executable, "-u", str(script), container_id]
    return [sys.executable, "-u", str(PLACEHOLDER), "--component", component, container_id]


def stop_trackers(processes: list[tuple[str, subprocess.Popen]]) -> None:
    # Separate process groups let us also stop subprocesses launched by a tracker.
    for _, process in processes:
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 5
    for _, process in processes:
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            pass
    # Clean up any remaining descendants too, even if their parent has exited.
    for _, process in processes:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("container_id", help="ID of the container to monitor")
    parser.add_argument("--file-tracker", type=Path, help="Python file tracker script")
    parser.add_argument("--resource-tracker", type=Path, help="Python RAM/GPU/CPU tracker script")
    args = parser.parse_args()
    if not args.container_id.strip() or args.container_id.startswith("-"):
        parser.error("container_id must be nonempty and must not start with '-'")
    for script in (args.file_tracker, args.resource_tracker):
        if script is not None and not script.is_file():
            parser.error(f"tracker script does not exist: {script}")

    stopping = False

    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True

    previous_handlers = {
        sig: signal.signal(sig, request_stop) for sig in (signal.SIGINT, signal.SIGTERM)
    }
    processes = []
    try:
        print(f"Monitoring container {args.container_id}. Press Ctrl+C to stop.", flush=True)
        for component, script in (("files", args.file_tracker), ("resources", args.resource_tracker)):
            if stopping:
                break
            mode = "PLACEHOLDER (no real data)" if script is None else str(script)
            print(f"[{component}] Starting {mode}", flush=True)
            process = subprocess.Popen(
                tracker_command(component, script, args.container_id),
                start_new_session=True,
            )
            processes.append((component, process))
        while not stopping:
            for component, process in processes:
                code = process.poll()
                if code is not None:
                    print(f"[{component}] Tracker exited with code {code}; stopping monitoring.",
                          file=sys.stderr, flush=True)
                    return 1
            time.sleep(0.1)
        return 0
    except OSError as error:
        print(f"Error starting trackers: {error}", file=sys.stderr)
        return 1
    finally:
        stop_trackers(processes)
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)
        print("Monitoring stopped.", flush=True)


if __name__ == "__main__":
    sys.exit(main())
