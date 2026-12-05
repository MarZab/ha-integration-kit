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
    assert not (kit / "access.py").exists()
    assert not (out / "tools" / "kit" / "scripts" / "devha.py").exists()
    assert not (out / "frontend" / "src" / "kit" / "grant-editor.ts").exists()
    assert not (out / "tools" / "kit" / "dev").exists()
    kit_toml = (out / "kit.toml").read_text()
    assert 'features = ["database", "panel"]' in kit_toml

    def update() -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "DOMAIN": "demo_thing"}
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
    assert (out / "frontend" / "src" / "kit" / "grant-editor.ts").is_file()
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
@pytest.mark.parametrize("panel", [False, True])
def test_generated_component_passes_its_check(template: Path, tmp_path: Path, panel: bool) -> None:
    out = generate(template, tmp_path / "ha-demo-thing", panel=panel)
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("VIRTUAL_ENV", "DOMAIN", "UV_PROJECT_ENVIRONMENT")
    }
    for task in ("setup", "check", "hassfest"):
        print(f"--- mise run {task}", flush=True)  # noqa: T201
        subprocess.run(["mise", "trust", "-q"], cwd=out, check=True, env=env)
        subprocess.run(["mise", "run", task], cwd=out, check=True, env=env)
    # the kit's tests also pass alone (nothing else imported the integration first)
    subprocess.run(["mise", "run", "test", "--", "tests/kit"], cwd=out, check=True, env=env)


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
    """The environment for mise in a generated component (not this repository's)."""
    skip = ("VIRTUAL_ENV", "DOMAIN", "UV_PROJECT_ENVIRONMENT")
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


def test_release_plans_the_tag_and_refuses_what_is_not_ready(tmp_path: Path) -> None:
    remote, repo = tmp_path / "remote.git", tmp_path / "kit"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    shutil.copy(ROOT / "copier.yml", repo / "copier.yml")
    ha = release.ha_version((ROOT / "copier.yml").read_text())
    (repo / "CHANGELOG.md").write_text(f"# Changelog\n\n## {ha}\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "kit")
    git(repo, "remote", "add", "origin", str(remote))

    assert release.plan("origin", repo) == (f"v{ha}", True)  # a new tag
    git(repo, "tag", "-a", f"v{ha}", "-m", "x")
    assert release.plan("origin", repo) == (f"v{ha}", False)  # tagged here: push it only

    (repo / "notes.txt").write_text("not committed")
    with pytest.raises(release.ReleaseError, match="commit or stash"):
        release.plan("origin", repo)
    (repo / "notes.txt").unlink()

    git(repo, "push", "-q", "origin", "main", f"v{ha}")
    with pytest.raises(release.ReleaseError, match="already released"):
        release.plan("origin", repo)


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


@pytest.mark.parametrize("notes", ["## 1.2.0\n\nThe changes.\n", ""])
def test_the_release_workflow_publishes_the_files_and_the_notes(tmp_path: Path, notes: str) -> None:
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
        '#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "$TMP_OUT/args"\n'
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
    }
    subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], cwd=release, env=env, check=True)
    args = (tmp_path / "args").read_text().splitlines()
    assert args[:4] == ["release", "create", "v1.2.0", "--verify-tag"]
    assert "--latest" in args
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
    npm_ready() runs npm install then and says the lock changed."""
    kit = kit_module()
    monkeypatch.chdir(tmp_path)
    package = {"dependencies": {"lit": "^3.3.3"}, "devDependencies": {"vite": "^8.4.1"}}
    lock = {"lockfileVersion": 3, "packages": {"": dict(package)}}
    (tmp_path / "package.json").write_text(json.dumps(package))
    (tmp_path / "package-lock.json").write_text(json.dumps(lock))
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / ".package-lock.json").write_text("{}")
    os.utime(tmp_path / "package.json", (1, 1))
    calls: list[str] = []

    def run(*command: str) -> None:
        calls.append(command[1])
        if command[1] == "install":  # npm writes the lock from package.json
            wanted = json.loads((tmp_path / "package.json").read_text())
            (tmp_path / "package-lock.json").write_text(
                json.dumps({"lockfileVersion": 3, "packages": {"": wanted}})
            )

    monkeypatch.setattr(kit, "run", run)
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

    os.utime(tmp_path / "package.json")  # edited after the lock: npm install too
    os.utime(tmp_path / "package-lock.json", (1, 1))
    assert kit.npm_lock_stale(tmp_path / "package.json", tmp_path / "package-lock.json")

    (tmp_path / "package-lock.json").touch()  # newer than node_modules: npm ci
    os.utime(tmp_path / "node_modules" / ".package-lock.json", (1, 1))
    os.utime(tmp_path / "package.json", (1, 1))
    calls.clear()
    assert kit.npm_ready() is False
    assert calls == ["ci"]
