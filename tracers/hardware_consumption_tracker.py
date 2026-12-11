#!/usr/bin/env python3
"""Print the RAM and CPU usage of a Docker container, line by line."""

import argparse

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s [-h | --help] container_id",
    )
    parser.add_argument("container_id", help="name or ID of the container to watch")
    args: argparse.Namespace = parser.parse_args()

    print(f"[resources] container: {args.container_id}")

main()
