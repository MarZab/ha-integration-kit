"""The template renders, its lock is current, copier update carries template changes, and (marked
full) a generated component passes its own setup, check and hassfest."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from copier import run_copy, run_update
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import kit_lock  # noqa: E402
import release  # noqa: E402

ANSWERS = {"domain": "demo_thing", "name": "Demo Thing", "github_repo": "MarZab/ha-demo-thing"}
DEFAULT_FEATURES = [
    "websocket",
    "actions",
    "database",
    "grants",
    "assist",
    "entities",
    "dev",
    "next_ha",
]


def git(cwd: Path, *args: str) -> str:
    env = os.environ | {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env
    ).stdout


@pytest.fixture
def template(tmp_path: Path) -> Path:
    """A git copy of this template (copier update needs versions: tag v0.1.0)."""
    src = tmp_path / "template-repo"
    shutil.copytree(
        ROOT, src, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", ".*_cache")
    )
    git(src, "init", "-q", "-b", "main")
    git(src, "add", "-A")
    git(src, "commit", "-qm", "template")
    git(src, "tag", "v0.1.0")
    return src


def dev_machine_env() -> dict[str, str]:
    """kit:update as on a developer's machine: without CI (GitHub sets CI=true), where it would use
    package-lock.json as committed instead of writing it."""
    return {k: v for k, v in os.environ.items() if k != "CI"} | {"DOMAIN": "demo_thing"}


def test_every_path_checks_out_on_windows() -> None:
    """Windows allows none of <>:"|?*\\ in a file name (git refuses the checkout): template file
    names use computed variables (domain_dash), never a Jinja filter."""
    paths = git(ROOT, "ls-files").splitlines()
    bad = [p for p in paths if any(c in p for c in '<>:"|?*\\')]
    assert not bad, bad


def generate(
    template: Path,
    dst: Path,
    *,
    panel: bool = False,
    starter: bool = True,
    features: list[str] | None = None,
) -> Path:
    data = ANSWERS | {"panel": panel, "starter": starter}
    if features is not None:
        data["features"] = features
    run_copy(str(template), dst, data=data, defaults=True, quiet=True)
    git(dst, "init", "-q", "-b", "main")
    git(dst, "add", "-A")
    git(dst, "commit", "-qm", "generated")
    return dst


def test_agent_instructions_are_generated_from_the_docs() -> None:
    """template/tools/kit/AGENTS.md is what tools/docs.py writes from docs/ (mise run docs)."""
    import webawesome_docs

    import docs

    assert docs.main(["check"]) == 0, "run: mise run docs"
    assert "<!-- agents -->" not in docs.agents()
    # the docs build writes the Web Awesome pages: a fresh checkout (CI) does not have them
    generated = {f"frontend/{name}" for name in webawesome_docs.GENERATED_PAGES}
    for page in docs.nav_pages():
        assert (docs.DOCS / page).is_file() or page.startswith("reference/") or page in generated, (
            page
        )


def test_web_awesome_pages_load_their_assets_from_the_site() -> None:
    """The generated pages link their stylesheets and script relative to their Markdown file (the
    docs build rewrites that for the page's folder); one level too many leaves the site on GitHub
    Pages (/ha-integration-kit/) and loads nothing."""
    import webawesome_docs

    folder = (webawesome_docs.PAGES / webawesome_docs.ASSETS).resolve()
    assert folder == webawesome_docs.OUT.resolve(), folder


def test_lock_is_current() -> None:
    assert kit_lock.main(["--check"]) == 0, "run: mise run lock"


@pytest.mark.parametrize("panel", [False, True])
def test_renders_a_component(template: Path, tmp_path: Path, panel: bool) -> None:
    out = generate(template, tmp_path / "ha-demo-thing", panel=panel)
    comp = out / "custom_components" / "demo_thing"
    manifest = json.loads((comp / "manifest.json").read_text())
    assert manifest["domain"] == "demo_thing"
    assert manifest["documentation"] == "https://github.com/MarZab/ha-demo-thing"
    # the panel kit, its dependencies and the frontend package only with a panel
    assert (comp / "_kit" / "panel.py").is_file() is panel
    assert (out / "tests" / "kit" / "test_panel.py").is_file() is panel
    panel_deps = ["frontend", "http", "panel_custom", "websocket_api"]
    assert manifest["dependencies"] == (panel_deps if panel else [])
    assert ("home-assistant-frontend==" in (out / "pyproject.toml").read_text()) is panel
    for path in (comp / "_kit" / name for name in ("websocket.py", "database.py", "entity.py")):
        assert path.is_file(), path  # with or without a panel
    for name in ("icon.png", "icon@2x.png"):
        assert (comp / "brand" / name).is_file(), name
    for path in (
        comp / "websocket.py",
        out / "frontend" / "src" / "kit" / "kit-panel.ts",
        out / "frontend" / "src" / "demo-thing-panel.ts",
        out / "frontend" / "test" / "kit" / "fake-hass.ts",
        out / "frontend" / "test" / "demo-thing-panel.test.ts",
        out / "package.json",
        out / "vite.config.ts",
        out / "tsconfig.json",
        out / "tests" / "test_panel.py",
        out / "tools" / "kit" / "scripts" / "panel_check.py",
    ):
        assert path.is_file() is panel, path
    assert not (comp / "frontend").exists()  # built, not generated
    assert not (out / "frontend").exists() or panel
    assert ('"zip_release": true' in (out / "hacs.json").read_text()) is panel
    assert ('node = "24"' in (out / "mise.toml").read_text()) is panel
    assert ('PANEL_ELEMENT = "demo-thing-panel"' in (out / "mise.toml").read_text()) is panel
    kit_files = ("check", "dev/up", "kit/update", "scripts/kit.py", "scripts/devha.py")
    for kit_file in kit_files:
        path = out / "tools" / "kit" / kit_file
        assert path.is_file(), kit_file
        assert os.access(path, os.X_OK) is (not kit_file.startswith("scripts/")), kit_file
    assert (out / "tools" / "kit" / "frontend" / "build").is_file() is panel
    assert 'includes = ["tools/kit", "tools/tasks"]' in (out / "mise.toml").read_text()
    if panel:
        panel_ts = (out / "frontend" / "src" / "demo-thing-panel.ts").read_text()
        assert 'customElements.define("demo-thing-panel", DemoThingPanel)' in panel_ts
        assert json.loads((out / "package.json").read_text())["name"] == "demo-thing-frontend"
    # Home Assistant and the test tools only in the test group: setup installs dev only
    pyproject = (out / "pyproject.toml").read_text()
    dev_group = pyproject.split("dev = [", 1)[1].split("]", 1)[0]
    assert "pytest-homeassistant" not in dev_group
    assert 'default-groups = ["dev"]' in pyproject
    assert "config-flow: done" in (comp / "quality_scale.yaml").read_text()
    # agent instructions: the component's own, pointing at the template's (updated with it)
    assert "tools/kit/AGENTS.md" in (out / "AGENTS.md").read_text()
    assert (
        "**Demo Thing** (`demo_thing`): Demo Thing for Home Assistant. A"
        in (out / "AGENTS.md").read_text()
    )
    assert "## 0.1.0" in (out / "CHANGELOG.md").read_text()
    assert (out / "CLAUDE.md").read_text() == "@AGENTS.md\n@tools/kit/AGENTS.md\n"
    assert (out / "tools" / "kit" / "AGENTS.md").is_file()
    assert "DemoThingConfigFlow" in (comp / "config_flow.py").read_text()
    assert 'DOMAIN = "demo_thing"' in (out / "mise.toml").read_text()
    answers = (out / ".copier-answers.yml").read_text()
    assert "_commit: v0.1.0" in answers
    leftovers = [
        p
        for p in out.rglob("*")
        if ".git" not in p.parts and (p.suffix == ".jinja" or "{{" in p.name)
    ]
    assert not leftovers
    assert (out / ".kit-lock.json").is_file()
    # the generated Python is lint-clean with the component's own ruff settings
    subprocess.run([sys.executable, "-m", "ruff", "check", "."], cwd=out, check=True)
    subprocess.run([sys.executable, "-m", "ruff", "format", "--check", "."], cwd=out, check=True)
    # the template's per-file rules reach the component's folders through extend
    assert (out / "ruff.toml").read_text().count('extend = "tools/kit/.ruff.toml"') == 1
    (out / "tools" / "scripts").mkdir(exist_ok=True)
    (out / "tools" / "scripts" / "own.py").write_text("print(1)\n")
    subprocess.run([sys.executable, "-m", "ruff", "check", "tools"], cwd=out, check=True)
    (out / "own.py").write_text("print(1)\n")
    found = subprocess.run([sys.executable, "-m", "ruff", "check", "own.py"], cwd=out, check=False)
    assert found.returncode == 1  # T20 still applies outside tools/


@pytest.mark.parametrize(
    ("panel", "features", "dependencies"),
    [
        (False, ["cards", "dev"], ["frontend", "http"]),
        (False, ["http"], ["http"]),
        (True, ["cards", "dev", "http"], ["frontend", "http", "panel_custom", "websocket_api"]),
    ],
)
def test_cards_and_http_features(
    template: Path, tmp_path: Path, panel: bool, features: list[str], dependencies: list[str]
) -> None:
    """Cards bring the frontend build without a panel; http only its kit module."""
    out = generate(template, tmp_path / "ha-demo-thing", panel=panel, features=features)
    comp = out / "custom_components" / "demo_thing"
    cards, frontend = "cards" in features, panel or "cards" in features
    manifest = json.loads((comp / "manifest.json").read_text())
    assert manifest["dependencies"] == dependencies
    assert (comp / "_kit" / "http.py").is_file() is ("http" in features)
    assert (out / "tests" / "kit" / "test_http.py").is_file() is ("http" in features)
    assert (comp / "_kit" / "cards.py").is_file() is cards
    assert (comp / "_kit" / "frontend.py").is_file() is frontend
    for path in (
        out / "package.json",
        out / "vite.config.ts",
        out / "frontend" / "src" / "kit" / "theme-controller.ts",
        out / "tools" / "kit" / "frontend" / "build",
        out / "tests" / "kit" / "test_frontend.py",
    ):
        assert path.is_file() is frontend, path
    for path in (
        out / "frontend" / "src" / "kit" / "kit-card.ts",
        out / "frontend" / "src" / "demo-thing-cards.ts",
        out / "frontend" / "src" / "cards" / "status-card.ts",
        out / "frontend" / "test" / "cards" / "status-card.test.ts",
        out / "tests" / "test_cards.py",
        out / "tools" / "kit" / "dev" / "card",
        out / "tools" / "kit" / "scripts" / "card_check.py",
    ):
        assert path.is_file() is cards, path
    assert (out / "frontend" / "src" / "demo-thing-panel.ts").is_file() is panel
    assert ('"zip_release": true' in (out / "hacs.json").read_text()) is frontend
    assert ("home-assistant-frontend==" in (out / "pyproject.toml").read_text()) is frontend
    assert ('node = "24"' in (out / "mise.toml").read_text()) is frontend
    if cards:
        entry = (out / "frontend" / "src" / "demo-thing-cards.ts").read_text()
        assert 'type: "demo-thing-status-card"' in entry
        errors = json.loads((comp / "translations" / "en.json").read_text())["exceptions"]
        assert "frontend_missing" in errors
    subprocess.run([sys.executable, "-m", "ruff", "check", "."], cwd=out, check=True)
    subprocess.run([sys.executable, "-m", "ruff", "format", "--check", "."], cwd=out, check=True)


@pytest.mark.parametrize("has", [False, True])
def test_imaging_feature(template: Path, tmp_path: Path, has: bool) -> None:
    """Imaging adds its module, the shared variant cache and their tests, and no manifest
    requirement: Pillow ships with Home Assistant, and HEIC is the component's own pillow-heif."""
    out = generate(template, tmp_path / "ha-demo-thing", features=["imaging"] if has else [])
    comp = out / "custom_components" / "demo_thing"
    assert (comp / "_kit" / "imaging.py").is_file() is has
    assert (comp / "_kit" / "variants.py").is_file() is has  # the shared cache, imaging or video
    assert (out / "tests" / "kit" / "test_imaging.py").is_file() is has
    assert (out / "tests" / "kit" / "test_variants.py").is_file() is has
    assert not (comp / "_kit" / "video.py").exists()  # video is its own feature
    assert json.loads((comp / "manifest.json").read_text())["requirements"] == []


@pytest.mark.parametrize("features", [[], ["video"], ["imaging", "video"]])
def test_video_feature(template: Path, tmp_path: Path, features: list[str]) -> None:
    """Video adds its module and its test, and brings the shared variant cache on its own (as
    imaging does). Its ffmpeg half runs Home Assistant's ffmpeg integration binary, so the feature
    adds ``ffmpeg`` to the manifest's dependencies — but no pip requirement."""
    out = generate(template, tmp_path / "ha-demo-thing", features=features)
    comp = out / "custom_components" / "demo_thing"
    has_video = "video" in features
    wants_cache = bool({"imaging", "video"} & set(features))
    assert (comp / "_kit" / "video.py").is_file() is has_video
    assert (out / "tests" / "kit" / "test_video.py").is_file() is has_video
    assert (comp / "_kit" / "variants.py").is_file() is wants_cache
    assert (comp / "_kit" / "imaging.py").is_file() is ("imaging" in features)
    manifest = json.loads((comp / "manifest.json").read_text())
    assert manifest["requirements"] == []
    assert ("ffmpeg" in manifest["dependencies"]) is has_video
    assert ('"video"' in (out / "kit.toml").read_text()) is has_video


def test_update_brings_template_changes_and_keeps_component_files(
    template: Path, tmp_path: Path
) -> None:
    out = generate(template, tmp_path / "ha-demo-thing")
    comp = out / "custom_components" / "demo_thing"
    # the component's own code changes...
    (comp / "const.py").write_text((comp / "const.py").read_text() + "EXTRA = 1\n")
    git(out, "commit", "-qam", "own change")
    # ...and so does the template's kit, released as v0.2.0
    (out / "AGENTS.md").write_text("own agents\n")
    git(out, "commit", "-qam", "own agents")
    kit = template / "template" / "custom_components" / "{{domain}}" / "_kit" / "__init__.py"
    kit.write_text(kit.read_text() + "\nKIT_MARK = 2\n")
    # kit files named like starters (AGENTS.md, .ruff.toml) are updated too
    for name in ("AGENTS.md", ".ruff.toml"):
        path = template / "template" / "tools" / "kit" / name
        path.write_text(path.read_text() + "\n# KIT_MARK\n")
    starter = template / "template" / "AGENTS.md.jinja"
    starter.write_text(starter.read_text() + "\nSTARTER_MARK\n")
    git(template, "commit", "-qam", "kit change")
    git(template, "tag", "v0.2.0")

    run_update(out, defaults=True, overwrite=True, quiet=True, skip_answered=True)

    assert "KIT_MARK = 2" in (comp / "_kit" / "__init__.py").read_text()
    for name in ("AGENTS.md", ".ruff.toml"):
        assert "KIT_MARK" in (out / "tools" / "kit" / name).read_text(), name
    assert (out / "AGENTS.md").read_text() == "own agents\n"  # the component's, kept
    assert "EXTRA = 1" in (comp / "const.py").read_text()
    assert "_commit: v0.2.0" in (out / ".copier-answers.yml").read_text()


def test_features_choose_the_kit_files_and_update_switches_them(
    template: Path, tmp_path: Path
) -> None:
    out = generate(template, tmp_path / "ha-demo-thing", panel=True, features=["database"])
    kit = out / "custom_components" / "demo_thing" / "_kit"
    assert (kit / "database.py").is_file()
    assert (kit / "websocket.py").is_file()  # the panel brings it
    assert not (kit / "services.py").exists()
    assert not (kit / "access.py").exists()
    assert not (out / "tools" / "kit" / "scripts" / "devha.py").exists()
    assert not (out / "tools" / "kit" / "dev").exists()
    kit_toml = (out / "kit.toml").read_text()
    assert 'features = ["database", "panel"]' in kit_toml

    def update() -> subprocess.CompletedProcess[str]:
        env = dev_machine_env()
        command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
        return subprocess.run(command, cwd=out, env=env, capture_output=True, text=True)

    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.2.0")
    # grants and dev in; database left out of the list stays (features are not removed)
    swap = 'features = ["database", "panel"]', 'features = ["dev", "grants", "panel"]'
    (out / "kit.toml").write_text(kit_toml.replace(*swap))
    git(out, "commit", "-qam", "features")
    result = update()
    assert result.returncode == 0, result.stdout + result.stderr
    assert (kit / "access.py").is_file()
    assert (kit / "database.py").is_file()
    assert (out / "tools" / "kit" / "scripts" / "devha.py").is_file()
    assert (out / "tools" / "kit" / "dev" / "up").is_file()
    answers = (out / ".copier-answers.yml").read_text()
    assert "- grants" in answers
    assert "- database" in answers
    assert 'features = ["database", "dev", "grants", "panel"]' in (out / "kit.toml").read_text()
    # nothing of the component's own imports them yet: a warning names the files
    assert "the database feature's kit files" in result.stderr
    assert "custom_components/demo_thing/_kit/database.py" in result.stderr
    assert "the grants feature's kit files" in result.stderr
    assert "dev feature" not in result.stderr  # used through its tasks
    assert "panel feature" not in result.stderr  # the panel's own source uses it

    git(out, "add", "-A")
    git(out, "commit", "-qm", "updated")
    own = out / "custom_components" / "demo_thing" / "people.py"
    own.write_text("from ._kit.access import READ\n")
    git(out, "add", "-A")
    git(out, "commit", "-qm", "uses grants")
    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.3.0")
    result = update()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "grants feature" not in result.stderr


@pytest.mark.full
@pytest.mark.parametrize(
    ("panel", "extra"),
    [
        (False, ["connection", "imaging", "video"]),
        (True, None),
        (True, ["http", "imaging", "video"]),
    ],
    ids=["backend", "panel", "panel-http-media"],
)
def test_generated_component_passes_its_check(
    template: Path, tmp_path: Path, panel: bool, extra: list[str] | None
) -> None:
    # Three shapes, each run through its own `mise run check` + hassfest: a backend that connects
    # to a service (its own config flow, client, coordinator and sensor) with the imaging and
    # video media features; a bare panel; and a panel that also serves media over HTTP with
    # imaging and video (the frontend + http + media combination).
    features = None if extra is None else [*DEFAULT_FEATURES, *extra]
    out = generate(template, tmp_path / "ha-demo-thing", panel=panel, features=features)
    if extra and "connection" in extra:
        comp = out / "custom_components" / "demo_thing"
        assert all((comp / f).is_file() for f in ("api.py", "coordinator.py", "sensor.py"))
        assert (comp / "_kit" / "connection.py").is_file()
    env = mise_env()
    for task in ("setup", "check", "hassfest"):
        print(f"--- mise run {task}", flush=True)  # noqa: T201
        subprocess.run(["mise", "trust", "-q"], cwd=out, check=True, env=env)
        subprocess.run(["mise", "run", task], cwd=out, check=True, env=env)
    # the kit's tests also pass alone (nothing else imported the integration first)
    subprocess.run(["mise", "run", "test", "--", "tests/kit"], cwd=out, check=True, env=env)


@pytest.mark.tooling
@pytest.mark.parametrize("panel", [False, True])
def test_generated_component_tooling_runs(template: Path, tmp_path: Path, panel: bool) -> None:
    """The kit works on Windows (CI's Windows job runs this there): a generated component's tasks
    load, and setup, lint, release (showing the version) and kit:status run. Not its tests: they
    install Home Assistant, whose test dependencies do not all build on Windows."""
    out = generate(template, tmp_path / "ha-demo-thing", panel=panel)
    env = mise_env()
    subprocess.run(["mise", "trust", "-q"], cwd=out, check=True, env=env)
    for args in (
        ["run", "setup"],
        ["tasks"],
        ["run", "lint"],
        ["run", "release"],
        ["run", "kit:status"],
    ):
        print(f"--- mise {' '.join(args)}", flush=True)  # noqa: T201
        subprocess.run(["mise", *args], cwd=out, check=True, env=env)


def test_tasks_are_python_with_short_descriptions() -> None:
    """Every kit task is an executable Python file in tools/kit/ (its shebang runs it on Windows
    too) calling the kit.py task of its name; descriptions fit an 80-column `mise tasks`."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "kit", ROOT / "template" / "tools" / "kit" / "scripts" / "kit.py"
    )
    assert spec
    assert spec.loader
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)
    names: list[str] = []
    folder = ROOT / "template" / "tools" / "kit"
    for path in folder.rglob("*"):
        if not path.is_file() or "scripts" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix in (".md", ".yaml", ".toml") or path.name.endswith(
            "compose.yaml{% endif %}"
        ):
            continue  # AGENTS.md, compose.yaml, .ruff.toml: not tasks
        text = path.read_text()
        assert text.startswith("#!/usr/bin/env -S uv run --no-project --quiet python\n"), path
        assert os.access(path, os.X_OK), f"{path} is not executable"
        rel = re.sub(r"\{%.*?%\}", "", path.relative_to(folder).as_posix())
        parts = rel.split("/")
        name = ":".join(parts)
        names.append(name)
        description = re.search(r'^# MISE description="(.*)"$', text, re.M)
        assert description, f"{name}: no description"
        assert len(description.group(1)) <= 60, f"{name}: description too long"
        if name != "setup":
            assert f'kit.main(["{name}", *sys.argv[1:]])' in text, name
            assert name in kit.TASKS, name
    assert set(kit.TASKS) <= set(names), set(kit.TASKS) - set(names)
    for path in (folder / "scripts").rglob("*"):  # helpers: never a task, on any system
        if path.is_file() and "__pycache__" not in path.parts:
            assert not os.access(path, os.X_OK), f"{path} is executable: mise would list it"
            assert not path.read_bytes().startswith(b"#!"), f"{path}: a shebang makes it a task"
    for path in (ROOT / "tools" / "tasks").rglob("*"):  # the template repository's own
        if path.is_file():
            assert os.access(path, os.X_OK), f"{path} is not executable"


def mise_env() -> dict[str, str]:
    """The environment for mise in a generated component (not this repository's), as on a
    developer's machine: without CI (GitHub sets CI=true), where a component uses package-lock.json
    as committed, and a freshly generated one has none yet."""
    skip = ("VIRTUAL_ENV", "DOMAIN", "UV_PROJECT_ENVIRONMENT", "CI")
    return {k: v for k, v in os.environ.items() if k not in skip}


@pytest.mark.skipif(shutil.which("mise") is None, reason="needs mise")
def test_check_runs_the_component_own_check_tasks(template: Path, tmp_path: Path) -> None:
    out = generate(template, tmp_path / "ha-demo-thing")
    task = out / "tools" / "tasks" / "check" / "hello"
    task.parent.mkdir(parents=True)
    task.write_text('#!/usr/bin/env bash\n#MISE description="Say hello"\necho hello\n')
    task.chmod(0o755)
    py = out / "tools" / "tasks" / "check" / "py.py"
    py.write_text(
        '#!/usr/bin/env -S uv run --no-project --quiet python\n# MISE description="Python"\n'
        "print('py')\n"
    )
    py.chmod(0o755)
    subprocess.run(["mise", "trust", "-q"], cwd=out, check=True, env=mise_env())
    listed = subprocess.run(
        [sys.executable, "-c", "import kit; print(*kit.own_checks())"],
        cwd=out,
        check=True,
        capture_output=True,
        text=True,
        env={**mise_env(), "PYTHONPATH": "tools/kit/scripts"},
    ).stdout.split()
    assert listed == ["check:hello", "check:py"]
    # the kit's own tasks are listed from tools/kit/
    names = subprocess.run(
        ["mise", "tasks", "ls", "--json"],
        cwd=out,
        check=True,
        capture_output=True,
        text=True,
        env=mise_env(),
    ).stdout
    assert '"release"' in names


RELEASE_EXTRAS = """
[tool.kit.release]
build = "release:assets"
assets = ["dist/*.zip"]
stamp = [{ path = "worker/version.ts", pattern = 'VERSION = "([^"]*)"' }]
"""


def test_release_stamps_the_version_and_lists_extra_files(template: Path, tmp_path: Path) -> None:
    out = generate(template, tmp_path / "ha-demo-thing")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(out, "remote", "add", "origin", str(origin))
    with (out / "pyproject.toml").open("a") as file:
        file.write(RELEASE_EXTRAS)
    (out / "worker").mkdir()
    (out / "worker" / "version.ts").write_text('export const VERSION = "0.0.0";\n')
    git(out, "add", "-A")
    git(out, "commit", "-qm", "extras")
    env = os.environ | {
        "DOMAIN": "demo_thing",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }

    def release(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "tools/kit/scripts/release.py", *args],
            cwd=out,
            capture_output=True,
            text=True,
            env=env,
        )

    shown = release()
    assert "worker/version.ts says 0.0.0, not 0.1.0" in shown.stdout
    plan = release("patch", "--dry-run")
    assert plan.returncode == 0, plan.stderr
    assert "worker/version.ts: the version written as 0.1.1" in plan.stdout
    done = release("patch", "--yes")
    assert done.returncode == 0, done.stderr
    assert 'VERSION = "0.1.1"' in (out / "worker" / "version.ts").read_text()
    assert set(git(out, "show", "--name-only", "--format=", "v0.1.1^{commit}").split()) == {
        "custom_components/demo_thing/manifest.json",
        "worker/version.ts",
    }
    assert "warning" not in release().stdout

    def assets(what: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "tools/kit/scripts/release_assets.py", what],
            cwd=out,
            capture_output=True,
            text=True,
        )

    assert assets("build").stdout.strip() == "release:assets"
    missing = assets("files")
    assert missing.returncode == 1
    assert "dist/*.zip: no such file" in missing.stderr
    (out / "dist").mkdir()
    (out / "dist" / "setup.zip").write_bytes(b"zip")
    assert assets("files").stdout.split() == ["dist/setup.zip"]

    # a stamp that does not match once stops the release before anything changes
    (out / "worker" / "version.ts").write_text("nothing\n")
    git(out, "commit", "-qam", "broken stamp")
    refused = release("patch", "--yes")
    assert refused.returncode == 1
    assert "matches 0 times" in refused.stderr
    assert '"version": "0.1.1"' in (out / "custom_components/demo_thing/manifest.json").read_text()


def test_copier_version_is_the_same_everywhere() -> None:
    """Components update with the copier the template is tested with (and the README creates)."""
    tested = re.search(r'"copier==([^"]+)"', (ROOT / "pyproject.toml").read_text())
    update = (ROOT / "template" / "tools" / "kit" / "scripts" / "kit.py").read_text()
    used = re.search(r'^COPIER_VERSION = "(\S+)"$', update, re.M)
    assert tested
    assert used
    assert used.group(1) == tested.group(1)
    for doc in ("README.md", "copier.yml"):
        assert f"uvx copier=={tested.group(1)} copy" in (ROOT / doc).read_text()
    pyproject = (ROOT / "template" / "pyproject.toml.jinja").read_text()
    assert "copier" not in pyproject, "copier is not a dev dependency of components"


def test_the_kit_version_is_the_home_assistant_it_is_for() -> None:
    """The newest CHANGELOG.md section is ha_version (copier.yml's default), or ha_version and a
    fourth number for kit changes before the next Home Assistant release (tools/release.py)."""
    release.check_version(
        release.newest_version((ROOT / "CHANGELOG.md").read_text()),
        release.ha_version((ROOT / "copier.yml").read_text()),
    )


def test_feature_uses_covers_every_copier_feature() -> None:
    """kit.py's FEATURE_USES, which `mise run kit:update` checks kit.toml against, must list every
    feature copier.yml offers (plus panel, its own question). A feature the kit ships but that is
    missing here (imaging, video once were) makes kit:update reject a component that uses it."""
    kit_py = (ROOT / "template/tools/kit/scripts/kit.py").read_text()
    block = re.search(r"FEATURE_USES = \{(.*?)\n\}", kit_py, re.S)
    assert block is not None
    known = set(re.findall(r'"(\w+)":', block.group(1)))
    choices = set(yaml.safe_load((ROOT / "copier.yml").read_text())["features"]["choices"])
    missing = sorted(choices - known)
    assert not missing, f"FEATURE_USES is missing copier features: {missing}"
    extra = sorted(known - choices - {"panel"})
    assert not extra, f"FEATURE_USES has keys not in copier.yml features: {extra}"


def test_kit_update_passes_an_unknown_feature_to_copier(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A kit.toml feature the installed kit.py does not know (one newer than the component's kit)
    is a warning passed through, not a hard error: otherwise a component could never adopt a
    feature newer than its own kit.py, which validates before copier brings the new one."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "kit_under_test", ROOT / "template/tools/kit/scripts/kit.py"
    )
    assert spec is not None
    assert spec.loader is not None
    kit_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit_mod)

    (tmp_path / "kit.toml").write_text('features = ["actions", "a_future_feature"]\n')
    (tmp_path / ".copier-answers.yml").write_text("features:\n- actions\npanel: false\n")
    monkeypatch.chdir(tmp_path)
    wanted, _now = kit_mod.features_wanted()  # must not raise
    assert "a_future_feature" in wanted
    assert "a_future_feature" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("version", "ok"),
    [("2026.12.0", True), ("2026.12.0.3", True), ("2026.12.1", False), ("0.1.0", False)],
)
def test_release_versions_follow_home_assistant(version: str, ok: bool) -> None:
    if ok:
        release.check_version(version, "2026.12.0")
    else:
        refused = re.escape("not for Home Assistant 2026.12.0")
        with pytest.raises(release.ReleaseError, match=refused):
            release.check_version(version, "2026.12.0")


def test_release_plans_the_tag_from_the_remote(tmp_path: Path) -> None:
    """release.yaml tags on merge: the tag is still to create until the remote has it."""
    remote, repo = tmp_path / "remote.git", tmp_path / "kit"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    shutil.copy(ROOT / "copier.yml", repo / "copier.yml")
    ha = release.ha_version((ROOT / "copier.yml").read_text())
    (repo / "CHANGELOG.md").write_text(f"# Changelog\n\n## {ha}\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "kit")
    git(repo, "remote", "add", "origin", str(remote))

    assert release.plan("origin", repo) == (f"v{ha}", True)  # the remote has no tag yet
    assert not release.on_remote("origin", f"v{ha}", repo)
    git(repo, "tag", "-a", f"v{ha}", "-m", "x")  # a tag only here is not a release
    assert release.plan("origin", repo) == (f"v{ha}", True)
    git(repo, "push", "-q", "origin", f"v{ha}")  # the remote is the source of truth
    assert release.plan("origin", repo) == (f"v{ha}", False)
    assert release.on_remote("origin", f"v{ha}", repo)

    (repo / "CHANGELOG.md").write_text("# Changelog\n\n## 1.0.0\n")  # not copier.yml's ha_version
    with pytest.raises(release.ReleaseError, match="not for Home Assistant"):
        release.plan("origin", repo)


def test_release_tags_without_a_configured_git_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """release.yaml's tag job runs on a fresh checkout with no git identity; the annotated tag
    is still created (and pushed), because release.py supplies the tagger inline."""
    remote, repo = tmp_path / "remote.git", tmp_path / "kit"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    git(repo, "commit", "-q", "--allow-empty", "-m", "seed")  # a HEAD to tag
    git(repo, "remote", "add", "origin", str(remote))

    # Strip every identity, as a fresh CI runner has, and forbid auto-detection, so tagging fails
    # unless release.py passes one: without the fix this raises "Committer identity unknown".
    for var in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.delenv(var, raising=False)
    config = tmp_path / "gitconfig"
    config.write_text("[user]\n\tuseConfigOnly = true\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(tmp_path / "nonexistent"))

    release.tag_and_push("v9.9.9", "ha-integration-kit 9.9.9", "origin", repo)
    assert release.on_remote("origin", "v9.9.9", repo)


def test_kit_status_shows_the_version_and_edited_template_files(
    template: Path, tmp_path: Path
) -> None:
    out = generate(template, tmp_path / "ha-demo-thing", panel=True)
    script = out / "tools" / "kit" / "scripts" / "kit_status.py"

    def status() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script)], cwd=out, capture_output=True, text=True, check=False
        )

    first = status()
    assert first.returncode == 0, first.stdout + first.stderr
    assert "version    v0.1.0" in first.stdout
    assert "newest     v0.1.0 (up to date)" in first.stdout
    assert "kit files unchanged" in first.stdout

    git(template, "tag", "v0.2.0.1")  # a fourth number: a kit change for the same Home Assistant
    kit = out / "custom_components" / "demo_thing" / "_kit" / "panel.py"
    kit.write_text(kit.read_text() + "# local edit\n")
    second = status()
    assert second.returncode == 1
    assert "newest     v0.2.0.1: mise run kit:update" in second.stdout
    assert "  custom_components/demo_thing/_kit/panel.py" in second.stdout

    kit.write_text(kit.read_text().removesuffix("# local edit\n"))
    answers = out / ".copier-answers.yml"
    released = answers.read_text()
    for commit, expected in [
        # kit:update -- --vcs-ref <commit> after the newest release: no plain kit:update (copier
        # refuses it as a downgrade) until a newer one
        ("v0.2.0.1-2-gabc1234", "newest     v0.2.0.1; this is 2 kit commits after v0.2.0.1"),
        ("v0.1.0-1-gabc1234", "newest     v0.2.0.1: mise run kit:update"),
    ]:
        answers.write_text(released.replace("_commit: v0.1.0", f"_commit: {commit}"))
        assert expected in status().stdout, commit
    answers.write_text(released)
    (out / "tools" / "kit" / "scripts" / "own.py").write_text("")
    third = status()
    assert third.returncode == 1
    assert "kit files unchanged" in third.stdout
    assert "  tools/kit/scripts/own.py" in third.stdout


def test_without_the_starter_only_tooling_and_kit_are_written(
    template: Path, tmp_path: Path
) -> None:
    """An existing integration adopting the template keeps its own files."""
    out = generate(template, tmp_path / "ha-demo-thing", panel=True, starter=False)
    comp = out / "custom_components" / "demo_thing"
    written = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert not [
        p
        for p in written
        if p.startswith(".git/") is False
        and (
            p.startswith("tests/test_")
            or p in ("README.md", "LICENSE", "hacs.json")
            or p.startswith("frontend/src/demo")
            or p.startswith("frontend/test/demo")
        )
    ]
    assert sorted(p.name for p in comp.iterdir()) == ["_kit", "brand", "quality_scale.yaml"]
    # written when missing, kept when the integration has them (skip_if_exists)
    for name in ("AGENTS.md", "CLAUDE.md", "CHANGELOG.md"):
        assert (out / name).is_file(), name
    assert "## Unreleased" in (out / "CHANGELOG.md").read_text()  # no made-up 0.1.0
    assert (out / "tools" / "README.md").is_file()  # documents tools/, not a starter
    assert (out / "tools" / "kit" / "frontend" / "build").is_file()
    assert (out / "tools" / "kit" / "AGENTS.md").is_file()
    assert (out / "frontend" / "src" / "kit" / "kit-panel.ts").is_file()
    assert (out / "tests" / "kit" / "test_kit.py").is_file()
    assert "starter: false" in (out / ".copier-answers.yml").read_text()


def test_install_fills_config_flow_forms_from_defaults_and_answers() -> None:
    from importlib.machinery import SourceFileLoader
    import types

    scripts = ROOT / "template" / "tools" / "kit" / "scripts"
    loader = SourceFileLoader("devha", str(scripts / "{% if dev %}devha.py{% endif %}"))
    devha = types.ModuleType("devha")
    loader.exec_module(devha)

    schema = [
        {"name": "folders", "required": True, "default": ["local"]},
        {"name": "size", "required": False},
        {"name": "token", "required": True},
    ]
    assert devha.step_input(schema, {}) is None  # token: no default, no answer
    assert devha.step_input(schema, {"token": "x"}) == {"folders": ["local"], "token": "x"}
    assert devha.step_input(schema[:2], {"folders": ["a"]}) == {"folders": ["a"]}


@pytest.mark.parametrize(
    ("notes", "compare", "latest"),
    [
        ("## 1.2.0\n\nThe changes.\n", "identical", "--latest"),
        ("", "behind", "--latest"),
        ("", "diverged", "--latest=false"),  # not on the default branch: not the latest
    ],
)
def test_the_release_workflow_publishes_the_files_and_the_notes(
    tmp_path: Path, notes: str, compare: str, latest: str
) -> None:
    """The publish step's script, with `gh` recording what it was asked to do."""
    workflow = yaml.safe_load((ROOT / "template/.github/workflows/release.yaml").read_text())
    (step,) = [
        s
        for s in workflow["jobs"]["publish"]["steps"]
        if s.get("name") == "Create the GitHub release"
    ]
    release, temp, bin_ = tmp_path / "release", tmp_path / "temp", tmp_path / "bin"
    for folder in (release, temp, bin_):
        folder.mkdir()
    (release / "channel").write_text("latest\n")
    (release / "notes.md").write_text(notes)
    (release / "demo.zip").write_text("zip")
    gh = bin_ / "gh"
    gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = api ]; then printf "%s\\n" "$@" > "$TMP_OUT/api"; echo "$COMPARE"; exit; fi\n'
        'printf "%s\\n" "$@" > "$TMP_OUT/args"\n'
        'for a in "$@"; do\n'
        '  [ "$prev" = --notes-file ] && cat "$a" > "$TMP_OUT/notes"; prev=$a\n'
        "done\n"
    )
    gh.chmod(0o755)
    env = os.environ | {
        "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
        "RUNNER_TEMP": str(temp),
        "TMP_OUT": str(tmp_path),
        "GITHUB_REF_NAME": "v1.2.0",
        "GH_REPO": "MarZab/ha-demo",
        "DEFAULT_BRANCH": "main",
        "COMPARE": compare,
    }
    assert step["env"]["DEFAULT_BRANCH"] == "${{ github.event.repository.default_branch }}"
    subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], cwd=release, env=env, check=True)
    args = (tmp_path / "args").read_text().splitlines()
    assert args[:4] == ["release", "create", "v1.2.0", "--verify-tag"]
    assert latest in args
    assert "repos/MarZab/ha-demo/compare/main...v1.2.0" in (tmp_path / "api").read_text()
    assert args[-1] == "demo.zip"  # the release's files: not channel, not the notes
    assert ("--notes-file" in args) == bool(notes)
    if notes:
        assert (tmp_path / "notes").read_text() == notes


def kit_module():  # type: ignore[no-untyped-def]
    """The template's tools/kit/scripts/kit.py, loaded on its own."""
    import importlib.util

    path = ROOT / "template" / "tools" / "kit" / "scripts" / "kit.py"
    spec = importlib.util.spec_from_file_location("kit_under_test", path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_npm_installs_when_the_lock_is_behind_package_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """kit:update adds dependencies to package.json only: npm ci against the old lock fails, so
    on a dev machine npm_ready() runs npm install then and says the lock changed. Whether the lock
    is behind is in the files (package.json's dependencies against the lock's), not their times."""
    kit = kit_module()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CI", raising=False)
    package = {"dependencies": {"lit": "^3.3.3"}, "devDependencies": {"vite": "^8.4.1"}}
    lock = {"lockfileVersion": 3, "packages": {"": dict(package)}}
    (tmp_path / "package.json").write_text(json.dumps(package))
    (tmp_path / "package-lock.json").write_text(json.dumps(lock))
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / ".package-lock.json").write_text("{}")
    calls: list[str] = []

    def run(*command: str) -> None:
        calls.append(command[1])
        if command[1] == "install":  # npm writes the lock from package.json
            wanted = json.loads((tmp_path / "package.json").read_text())
            (tmp_path / "package-lock.json").write_text(
                json.dumps({"lockfileVersion": 3, "packages": {"": wanted}})
            )

    monkeypatch.setattr(kit, "run", run)
    os.utime(tmp_path / "package-lock.json", (1, 1))
    os.utime(tmp_path / "package.json")  # newer than the lock, but the same dependencies
    assert not kit.npm_lock_stale(tmp_path / "package.json", tmp_path / "package-lock.json")
    assert kit.npm_ready() is False  # current: nothing to do
    assert calls == []

    package["dependencies"]["@mdi/js"] = "7.4.47"  # the kit's new dependency
    (tmp_path / "package.json").write_text(json.dumps(package))
    os.utime(tmp_path / "package.json", (1, 1))  # even when not newer than the lock
    assert kit.npm_lock_stale(tmp_path / "package.json", tmp_path / "package-lock.json")
    assert kit.npm_ready() is True
    assert calls == ["install"]
    assert "package-lock.json changed" in capsys.readouterr().err
    assert not kit.npm_lock_stale(tmp_path / "package.json", tmp_path / "package-lock.json")

    del package["devDependencies"]  # a dependency removed: stale too
    (tmp_path / "package.json").write_text(json.dumps(package))
    assert kit.npm_lock_stale(tmp_path / "package.json", tmp_path / "package-lock.json")
    package["devDependencies"] = {"vite": "^8.4.1"}
    (tmp_path / "package.json").write_text(json.dumps(package))

    (tmp_path / "package-lock.json").touch()  # newer than node_modules: npm ci
    os.utime(tmp_path / "node_modules" / ".package-lock.json", (1, 1))
    calls.clear()
    assert kit.npm_ready() is False
    assert calls == ["ci"]


def kitlock_module():  # type: ignore[no-untyped-def]
    """The template's tools/kit/scripts/kitlock.py, loaded on its own."""
    import importlib.util

    path = ROOT / "template" / "tools" / "kit" / "scripts" / "kitlock.py"
    spec = importlib.util.spec_from_file_location("kitlock_under_test", path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


def test_kit_file_digests_ignore_windows_line_ends(tmp_path: Path) -> None:
    """A Windows checkout with core.autocrlf=true has CRLF in text files: they hash as the
    template's LF files (whose digests stay what they were), binary files as they are."""
    import hashlib

    kitlock = kitlock_module()
    lf, crlf, binary = tmp_path / "lf.py", tmp_path / "crlf.py", tmp_path / "icon.png"
    lf.write_bytes(b"a = 1\nb = 2\n")
    crlf.write_bytes(b"a = 1\r\nb = 2\r\n")
    binary.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    assert kitlock.digest(lf) == hashlib.sha256(lf.read_bytes()).hexdigest()[:16]
    assert kitlock.digest(crlf) == kitlock.digest(lf)
    assert kitlock.digest(binary) == hashlib.sha256(binary.read_bytes()).hexdigest()[:16]
    assert kit_lock.digest(crlf) == kitlock.digest(lf)  # the kit's lock writer hashes the same


def test_components_check_out_text_files_with_lf(template: Path, tmp_path: Path) -> None:
    out = generate(template, tmp_path / "ha-demo-thing")
    attributes = (out / ".gitattributes").read_text().splitlines()
    assert "* text=auto eol=lf" in attributes
    assert "*.png binary" in attributes


def test_windows_is_checked_by_the_kit_not_the_components() -> None:
    """Components run no Windows job (Home Assistant's test dependencies do not all build there);
    the kit's own CI runs a generated component's tasks on Windows (the tooling tests)."""
    component = yaml.safe_load((ROOT / "template/.github/workflows/ci.yaml").read_text())
    assert not any("windows" in str(job.get("runs-on", "")) for job in component["jobs"].values())
    kit = yaml.safe_load((ROOT / ".github/workflows/ci.yaml").read_text())
    assert kit["jobs"]["windows"]["runs-on"] == "windows-latest"
    runs = [step.get("run", "") for step in kit["jobs"]["windows"]["steps"]]
    assert "uv run pytest -m tooling -s" in runs


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


@pytest.mark.parametrize(
    ("kit_files", "dependencies"),
    [
        ([], []),
        (["http.py"], ["http"]),
        (["video.py"], ["ffmpeg"]),
        (["frontend.py", "cards.py"], ["frontend", "http"]),
        (["frontend.py", "panel.py"], ["frontend", "http", "panel_custom", "websocket_api"]),
    ],
)
def test_kit_files_say_what_manifest_and_hacs_need(
    tmp_path: Path, kit_files: list[str], dependencies: list[str]
) -> None:
    """The settings copier writes only once (manifest.json, hacs.json): a feature added later
    needs them too, the kit tests name what is missing and kit:update merges it in."""
    kitlock = kitlock_module()
    comp = tmp_path / "custom_components" / "demo"
    for name in kit_files:
        (comp / "_kit").mkdir(parents=True, exist_ok=True)
        (comp / "_kit" / name).write_text("")
    manifest = {"domain": "demo", "name": "Demo", "codeowners": [], "dependencies": ["zone"]}
    _write_json(comp / "manifest.json", manifest)
    _write_json(tmp_path / "hacs.json", {"name": "Demo", "country": "SI"})
    frontend = "frontend.py" in kit_files

    problems = kitlock.setting_problems(tmp_path, "demo")
    assert bool(problems) is bool(dependencies), problems
    if dependencies:
        assert any(f"manifest.json: add {dependencies} to dependencies" in p for p in problems)
    assert any("hacs.json: add" in p and "zip_release" in p for p in problems) is frontend

    changes = kitlock.complete_settings(tmp_path, "demo")
    assert bool(changes) is bool(dependencies)
    assert not kitlock.setting_problems(tmp_path, "demo")
    written = json.loads((comp / "manifest.json").read_text())
    assert written["dependencies"] == sorted(["zone", *dependencies])
    assert list(written)[:2] == ["domain", "name"]
    hacs = json.loads((tmp_path / "hacs.json").read_text())
    assert hacs["country"] == "SI"  # the component's own keys stay
    assert hacs.get("zip_release") is (True if frontend else None)
    assert hacs.get("filename") == ("demo.zip" if frontend else None)
    assert kitlock.complete_settings(tmp_path, "demo") == []  # nothing more to do


def test_kit_settings_respect_the_component_choice(tmp_path: Path) -> None:
    """A key the component set otherwise is not overwritten: the problem stays, named."""
    kitlock = kitlock_module()
    comp = tmp_path / "custom_components" / "demo"
    (comp / "_kit").mkdir(parents=True)
    (comp / "_kit" / "frontend.py").write_text("")
    _write_json(comp / "manifest.json", {"domain": "demo", "name": "Demo"})
    _write_json(tmp_path / "hacs.json", {"name": "Demo", "zip_release": False})
    kitlock.complete_settings(tmp_path, "demo")
    assert json.loads((comp / "manifest.json").read_text())["dependencies"] == ["frontend", "http"]
    problems = kitlock.setting_problems(tmp_path, "demo")
    assert len(problems) == 1
    assert '"zip_release": true' in problems[0]
    (tmp_path / "hacs.json").unlink()
    assert "add hacs.json" in kitlock.setting_problems(tmp_path, "demo")[0]


def test_update_adding_cards_completes_hacs_and_the_manifest(
    template: Path, tmp_path: Path
) -> None:
    out = generate(template, tmp_path / "ha-demo-thing", features=["dev"])
    hacs = json.loads((out / "hacs.json").read_text())
    assert "zip_release" not in hacs
    (out / "hacs.json").write_text(json.dumps(hacs | {"country": "SI"}, indent=2) + "\n")
    text = (out / "kit.toml").read_text()
    (out / "kit.toml").write_text(
        text.replace('features = ["dev"]', 'features = ["cards", "dev", "http"]')
    )
    git(out, "commit", "-qam", "cards and http")
    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.2.0")
    env = dev_machine_env()
    command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
    result = subprocess.run(command, cwd=out, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    hacs = json.loads((out / "hacs.json").read_text())
    assert hacs["zip_release"] is True
    assert hacs["filename"] == "demo_thing.zip"
    assert hacs["country"] == "SI"
    manifest = json.loads((out / "custom_components/demo_thing/manifest.json").read_text())
    assert manifest["dependencies"] == ["frontend", "http"]
    assert "hacs.json: added" in result.stdout


def _release_repo(template: Path, tmp_path: Path) -> tuple[Path, dict[str, str]]:
    out = generate(template, tmp_path / "ha-demo-thing")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(out, "remote", "add", "origin", str(origin))
    env = os.environ | {
        "DOMAIN": "demo_thing",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    return out, env


def test_release_only_from_the_default_branch_up_to_date(template: Path, tmp_path: Path) -> None:
    """release.yaml publishes a stable tag as the latest release: the release task tags the
    default branch as origin has it (another branch only with --branch, never a detached HEAD)."""
    out, env = _release_repo(template, tmp_path)

    def release(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "tools/kit/scripts/release.py", "patch", "--dry-run", *args],
            cwd=out,
            capture_output=True,
            text=True,
            env=env,
        )

    assert release().returncode == 0, release().stderr  # main, origin has no main yet
    git(out, "checkout", "-q", "-b", "feature")
    refused = release()
    assert refused.returncode == 1
    assert "on feature, not main" in refused.stderr
    assert "--branch" in refused.stderr
    assert release("--branch").returncode == 0, release("--branch").stderr
    git(out, "checkout", "-q", "--detach")
    detached = release("--branch")
    assert detached.returncode == 1
    assert "detached" in detached.stderr

    git(out, "checkout", "-q", "main")
    (out / "notes.txt").write_text("x")
    git(out, "add", "-A")
    git(out, "commit", "-qm", "notes")
    git(out, "push", "-q", "origin", "main")
    git(out, "reset", "-q", "--hard", "HEAD~1")  # behind origin/main
    behind = release()
    assert behind.returncode == 1
    assert "origin's main has commits this main does not" in behind.stderr
    git(out, "reset", "-q", "--hard", "origin/main")
    assert release().returncode == 0


def test_npm_in_ci_uses_the_lock_as_committed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In CI (CI set) the lock is never rewritten: npm ci, or a clear failure when package.json
    and package-lock.json disagree (dependencies that are not committed)."""
    kit = kit_module()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CI", "true")
    package = {"dependencies": {"lit": "^3.3.3"}}
    (tmp_path / "package.json").write_text(json.dumps(package))
    calls: list[str] = []
    monkeypatch.setattr(kit, "run", lambda *command: calls.append(command[1]))
    with pytest.raises(kit.TaskError, match=r"no package-lock\.json"):
        kit.npm_ready()
    lock = {"lockfileVersion": 3, "packages": {"": {"dependencies": {"lit": "^3.3.0"}}}}
    (tmp_path / "package-lock.json").write_text(json.dumps(lock))
    with pytest.raises(kit.TaskError, match=r"package-lock\.json does not match package\.json"):
        kit.npm_ready()
    assert calls == []
    lock["packages"][""] = package
    (tmp_path / "package-lock.json").write_text(json.dumps(lock))
    assert kit.npm_ready() is False
    assert calls == ["ci"]


def test_the_docs_script_shows_panel_code_from_the_page() -> None:
    """The docs page's script goes through the kit's build, which renames element names and
    fails on any left plain: the code it shows (the icon picker's snippet) is text in the page,
    and the script builds no element from an HTML string."""
    import html as html_module

    import webawesome_docs

    code = re.sub(r"^\s*//.*$", "", webawesome_docs.docs_ts([], []), flags=re.M)
    assert "innerHTML" not in code
    assert "<wa-" not in code  # a tag written as text
    assert '"<"' not in code  # nor glued together, which the minifier joins again
    snippet = html_module.unescape(webawesome_docs.icon_snippet())
    assert "<wa-icon .path=${MDI_NAME}></wa-icon>" in snippet
    assert "\n" not in webawesome_docs.icon_snippet()  # one line in the page's HTML


def test_the_docs_build_installs_exact_versions_without_scripts() -> None:
    import webawesome_docs

    package = webawesome_docs.docs_package("3.14.0-ha.2", "7.4.47")
    versions = package["dependencies"].values()
    assert all(re.fullmatch(r"\d+\.\d+\.\d+(-[\w.]+)?", v) for v in versions), versions
    assert package["dependencies"]["@home-assistant/webawesome"] == "3.14.0-ha.2"
    assert "--ignore-scripts" in webawesome_docs.NPM_INSTALL
