syscall_tracer.py - syscall tracing for a Docker container.

Usage:
    python3 syscall_tracer.py <container_id>

Ctrl+C stops tracing. All output (trace and summary) is saved to
`syscall_tracer/reports/<container-name>_<YYYY-MM-DD_HH-MM-SS>.log`
(path relative to the project root), regardless of the directory from which
the script is started.

How it works: a sidecar container running strace shares the target container's
PID namespace (--pid=container:<id>) and runs `strace -f -tt -p 1` to trace the
main process and children created after attachment.
This works with either a local Docker daemon or one running inside a VM
(DOCKER_HOST=ssh://user@vm or `docker context use <vm>`).
