---
title: Dev Environment
description: Setting up the development environment for FastMCP Server provider
---


## Requirements

- Python 3.14+
- [uv](https://docs.astral.sh/uv/) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- ffmpeg 6.1+ (for MA integration tests)
  - macOS: `brew install ffmpeg`
  - Ubuntu: `sudo apt-get install ffmpeg`
- Docker — optional, for running MA locally (see [Docker](dev-docker.md))

## Setup

```bash
./scripts/setup.sh
```

Re-run after `git pull` — MA model versions may change.

## Running Tests

```bash
# Unit tests only (no MA server needed)
uv run pytest tests/ -m "not integration"

# Full test suite
uv run pytest tests/

# With coverage report
uv run pytest tests/ --cov=provider/ --cov-report=html
```

## Branch Naming

```
feature/<description>    # new features
fix/<description>        # bug fixes
chore/<description>      # maintenance
```

## Feature Branch Lifecycle

```bash
git checkout dev && git pull
git checkout -b feature/my-feature

# develop + test
uv run pytest tests/
pre-commit run --all-files

# PR: feature/* → dev
git push origin feature/my-feature
gh pr create --base dev
```

## Dev Server

```bash
docker compose -f docker-compose.dev.yml up
# UI: http://localhost:8095
```

See [Docker](dev-docker.md) for details about the local environment.

## Conventional Commits

```
feat: add feature X
fix: fix bug Y
chore: update dependencies
test: add test for Z
```

## Release Process

1. Changes land on `dev` via PR; the maintainer bumps `VERSION` and updates `CHANGELOG.md`.
2. The release pipeline tags and publishes the GitHub Release.
3. The community catalog registry checks the new release and offers the update on its channels within an hour. The GitHub Release text is shown as "What's new" in the Marketplace.


## Shared Workspace (multi-provider)

For simultaneous development of multiple providers with a shared MA server:

```bash
# From the ma-provider-tools repository:
python3 scripts/dev-workspace.py init --dir ~/ma-workspace --all

# Add a specific provider to an existing workspace:
python3 scripts/dev-workspace.py add fastmcp_server

# Connect this repository to a workspace:
./scripts/setup.sh --workspace ~/ma-workspace

# Update everything to latest:
python3 scripts/dev-workspace.py update --dir ~/ma-workspace

# Start MA server:
python3 scripts/dev-workspace.py run --dir ~/ma-workspace

# Workspace status:
python3 scripts/dev-workspace.py status --dir ~/ma-workspace
```

The workspace uses official `music-assistant/server@dev` and a shared Python 3.14 `.venv`. Existing checkouts and environments are reused; migrate older workspaces separately.
Each provider is connected via symlink into `ma-server/music_assistant/providers/`.
