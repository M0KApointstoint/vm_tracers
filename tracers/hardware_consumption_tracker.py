#!/usr/bin/env python3
"""Print the RAM, CPU and GPU usage of a Docker container, line by line."""

import argparse
import os
import subprocess
import sys
import time

# A GPU client: (PCI address of the GPU, client ID given by its driver).
GpuClient = tuple[str, str]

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

def find_cgroup(pid: int) -> str:
    """Return the directory of the cgroup the process belongs to."""
    # With cgroup v2 the file has a single line: "0::/path/of/the/group".
    with open(f"/proc/{pid}/cgroup") as file:
        line: str = file.read().strip()
    return "/sys/fs/cgroup" + line.removeprefix("0::")

def read_memory(cgroup: str) -> int:
    """Return the memory used by the cgroup in bytes: physical RAM + cache."""
    with open(f"{cgroup}/memory.current") as file:
        return int(file.read())

def read_memory_types(cgroup: str) -> dict[str, int]:
    """Return the memory used by the cgroup in bytes, for each type of memory."""
    # Each line is "TYPE BYTES", e.g. "anon 104857600".
    types: dict[str, int] = {}
    with open(f"{cgroup}/memory.stat") as file:
        for line in file:
            name, value = line.split()
            types[name] = int(value)
    return types

def read_cpu_time(cgroup: str) -> int:
    """Return the CPU time used by the cgroup since it started, in microseconds."""
    # The first line is always "usage_usec NUMBER".
    with open(f"{cgroup}/cpu.stat") as file:
        return int(file.readline().split()[1])

def read_fdinfo(path: str) -> dict[str, str]:
    """Return the fields of a /proc/PID/fdinfo/FD file, e.g. {"drm-driver": "i915"}."""
    # Each line is "NAME:<tab>VALUE".
    fields: dict[str, str] = {}
    with open(path) as file:
        for line in file:
            name, _, value = line.partition(":")
            fields[name] = value.strip()
    return fields

def read_render_times(cgroup: str) -> dict[GpuClient, int]:
    """Return the GPU render time used by each client of the cgroup, in nanoseconds."""
    with open(f"{cgroup}/cgroup.procs") as file:
        pids: list[str] = file.read().split()
    # Several file descriptors, even in different processes, can share one
    # client, so the dictionary keeps each client only once.
    times: dict[GpuClient, int] = {}
    for pid in pids:
        try:
            fds: list[str] = os.listdir(f"/proc/{pid}/fdinfo")
        except OSError:
            continue  # the process just exited
        for fd in fds:
            try:
                fields: dict[str, str] = read_fdinfo(f"/proc/{pid}/fdinfo/{fd}")
            except OSError:
                continue  # the file was just closed, or the process exited
            # Only GPU files have this field; the value is e.g. "203930155104 ns".
            if "drm-engine-render" in fields:
                # Integrated GPUs that are not on PCI have no drm-pdev.
                client: GpuClient = (fields.get("drm-pdev", ""), fields["drm-client-id"])
                times[client] = int(fields["drm-engine-render"].split()[0])
    return times

def render_percent(before: dict[GpuClient, int], now: dict[GpuClient, int],
                   seconds: float) -> float:
    """Return how busy the GPU render engine was between two readings, in percent."""
    # A client that is new since the last reading counts from 0. One that
    # was closed is left out, so the total never goes down.
    used: int = sum(ns - before.get(client, 0) for client, ns in now.items())
    return used / (seconds * 1_000_000_000) * 100

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s [-h | --help] container_id",
    )
    parser.add_argument("container_id", help="name or ID of the container to watch")
    args: argparse.Namespace = parser.parse_args()

    pid: int = find_container_pid(args.container_id)
    cgroup: str = find_cgroup(pid)

    # Logical CPUs of the machine; cpu_count() returns None if it cannot tell.
    cores: int = os.cpu_count() or 1

    print(f"[resources] Watching {args.container_id} (press Ctrl+C to stop)")
    cpu_before: int = read_cpu_time(cgroup)
    gpu_before: dict[GpuClient, int] = read_render_times(cgroup)
    time_before: float = time.monotonic()
    try:
        while True:
            time.sleep(1)
            cpu_now: int = read_cpu_time(cgroup)
            gpu_now: dict[GpuClient, int] = read_render_times(cgroup)
            time_now: float = time.monotonic()
            seconds: float = time_now - time_before
            # CPU time used / time passed, both in microseconds.
            cpu_percent: float = (cpu_now - cpu_before) / (seconds * 1_000_000) * 100
            gpu_percent: float = render_percent(gpu_before, gpu_now, seconds)
            memory: int = read_memory(cgroup)
            types: dict[str, int] = read_memory_types(cgroup)
            print(f"[resources] cpu {cpu_percent:5.1f}% ({cpu_percent / cores:4.1f}% of {cores} cores)"
                  f"   ram {memory / 2**20:7.1f} MiB"
                  f" (anon {types['anon'] / 2**20:.1f} MiB,"
                  f" file {types['file'] / 2**20:.1f} MiB,"
                  f" kernel {types['kernel'] / 2**20:.1f} MiB)"
                  f"   gpu {gpu_percent:5.1f}% (render)")
            cpu_before, gpu_before, time_before = cpu_now, gpu_now, time_now
    except KeyboardInterrupt:
        pass
    # The cgroup directory is deleted when the container stops.
    except FileNotFoundError:
        sys.exit(f"Error: container {args.container_id} stopped.")

main()
