#!/usr/bin/env python3
"""Print the RAM and CPU usage of a Docker container, line by line."""

import argparse
import subprocess
import sys

def find_container(container: str) -> str:
    """Return the full ID of a running container, or exit with an error."""
    result: subprocess.CompletedProcess[str] = subprocess.run(
        ["docker", "inspect", "--type", "container",
         "--format", "{{.Id}} {{.State.Running}}", container],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"Error: docker inspect failed: {result.stderr.strip()}")
    full_id, running = result.stdout.split()
    if running != "true":
        sys.exit(f"Error: container {container} is not running.")
    return full_id

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s [-h | --help] container_id",
    )
    parser.add_argument("container_id", help="name or ID of the container to watch")
    args: argparse.Namespace = parser.parse_args()

    full_id: str = find_container(args.container_id)
    print(f"[resources] container: {full_id}")

main()
