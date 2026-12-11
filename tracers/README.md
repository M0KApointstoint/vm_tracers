## hardware_consumption_tracker.py

Prints, once a second, how much CPU, memory and GPU a running Docker
container uses. The CPU and memory are read from the container's cgroup,
the files in which the Linux kernel counts the resources used by a group
of processes. The GPU is read from `/proc/PID/fdinfo`, where the GPU driver
reports the time each process used. It needs nothing beyond Python and the
Docker CLI.

### Requirements

- Linux with cgroup v2: `stat -fc %T /sys/fs/cgroup` prints `cgroup2fs`
- Python 3.10 or newer
- Docker, on the same machine as the tracker
- Access to Docker: run the tracker with `sudo`
- For the GPU: an Intel GPU that uses the `i915` driver, given to the
  container with `--device /dev/dri`. `lsmod | grep '^i915 '` shows whether
  the driver is in use.

### Usage

From `~/vm_tracers/tracers`:

```console
$ sudo ./hardware_consumption_tracker.py CONTAINER
```

`CONTAINER` is the name or ID of a running container. Press Ctrl+C to stop.

### Output

Each line shows the usage during the last second, for example:

```console
[resources] cpu 199.9% (16.7% of 12 cores)   ram     0.8 MiB (anon 0.2 MiB, file 0.0 MiB, kernel 0.6 MiB)   gpu   0.0% (render)
```

- `cpu`: CPU time used by the container during the last second, as a
  percentage of one core: 100% is one whole core. In parentheses, the same
  usage as a share of all the logical CPUs of the machine; with
  hyperthreading, each physical core counts as two.
- `ram`: all the memory used by the container, read from `memory.current`.
  It is `anon` + `file` + `kernel`, plus a few small types such as socket
  buffers. 1 MiB is 1024 × 1024 bytes.
- `anon`: memory with no file behind it: the heap (`malloc`), the stacks,
  `.bss`, and `.data` once it is written to. When RAM runs out, it can only
  be moved to swap.
- `file`: the page cache: contents of files the container read or wrote,
  including the code of its programs and libraries (`.text`), and shared
  memory. When RAM runs out, the kernel frees it and reads it from disk
  again if needed.
- `kernel`: memory the kernel uses for the container's processes, such as
  page tables and kernel stacks.
- `gpu`: how much of the last second the GPU's render engine, which runs 3D
  and compute work, spent on the container: 100% is busy the whole second.

The three memory types are read from `memory.stat`. A page used by several
containers is counted only once, for the container that used it first.

An integrated GPU has no memory of its own: its buffers are pages of RAM,
and they are counted in `ram`, mostly as `file`.

### Example

Terminal 1, from `~/vm_tracers/tracers`, start a test container that only
waits for 10 minutes, then watch it:

```console
$ sudo docker run -d --name test-tracker alpine sleep 600
$ sudo ./hardware_consumption_tracker.py test-tracker
[resources] Watching test-tracker (press Ctrl+C to stop)
[resources] cpu   0.0% ( 0.0% of 12 cores)   ram     0.4 MiB (anon 0.0 MiB, file 0.0 MiB, kernel 0.4 MiB)   gpu   0.0% (render)
```

Terminal 2, keep one CPU core busy inside the container:

```console
$ sudo docker exec -d test-tracker sh -c 'while :; do :; done'
```

Terminal 1 now shows about 100%, a whole core:

```console
[resources] cpu 100.0% ( 8.3% of 12 cores)   ram     0.6 MiB (anon 0.1 MiB, file 0.0 MiB, kernel 0.5 MiB)   gpu   0.0% (render)
```

Terminal 2, stop the container. This takes about 10 seconds, because
`sleep` ignores the stop signal and Docker waits before killing it:

```console
$ sudo docker stop test-tracker
```

The tracker exits:

```console
Error: container test-tracker stopped.
```

Then remove the test container:

```console
$ sudo docker rm test-tracker
```

### Example with the GPU

The GPU is loaded with `clpeak`, a benchmark that runs OpenCL programs.
It uses rusticl, the OpenCL driver of Mesa, because Intel's own OpenCL
driver from Ubuntu 24.04 finds no GPU on recent kernels.

Terminal 2, start a test container that can use the GPU and install
`clpeak` in it:

```console
$ sudo docker run -d --name test-gpu --device /dev/dri ubuntu:24.04 sleep 3600
$ sudo docker exec test-gpu sh -c 'apt-get update && apt-get install -y clpeak mesa-opencl-icd'
```

Terminal 1, from `~/vm_tracers/tracers`, watch it:

```console
$ sudo ./hardware_consumption_tracker.py test-gpu
```

Terminal 2, run the benchmark. rusticl is turned off by default;
`RUSTICL_ENABLE=iris` turns it on for Intel GPUs:

```console
$ sudo docker exec -e RUSTICL_ENABLE=iris test-gpu clpeak
```

While it computes, terminal 1 shows the render engine almost always busy:

```console
[resources] cpu   3.8% ( 0.3% of 12 cores)   ram  2220.6 MiB (anon 642.7 MiB, file 1552.8 MiB, kernel 24.1 MiB)   gpu  92.9% (render)
[resources] cpu   3.5% ( 0.3% of 12 cores)   ram  2220.6 MiB (anon 642.7 MiB, file 1552.8 MiB, kernel 24.1 MiB)   gpu  93.3% (render)
```

Then stop the tracker with Ctrl+C and remove the test container:

```console
$ sudo docker rm -f test-gpu
```

### Limitations

- The `ram` total includes the page cache (`file`), which the kernel frees
  when RAM is needed, so it is higher than the memory shown by Ubuntu's
  System Monitor. `anon` is the closest to it.
- A CPU limit set with `docker run --cpus` is not shown. A container
  limited to 2 CPUs never goes above 200%, but the share in parentheses
  is still out of all the CPUs of the machine.
- The CPU and GPU usage are averaged over each second, so short spikes are
  smoothed.
- Only Intel GPUs that use the `i915` driver are supported. Other GPUs
  always show 0.0%: AMD names its engines differently, Intel's newer `xe`
  driver counts GPU cycles instead of time, and NVIDIA's own driver does not
  report anything in `fdinfo`.
- Only the render engine is shown. Work done on the other engines, such as
  decoding or encoding video, is not counted.
- If the container uses several GPUs, their usage is added together, so it
  can go above 100%.
- GPU memory is not shown on its own.
- Only cgroup v2 is supported. On systems that still use cgroup v1 the
  tracker cannot find the container's cgroup.
- The tracker reads the cgroup files directly, so it must run on the
  machine where the container runs. It does not work with a remote Docker
  daemon or with Docker Desktop, where containers run in a hidden VM.
