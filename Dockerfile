FROM node:24-bookworm-slim AS node

FROM ubuntu:24.04

ARG OPENCODE_VERSION=latest

ENV DEBIAN_FRONTEND=noninteractive \
    TERM=xterm-256color \
    COLORTERM=truecolor

# Keep Ubuntu as the runtime distribution, with Node for the official npm installer.
COPY --from=node /usr/local/ /usr/local/
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       bash ca-certificates curl git libatomic1 libstdc++6 python3 ripgrep \
    && rm -rf /var/lib/apt/lists/* \
    && npm install --global "@opencode/cli@${OPENCODE_VERSION}" \
    && npm cache clean --force \
    && opencode --version \
    && install -d -o ubuntu -g ubuntu /workspace

COPY --chmod=755 agent/entrypoint.sh /usr/local/bin/agent-entrypoint
COPY tracers/file_watcher.py /opt/vm-tracers/file_watcher.py

USER ubuntu
WORKDIR /workspace

ENTRYPOINT ["agent-entrypoint"]
