FROM python:3.15-slim

LABEL title "Mazes-for-programmers-Python-src"
LABEL maintainer "Diego / Kartones"
LABEL contrib1 "https://github.com/Kartones"
LABEL url "https://kartones.net"

# Define environment vars to expose to container here
# ENV <key> <value>

# Env vars sent from docker-compose or docker build
ARG uid=1000
ARG gid=1000

RUN getent group $gid || groupadd --gid $gid mazes-for-programmers
RUN getent passwd $uid || useradd -m -u $uid -g $gid mazes-for-programmers

RUN chown -R $uid:$gid /usr/local

RUN apt-get update -y \
  && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip==26.3.1
RUN pip install uv

RUN mkdir -p /code && chown -R $uid:$gid /code
RUN mkdir -p /opt/venv && chown -R $uid:$gid /opt/venv

COPY --chown=$uid:$gid pyproject.toml uv.lock /code/

USER $uid

ENV UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /code
RUN uv sync --frozen --no-dev --no-install-project
