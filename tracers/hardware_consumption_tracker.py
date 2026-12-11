#!/usr/bin/env python3
"""Print the RAM and CPU usage of a Docker container, line by line."""

import argparse
import subprocess
import sys

def find_container_pid(container: str) -> int:
    """Return the PID of the container's main process, or exit with an error."""
    result: subprocess.CompletedProcess[str] = subprocess.run(
        ["docker", "inspect", "--type", "container", "--format", "{{.State.Pid}}", container],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"Error: docker inspect failed: {result.stderr.strip()}")
    pid: int = int(result.stdout)
    # Docker reports PID 0 for a container that is not running.
    if pid == 0:
        sys.exit(f"Error: container {container} is not running.")
    return pid

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s [-h | --help] container_id",
    )
    parser.add_argument("container_id", help="name or ID of the container to watch")
    args: argparse.Namespace = parser.parse_args()

    pid: int = find_container_pid(args.container_id)
    print(f"[resources] container: {args.container_id}, main process: {pid}")

main()
