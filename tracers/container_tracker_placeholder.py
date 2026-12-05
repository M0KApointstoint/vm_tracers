#!/usr/bin/env python3
"""Keep a tracker slot running until the actual implementation is available."""

import argparse
import signal
import threading


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", choices=("files", "resources"), required=True)
    parser.add_argument("container_id")
    args = parser.parse_args()
    stopped = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda signum, frame: stopped.set())

    # TODO: Replace this process with the container-aware recursive file tracker
    # or the RAM/GPU/CPU tracker. Neither task is implemented by this placeholder.
    print(f"[{args.component}] PLACEHOLDER for container {args.container_id}: "
          "waiting for implementation; no events or metrics are collected.", flush=True)
    stopped.wait()
    print(f"[{args.component}] Placeholder stopped.", flush=True)


if __name__ == "__main__":
    main()
