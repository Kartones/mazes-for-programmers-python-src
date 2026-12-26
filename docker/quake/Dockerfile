# ericw-tools only ships x86-64 Linux binaries
FROM --platform=linux/amd64 python:3.15-slim

LABEL title "Mazes-for-programmers-Python-src-quake"
LABEL maintainer "Diego / Kartones"
LABEL url "https://kartones.net"

ARG uid=1000
ARG gid=1000
ARG ericw_tools_url=https://github.com/ericwa/ericw-tools/releases/download/v0.18.2-rc1/ericw-tools-v0.18.1-32-g6660c5f-Linux.zip

ENV ERICW_TOOLS_HOME=/opt/ericw-tools
ENV PATH="${ERICW_TOOLS_HOME}/bin:${PATH}"

RUN getent group $gid || groupadd --gid $gid mazes-for-programmers
RUN getent passwd $uid || useradd -m -u $uid -g $gid mazes-for-programmers

RUN apt-get update -y \
  && apt-get install -y --no-install-recommends ca-certificates curl unzip \
  && curl -fsSL -o /tmp/ericw-tools.zip "$ericw_tools_url" \
  && unzip -q /tmp/ericw-tools.zip -d /tmp/ericw-tools \
  && mv /tmp/ericw-tools/* "$ERICW_TOOLS_HOME" \
  && rm -rf /tmp/ericw-tools /tmp/ericw-tools.zip \
  && apt-get purge -y curl unzip \
  && apt-get autoremove -y \
  && rm -rf /var/lib/apt/lists/*

USER $uid

VOLUME /code
VOLUME /work
WORKDIR /code
