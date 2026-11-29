#!/usr/bin/env bash
set -euo pipefail

if [[ "${TRACE_WAIT:-0}" == "1" ]]; then
    printf '%s\n' 'Waiting for tracing. Attach the syscall tracer, then press Enter here to start OpenCode.'
    # Stay as PID 1 until the tracer attaches; exec preserves that PID below.
    trap 'exit 0' TERM INT
    IFS= read -r _
fi

# Keep the server and tool processes under the traced process tree.
exec opencode --standalone "$@"
