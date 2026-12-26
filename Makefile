.PHONY: default deps base build stop shell test outdated-deps demo-terminal demo-image run-stats \
	quake-work-dir build-quake quake-textures demo-quake-map quake-compile

export SERVICE_NAME := mazes-for-programmers

BUILD_ENV ?= dev

HISTORY_FILE := ~/.bash_history.$(SERVICE_NAME)

# Required for the `deps` task
SHELL := $(shell which bash)

DOCKER := $(shell command -v docker)
COMPOSE := $(shell command -v docker) compose

COMPOSE_ENV := $(COMPOSE) -f docker/$(BUILD_ENV)/docker-compose.yml
COMPOSE_CMD := $(COMPOSE_ENV) run --rm $(SERVICE_NAME)

UV_RUN := uv run --no-sync --group dev

export GID := $(shell id -g)
export UID := $(shell id -u)

QUAKE_SERVICE_NAME := $(SERVICE_NAME)-quake
QUAKE_CONTAINER_WORK_DIR := /work
QUAKE_CONTAINER_GAME_DIR := /quake
QUAKE_WAD_FILE := quake.wad

# Quake textures, maps and compiled maps live here, outside of the repository
export QUAKE_WORK_DIR ?= /tmp/$(QUAKE_SERVICE_NAME)

QUAKE_COMPOSE_ENV := $(COMPOSE) -f docker/quake/docker-compose.yml
QUAKE_COMPOSE_RUN := $(QUAKE_COMPOSE_ENV) run --rm

name ?= maze

deps:
ifndef DOCKER
	@echo "Docker is not available. Please install docker"
	@exit 1
endif
ifndef COMPOSE
	@echo "docker-compose is not available. Please install docker-compose"
	@exit 1
endif
	@touch $(HISTORY_FILE)

base: deps
	$(COMPOSE) -f docker/base/docker-compose.yml build

build: base
	$(COMPOSE_ENV) build

stop:
	$(COMPOSE_ENV) stop
	$(COMPOSE_ENV) rm -f -v

shell: build
	$(COMPOSE_CMD) /bin/bash

test: build
	set -o pipefail; \
	$(COMPOSE_CMD) $(UV_RUN) pytest

outdated-deps: build
	$(COMPOSE_CMD) sh -c 'uv pip list --outdated --python "$$UV_PROJECT_ENVIRONMENT"'

demo-terminal: build
	$(COMPOSE_CMD) $(UV_RUN) python3 demos/terminal_demo.py $(rows) $(cols) $(algorithm) $(exporter) $(rotations) $(pathfinding)

demo-image: build
	$(COMPOSE_CMD) $(UV_RUN) python3 demos/image_demo.py $(rows) $(cols) $(algorithm) $(exporter) $(rotations) $(pathfinding) $(coloring)

demo-game-map: build
	$(COMPOSE_CMD) $(UV_RUN) python3 demos/game_map_demo.py $(rows) $(cols) $(algorithm)

run-stats: build
	$(COMPOSE_CMD) $(UV_RUN) python3 demos/stats_demo.py $(rows) $(cols) --tries=$(tries) --pathfinding=true

quake-work-dir:
	@mkdir -p $(QUAKE_WORK_DIR)

build-quake: deps quake-work-dir
	$(QUAKE_COMPOSE_ENV) build

quake-textures: build-quake
ifndef quake_path
	@echo "Usage: make quake-textures quake_path=<path to the Quake game folder (the one that contains id1)>"
	@exit 1
endif
	$(QUAKE_COMPOSE_RUN) -v "$(abspath $(patsubst ~%,$(HOME)%,$(quake_path)))":$(QUAKE_CONTAINER_GAME_DIR):ro $(QUAKE_SERVICE_NAME) \
		python3 tools/quake/texture_extractor.py $(QUAKE_CONTAINER_GAME_DIR) $(QUAKE_CONTAINER_WORK_DIR)/$(QUAKE_WAD_FILE)

demo-quake-map: build quake-work-dir
	$(COMPOSE_ENV) run --rm -v "$(QUAKE_WORK_DIR)":$(QUAKE_CONTAINER_WORK_DIR) $(SERVICE_NAME) \
		$(UV_RUN) python3 demos/quake_map_demo.py $(rows) $(cols) $(algorithm) \
		--filename=$(QUAKE_CONTAINER_WORK_DIR)/$(name) $(theme) $(seed)

quake-compile: build-quake
	$(QUAKE_COMPOSE_RUN) $(QUAKE_SERVICE_NAME) \
		docker/quake/compile_map.sh $(QUAKE_CONTAINER_WORK_DIR)/$(name).map $(QUAKE_CONTAINER_WORK_DIR)
