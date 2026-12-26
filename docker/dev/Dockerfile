FROM mazes-for-programmers:base

ARG uid=1000
ARG gid=1000

COPY --chown=$uid:$gid pyproject.toml uv.lock /code/

USER $uid

ENV UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /code
RUN uv sync --frozen --group dev --no-install-project

VOLUME /code
WORKDIR /code
