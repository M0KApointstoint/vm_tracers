# Ubuntu AI agent test container

The root [Dockerfile](../Dockerfile) installs OpenCode in Ubuntu 24.04, together
with Git, Python 3, curl, ripgrep, and the project's file watcher. It runs as
the unprivileged `ubuntu` user in `/workspace`.

## Build and run

From the repository root:

```bash
docker build -t vm-tracers-agent .
docker run --rm -it --name vm-agent vm-tracers-agent
```

The build downloads the latest `@opencode/cli` release. To use a specific
published version, add `--build-arg OPENCODE_VERSION=<version>` to the build.
Check the installed version without opening the agent:

```bash
docker run --rm --entrypoint opencode vm-tracers-agent --version
```

In OpenCode, use `/connect` to connect a model provider and `/models` to select
a model. OpenCode is open source; model access depends on the selected provider.
Choose an available free model or connect your own account. This image does
not include credentials or a paid model subscription. See the official
[installation](https://opencode.ai/docs/),
[provider](https://opencode.ai/docs/providers/), and
[model](https://opencode.ai/docs/models/) documentation.

The container needs network access for hosted models. Files and login state
are lost when a container started with `--rm` is removed. For repeat sessions,
omit `--rm` and use `docker start -ai vm-agent` to return to the same container.

## Test both tracers

Use separate terminals connected to the same Docker daemon. The file watcher
runs inside the Linux container, so this also works when the Docker client
runs on macOS. No host directory mount is required.

### 1. Start the container with the agent paused

```bash
docker run -dit --name vm-agent -e TRACE_WAIT=1 vm-tracers-agent
```

Do not add `--init`. The entrypoint waits as PID 1 until you press Enter;
it then replaces itself with OpenCode. OpenCode uses `--standalone` so its
server and tool processes start under the traced process tree.

### 2. Attach the syscall tracer

From the repository root in another terminal:

```bash
python3 syscall_tracer/tracers/syscall_tracer.py vm-agent
```

Wait until `strace` reports that it has attached to process 1 before starting
OpenCode. The first run may take longer while the sidecar image builds.

### 3. Start the file watcher

In another terminal:

```bash
docker exec -it vm-agent python3 -u /opt/vm-tracers/file_watcher.py /workspace
```

This watcher observes changes in `/workspace`. The watcher itself is launched
with `docker exec` and is outside the syscall tracer's process tree.

### 4. Start the agent and generate activity

In another terminal:

```bash
docker attach vm-agent
```

Press **Enter** to release the startup pause. Connect a provider, select a
model, then send a small prompt such as:

> Create hello.py in /workspace that prints hello, run it with python3, then
> rename it to greeting.py. Run each step as a separate command.

Approve tool actions if prompted. The watcher should report file creation and
the rename (`moved away` / `moved in`). The syscall trace should include the
agent's file operations and child processes. Exact events and calls vary by
model and agent behavior.

For a model-independent check, start a fresh container with Bash as PID 1:

```bash
docker run -dit --name vm-agent-smoke --entrypoint bash vm-tracers-agent
```

Attach the syscall tracer and file watcher as above, replacing `vm-agent` with
`vm-agent-smoke`. Then run `docker attach vm-agent-smoke` and type:

```bash
printf 'hello\n' > example.txt
chmod 600 example.txt
mv example.txt renamed.txt
cat renamed.txt
rm renamed.txt
```

Run each line separately so the watcher can observe intermediate changes.
This checks the tracing setup without model credentials; use the OpenCode
session to check actual agent activity.

### 5. Stop and inspect

Press **Ctrl+C** in the tracer terminal to stop tracing and save the report
under `syscall_tracer/reports/`. Press **Ctrl+C** in the watcher terminal to
stop the watcher. In an attached container terminal, **Ctrl+P, Ctrl+Q** detaches
without stopping the container.

Remove the test containers when finished (this deletes their workspace and
login state):

```bash
docker rm -f vm-agent
# Only if you also ran the model-independent check:
docker rm -f vm-agent-smoke
```
