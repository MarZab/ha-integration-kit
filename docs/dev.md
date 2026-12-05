---
title: The dev Home Assistant
---

# The dev Home Assistant

Source: [tools/kit/compose.yaml][], [tools/kit/scripts/devenv.py][], [tools/kit/scripts/devha.py][]

Tests tell you the code works; they do not tell you the panel looks right on a phone, or that
the config flow reads well. For that you need a Home Assistant to click through, and it should
never be the one your house runs on.

With the `dev` feature, each component has its own Home Assistant in Docker
(`tools/kit/compose.yaml`), running the release the tests run on (`DEV_HA_VERSION` in
`mise.toml` for another) on `DEV_PORT` (default 8123), in `DEV_TZ` (default UTC). Its files are in
`.dev/`, not in git. It is the only Home Assistant these tasks touch: hosts get the integration
through their own tooling.

--8<-- "tools/docs-tasks/dev.md"

Arguments after `--` go to the task: `mise run dev:screenshot -- /config/integrations out.png
--dark`, `mise run dev:logs -- --tail 300` for the last lines only.

## Users

What an admin sees and what everyone else sees are often different (an admin-only action, a
[grant](backend/grants.md)), so there are two users: **dev/dev**, the owner and an admin, and **user/user**, not an admin and linked to
`person.user`, for checking what a non-admin sees (`--user user` on `dev:token`, `dev:panel`,
`dev:card` and
`dev:screenshot`; `DevHA(user="user")` in a script).

## The component's settings, in `tools/`

- `dev-configuration.yaml`: the first `configuration.yaml`, instead of the kit's (set
  `homeassistant: country:`, or Settings shows a repair). The kit's has no `default_config`,
  which would add some twenty integrations (discovery, cloud, the recorder with history and
  logbook, energy, mobile app) to the sidebar, the log and every screenshot; Home Assistant
  loads its UI, Settings, people, backups and Assist anyway, and the manifest's dependencies
  load themselves. Onboarding's own integrations (Google Translate, Met, Radio Browser, Shopping
  List) are removed right after it. A dev Home Assistant keeps its configuration: delete `.dev/`
  for a new one;
- `dev_env.py`: its `prepare()` runs first in every dev task (e.g. to generate sample data);
- `dev-flow.json`: answers for the config flow `mise run dev:install` goes through, a list with one
  object per form step (fields with a default need no answer); with config subentries
  `{"config": [...steps], "subentries": {"<type>": [[...steps], ...]}}`, and each listed
  subentry the first entry does not have yet (counted per type) is added;
- `compose.yaml`: added to the kit's compose file (extra volumes, ports; paths relative to the
  repository root). `DEV_COMPOSE_EXTRA` adds overlays for one run.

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

`DevHA` calls REST (`get`, `post`, `action`, `state`, `upload`), goes through config, options
and subentry flows (`add_entry`, `options`, `reset`, `subentry`, `subentries`), opens a
WebSocket and restarts the container (`restart()`); `Checks` counts named checks. A browser check
runs its script with `devenv.playwright(script, *args)` (Playwright in a throwaway environment).

<!-- agents -->
- The dev Home Assistant (`dev` feature) is the only one the tasks touch: `mise run dev:up`,
  `mise run dev:install` (adds the integration through its config flow, answers from
  `tools/dev-flow.json`), `dev:token`, `dev:panel`, `dev:card` (cards on a dashboard),
  `dev:screenshot`, `dev:logs`. Its files are
  in `.dev/`. Users: dev/dev (owner, admin) and user/user (not an admin, `person.user`):
  `--user user`.
- Scripted checks use `tools/kit/scripts/devha.py` (`DevHA()`, `Checks`) after
  `devenv.prepare()`, not a client of their own; browser checks run through
  `devenv.playwright(script, *args)`.
<!-- /agents -->
