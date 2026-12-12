# vm_tracers

Linux VM configurations and tools for observing filesystem activity and Docker
container system calls. Use the tracers on a Linux machine or inside a VM; the
Docker syscall tracer can also run on a host connected to a VM's Docker daemon.

## What's included

| Component | Purpose | Guide |
| --- | --- | --- |
| Lima VM | Ubuntu 24.04 LTS VM with a 4 GiB memory limit and a 60 GiB disk limit | [VM setup](lima/README.md) |
| File watcher | Recursively reports file creation, deletion, moves, size changes, and permission changes through Linux inotify | [File watcher](tracers/README.md) |
| Hardware consumption tracker | Prints the CPU, memory and GPU usage of a Docker container once a second; in progress | [Hardware consumption tracker](tracers/README.md#hardware_consumption_trackerpy) |
| Syscall tracer | Uses a Docker sidecar running `strace` to trace a container and save a syscall summary | [Syscall tracer](syscall_tracer/README.md) |
| AI agent container | Ubuntu 24.04 with OpenCode and a startup pause for attaching the tracers | [Agent test setup](agent/README.md) |
| Container monitor | Starts file and resource trackers together; currently uses placeholders | [Integration guide](#monitor-a-container-with-placeholders) |

Hardware resource consumption tracing is in progress: CPU and memory usage
are reported, GPU usage only for Intel GPUs that use the `i915` driver.

### Monitor a container with placeholders

Task 3 is implemented by `monitor_container.py`. Run it on Linux or macOS with
Python 3.10 or newer:

```bash
python3 monitor_container.py <container-id>
```

It starts two independent processes for the same container ID: the recursive
file tracker slot (task 1) and the RAM/GPU/CPU tracker slot (task 2). Both
currently run explicit **placeholders**. No Docker connection is made, the ID
is not checked against Docker, and no real file events or usage data are
collected. You can use a dummy ID to test the integration flow.

Press **Ctrl+C** to stop both processes. SIGTERM also stops monitoring. If
either tracker exits, even with code 0, the monitor stops the other tracker
and exits with code 1 so that partial monitoring is not silently left running.
Trackers have five seconds to handle SIGINT before remaining processes in
their process groups are killed. The target container is never stopped by
the orchestrator.

When tasks 1 and 2 are ready, select the real scripts (either option can also
be used separately while the other component remains a placeholder):

```bash
sudo python3 monitor_container.py <container-id> \
  --file-tracker /path/to/container_file_tracker.py \
  --resource-tracker tracers/hardware_consumption_tracker.py
```

The integration contract for both scripts is:

- Run as `python3 -u SCRIPT CONTAINER_ID`, using the monitor's Python interpreter.
- Accept the container ID as the first positional argument and validate/access
  the target container themselves.
- Stay running while monitoring; write events/metrics to stdout and errors to
  stderr. Both streams are inherited by the monitor, so output appears in the
  same terminal. Include a component label in output to distinguish the streams.
- Handle SIGINT to release resources and exit. Keep child processes in the
  inherited process group so the monitor can clean them up.

Relative script paths are resolved from the current working directory. Default
placeholder paths are resolved from the repository, so the monitor can be
started from any directory. The existing `tracers/file_watcher.py` takes a
directory, not a container ID; task 1 must provide the container-aware script
before it can be used here. The syscall tracer is separate from these two slots.

## Get started

Clone the repository and enter it:

```bash
git clone https://github.com/open-crs/vm_tracers.git
cd vm_tracers
```

All commands below start from the repository root unless stated otherwise.
Both tracers use only the Python standard library; no Python packages need to
be installed.

### Watch files on Linux

Requires Linux and Python 3.10 or newer. Run this on the Linux machine whose
files you want to observe:

```bash
mkdir -p /tmp/vm-tracers-demo
python3 tracers/file_watcher.py /tmp/vm-tracers-demo
```

In a second terminal on the same machine, create a file:

```bash
echo hello > /tmp/vm-tracers-demo/example.txt
```

The watcher prints events with paths relative to the watched directory:

```text
Watching /tmp/vm-tracers-demo (press Ctrl+C to stop)
created      example.txt
```

Further writes, permission changes, moves, and deletions are reported as they
happen. Press **Ctrl+C** to stop. See the [file watcher guide](tracers/README.md)
for more examples and limitations.

### Trace a Docker container

Requires Python 3, the Docker CLI, and access to a running Docker daemon with
Linux containers. The daemon can be local or remote. The target container must
already be running; use its name or ID:

```bash
docker ps
python3 syscall_tracer/tracers/syscall_tracer.py <container-name-or-id>
```

On its first run, the script builds `strace-sidecar:latest` from Alpine 3.20
and installs `strace` in it, which requires internet access from the build
environment. Later runs reuse that image. The target container does not need
`strace` installed.

Press **Ctrl+C** to detach and stop tracing. The target container keeps running.
Each run writes the raw trace and a summary of syscall counts, errors, and
percentages to:

```text
syscall_tracer/reports/<container-name>_<YYYY-MM-DD_HH-MM-SS>.log
```

The reports directory is created automatically next to the syscall tracer's
README, regardless of the working directory. The summary is also printed in
the terminal. See the [syscall tracer guide](syscall_tracer/README.md) for
Docker setup, a sample workload, and remote daemon usage.

### Create a Linux VM with Lima

If you need a Linux environment, install Lima 2.0 or newer and start the
included Ubuntu VM:

```bash
limactl start --name=ubuntu-vm ./lima/ubuntu-vm.yaml
limactl shell ubuntu-vm
```

Inside the VM, clone the repository into a writable directory and run the
tracers there. Docker must be installed separately for syscall tracing; the
VM configuration does not provision it. Lima's default home-directory mount
is read-only, so running the syscall tracer from that mount will prevent it
from saving reports.

From the host, stop the VM while keeping its disk:

```bash
limactl stop ubuntu-vm
```

See the [Lima guide](lima/README.md) for host requirements, VM removal, and
troubleshooting.

## Tests

From the repository root, run:

```bash
python3 -B -m unittest discover -s tests -v
```

The monitor integration tests require Python 3.10 or newer on Linux or macOS.
They use placeholders and temporary tracker scripts, so Docker and a running
container are not required. They check argument validation, forwarding the
container ID, shutdown on Ctrl+C/SIGTERM, and cleanup when a tracker exits.

GitHub Actions runs the same tests on every push and pull request, on Linux
and macOS with Python 3.10 and 3.14. Separate Linux jobs compile all Python
sources, run Ruff, and build the agent image from the root Dockerfile. The
Python tools use only the standard library, so no runtime dependencies need
to be installed. The Docker job requires network access to download base
images and install packages; it builds the image without publishing it.

To run the additional Python checks locally:

```bash
python3 -m compileall -q monitor_container.py tracers syscall_tracer tests
python3 -m pip install ruff==0.14.8
ruff check .
```

See the `Tests` workflow in the repository's Actions tab for results. Once
the workflow is on the default branch, it can also be started manually with
**Run workflow**.

## Limitations

- The file watcher requires Linux inotify. It does not follow symbolic links
  to directories, and rapid changes or a full kernel event queue can cause
  events to be merged or missed. Restart it if the watched root directory is
  renamed or moved.
- The syscall tracer attaches to PID 1 and follows children created after
  attachment. It misses existing children and processes started with
  `docker exec`; containers using `--init` are not traced correctly.
- The sidecar runs with `SYS_PTRACE` and `seccomp=unconfined`. Docker must allow
  those options. `strace` adds noticeable overhead, so its output is intended
  for behavior analysis rather than performance measurement.

## License

[MIT](LICENSE).
