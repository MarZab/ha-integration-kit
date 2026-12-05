---
title: The dev Home Assistant
---

# The dev Home Assistant

Source: [tools/kit/compose.yaml][], [tools/kit/scripts/devenv.py][], [tools/kit/scripts/devha.py][]

Tests tell you the code works. They do not tell you the panel looks right on a phone. For that,
the `dev` feature gives each component its own Home Assistant in Docker to click through, never
the one your house runs on.

Its files are in `.dev/`, not in git. It is the only Home Assistant these tasks touch. Set these
in `mise.toml` to change it:

| Setting | What it sets | Default |
|---|---|---|
| `DEV_HA_VERSION` | the Home Assistant release | the release the tests run on |
| `DEV_PORT` | the port | the answer to copier's question, 8123 |
| `DEV_TZ` | the time zone | UTC |

--8<-- "tools/docs-tasks/dev.md"

Arguments after `--` go to the task: `mise run dev:logs -- --tail 300` shows the last lines only.

## Users

What an admin sees and what everyone else sees are often different, such as with a
[grant](backend/grants.md). So there are two users:

| User and password | Who |
|---|---|
| dev/dev | the owner, an admin |
| user/user | not an admin, linked to `person.user` |

The tasks log in as dev. To see what a non-admin sees, pass `--user user`:

```bash
mise run dev:panel -- --user user
```

In a script, use `DevHA(user="user")`.

## The component's settings, in `tools/`

| File | What it holds |
|---|---|
| `dev-configuration.yaml` | the first `configuration.yaml`, instead of the kit's |
| `dev_env.py` | a `prepare()` that runs first in every dev task, such as to generate sample data |
| `dev-flow.json` | the answers for the config flow `mise run dev:install` goes through |
| `compose.yaml` | additions to the kit's compose file, such as extra volumes, with paths relative to the repository root |

In `dev-configuration.yaml`, set `homeassistant: country:`, or Settings shows a repair. A dev Home
Assistant keeps its configuration: delete `.dev/` for a new one.

`dev-flow.json` is a list with one object per form step. Fields with a default need no answer.
With config subentries it is an object:

```json
{"config": [...steps], "subentries": {"<type>": [[...steps], ...]}}
```

Each listed subentry the first entry does not have yet is added, counted per type.

`DEV_COMPOSE_EXTRA` adds compose overlays for one run.

## Scripted checks

```python
import sys

sys.path.insert(0, "tools/kit/scripts")
import devenv
from devha import Checks, DevHA

devenv.prepare()                 # HA_VERSION, the compose files, a first configuration
devenv.compose("up", "-d")
ha = DevHA()                     # http://localhost:$DEV_PORT, as dev
ha.wait_up()
ha.login()
with ha.websocket() as ws:
    result = ws.call("my_domain/list")
```

Run such a script as a [task](tasks.md) in `tools/tasks/`, or with `mise exec -- uv run python
<script>`. mise sets `DEV_PORT` from `mise.toml`; run any other way, the script waits on port
8123.

| You use | For |
|---|---|
| `get`, `post`, `action`, `state`, `upload` | REST calls |
| `add_entry`, `options`, `reset`, `subentry`, `subentries` | config, options and subentry flows |
| `websocket()` | a WebSocket connection |
| `restart()` | restarting the container |
| `Checks` | counting named checks |
| `devenv.playwright(script, *args)` | a browser check, with Playwright in a throwaway environment |

<!-- agents -->
- The dev Home Assistant (`dev` feature) is the only one the tasks touch: `mise run dev:up`,
  `mise run dev:install` (adds the integration through its config flow, answers from
  `tools/dev-flow.json`), `dev:token`, `dev:panel`, `dev:card` (cards on a dashboard),
  `dev:screenshot`, `dev:logs`.
- Its files are in `.dev/`. It runs in Docker from `tools/kit/compose.yaml`. Hosts get the
  integration through their own tooling.
- Users: dev/dev (owner, admin) and user/user (not an admin, `person.user`).
- `--user user` works on `dev:token`, `dev:panel`, `dev:card` and `dev:screenshot`;
  `DevHA(user="user")` in a script.
- The kit's first `configuration.yaml` has no `default_config`, which would add some twenty
  integrations (discovery, cloud, the recorder with history and logbook, energy, mobile app) to
  the sidebar, the log and every screenshot.
- Home Assistant loads its UI, Settings, people, backups and Assist anyway, and the manifest's
  dependencies load themselves.
- Onboarding's own integrations (Google Translate, Met, Radio Browser, Shopping List) are removed
  right after it.
- `tools/compose.yaml` is added to the kit's compose file. `DEV_COMPOSE_EXTRA` adds overlays for
  one run.
- Scripted checks use `tools/kit/scripts/devha.py` (`DevHA()`, `Checks`) after
  `devenv.prepare()`, not a client of their own; browser checks run through
  `devenv.playwright(script, *args)`.
<!-- /agents -->
