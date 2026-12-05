---
title: Tasks
---

# Tasks

Source: [tools/kit/][], [tools/kit/scripts/kit.py][]

You should not have to remember how to run the linter, which pytest flags CI uses, or how to
start the dev Home Assistant. Every command is a [mise](https://mise.jdx.dev/) task; `mise tasks`
lists them, and arguments after `--` go to the task.

Tasks are files in two folders that `mise.toml` registers: `tools/kit/` holds the kit's,
`tools/tasks/` the component's own. Each executable file is a task and its folder the prefix:
`tools/kit/dev/up` is `dev:up`. They are Python with a `uv run` shebang, which mise reads on
Windows too, so every task works the same on Linux, macOS and Windows.

## One folder, two systems

Tasks use the component's own `.venv` (`mise.toml` sets `UV_PROJECT_ENVIRONMENT`), unless
`UV_PROJECT_ENVIRONMENT` is already set when mise starts. A sandbox, container or VM that shares
the folder with your machine sets its own (`export UV_PROJECT_ENVIRONMENT=/tmp/venv-demo`), so
its `mise run` does not rebuild your `.venv` for another system's Python. The same goes for
`node_modules/` (the frontend's): install it in one of them only, or in a copy of the folder.

## Everyday tasks

--8<-- "tools/docs-tasks/everyday.md"

The dev Home Assistant's tasks are on [its page](dev.md), the panel's on [the panel's](frontend/panel.md),
`release` with [releases](release.md), and `kit:*` with [who owns what](ownership.md).

## The component's own tasks

A file in `tools/tasks/`, made executable (`chmod +x`); `tools/tasks/e2e/mobile.py` is
`e2e:mobile`. mise drops `.py` from the name only when no other task has that name, so a task
named like one of the repository it is checked out in (`test`) has no extension:

```python
#!/usr/bin/env -S uv run --no-project --quiet python
# MISE description="End-to-end checks in the dev Home Assistant"
# MISE depends=["dev:install"]
"""What the task does, in more words than its description (at most 60 characters)."""
```

A task that needs packages of its own adds them to the shebang (`uv run --no-project --quiet
--with <package> python`). The kit's helpers are in `tools/kit/scripts/`
(`sys.path.insert(0, "tools/kit/scripts")`): `kit.run(*command)` (fails on an error, finds
`npm.cmd` and the like on Windows), and with the dev feature `devenv` and `devha`
([the dev Home Assistant](dev.md)). A module several tasks share has no shebang and no execute
bit, so it is not a task. A component from before file tasks turns each `tools/tasks.toml`
entry into a file; `kit:update` warns while that file is there.

## Checks of the component's own

Tasks named `check:<name>` (a second test suite, a linter, `tofu validate`): `mise run check`
and CI run them after the kit's, with the tools from the component's `mise.toml`.

<!-- agents -->
- Every command is a mise task (`mise tasks` lists them); arguments after `--` go to the task.
  `mise run check` is what CI runs: lint (with zizmor on the workflows), types, tests, the
  frontend's (panel or cards) types, build and tests, and the component's own `check:<name>` tasks.
- The component's own tasks are executable Python files in `tools/tasks/` (folder = prefix:
  `tools/tasks/e2e/mobile.py` is `e2e:mobile`) starting with
  `#!/usr/bin/env -S uv run --no-project --quiet python` and `# MISE description="..."` (at
  most 60 characters), so they run on Windows too. No `tools/tasks.toml`, no `.toml` files in
  `tools/kit/` or `tools/tasks/`; the kit's tasks are its files in `tools/kit/`.
<!-- /agents -->
