---
title: Tasks
---

# Tasks

Source: [tools/kit/][], [tools/kit/scripts/kit.py][]

You should not have to remember which pytest flags CI uses. Every command is a
[mise](https://mise.jdx.dev/) task, and works the same on Linux, macOS and Windows.

`mise tasks` lists them. Arguments after `--` go to the task.

## Where tasks live

Each executable file in `tools/kit/` or `tools/tasks/` is a task, and its folder is the prefix:
`tools/kit/dev/up` is `dev:up`. The kit's tasks are in `tools/kit/`, the component's own in
`tools/tasks/`.

## One folder, two systems

Tasks use the component's own `.venv`. A sandbox or VM that shares the folder with your machine
sets its own environment before it runs mise:

```bash
export UV_PROJECT_ENVIRONMENT=/tmp/venv-demo
```

Its `mise run` then does not rebuild your `.venv` for another system's Python. The frontend's
`node_modules/` cannot be shared like that: install it in one of them only, or in a copy of the
folder.

## Everyday tasks

--8<-- "tools/docs-tasks/everyday.md"

The other tasks are on their own pages:

| Tasks | Page |
|---|---|
| `dev:*` | [the dev Home Assistant](dev.md) |
| `frontend:*` | [the panel](frontend/panel.md) |
| `release` | [releases](release.md) |
| `kit:*` | [who owns what](ownership.md) |

## The component's own tasks

1. Add a Python file in `tools/tasks/`. `tools/tasks/e2e/mobile.py` is `e2e:mobile`.
2. Start it with the `uv run` shebang and a description of at most 60 characters:

    ```python
    #!/usr/bin/env -S uv run --no-project --quiet python
    # MISE description="End-to-end checks in the dev Home Assistant"
    # MISE depends=["dev:install"]
    """What the task does, in more words than its description."""
    ```

3. Make it executable: `chmod +x tools/tasks/e2e/mobile.py`.

mise drops `.py` from the name only when no other task has that name. A task named like one of
the repository it is checked out in, such as `test`, has no extension.

A task that needs packages of its own adds them to the shebang:
`uv run --no-project --quiet --with <package> python`.

The kit's helpers are in `tools/kit/scripts/`. A task imports them after
`sys.path.insert(0, "tools/kit/scripts")`:

| Helper | What it does |
|---|---|
| `kit.run(*command)` | runs a command and fails on an error; finds `npm.cmd` and the like on Windows |
| `devenv`, `devha` | drive [the dev Home Assistant](dev.md), with the dev feature |

A module several tasks share has no shebang and no execute bit, so it is not a task.

A component from before file tasks has a `tools/tasks.toml`. `kit:update` warns while that file
is there: turn each entry into a file.

## Checks of the component's own

Name a task `check:<name>`, such as a second test suite. `mise run check` and CI run it after the
kit's checks, with the tools from the component's `mise.toml`.

<!-- agents -->
- Every command is a mise task (`mise tasks` lists them); arguments after `--` go to the task.
- `mise run check` is what CI runs: lint (with zizmor on the workflows), types, tests, the
  frontend's (panel or cards) types, build and tests, and the component's own `check:<name>`
  tasks.
- `check:<name>` tasks run after the kit's checks, with the tools from the component's
  `mise.toml`, such as a second test suite, a linter or `tofu validate`.
- `mise.toml` registers two task folders: `tools/kit/` (the kit's tasks, its files) and
  `tools/tasks/` (the component's own). The folder is the prefix: `tools/kit/dev/up` is
  `dev:up`, `tools/tasks/e2e/mobile.py` is `e2e:mobile`.
- The component's own tasks are executable Python files in `tools/tasks/` starting with
  `#!/usr/bin/env -S uv run --no-project --quiet python` and `# MISE description="..."` (at
  most 60 characters).
- mise reads the `uv run` shebang on Windows too, so every task runs on Linux, macOS and Windows.
- There is no `tools/tasks.toml` and there are no `.toml` files in `tools/kit/` or
  `tools/tasks/`. `kit:update` warns while a `tools/tasks.toml` is there.
- mise drops `.py` from a task's name only when no other task has that name.
- A module several tasks share has no shebang and no execute bit.
- `tools/kit/scripts/kit.py`: `kit.run(*command)` fails on an error and finds `npm.cmd` and the
  like on Windows. With the dev feature, `devenv` and `devha` are there too.
- `mise.toml` sets `UV_PROJECT_ENVIRONMENT` to the component's `.venv`, unless it is already set
  when mise starts.
<!-- /agents -->
