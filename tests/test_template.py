"""The template renders, its lock is current, copier update carries template changes, and (marked
full) a generated component passes its own setup, check and hassfest."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
from typing import Any

from copier import run_copy, run_update
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import kit_lock  # noqa: E402
import release  # noqa: E402

# the template's workflows (only on GitHub; release.yaml only when the component releases)
WORKFLOWS = ROOT / "template" / "{% if ci_github %}.github{% endif %}" / "workflows"
RELEASE_YAML = WORKFLOWS / "{% if github_release %}release.yaml{% endif %}"
ANSWERS = {
    "domain": "demo_thing",
    "name": "Demo Thing",
    "codeowner": "example",
}
DEFAULT_FEATURES = [
    "websocket",
    "actions",
    "database",
    "grants",
    "assist",
    "entities",
    "dev",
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
        ROOT,
        src,
        ignore=shutil.ignore_patterns(
            ".git", ".venv", "__pycache__", ".*_cache", ".cache", "site", "node_modules"
        ),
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
    **settings: object,
) -> Path:
    # not copier's default (dev alone): the tests generate a component with the kit's parts
    chosen = DEFAULT_FEATURES if features is None else features
    data = ANSWERS | {"panel": panel, "starter": starter, "features": chosen} | settings
    run_copy(str(template), dst, data=data, defaults=True, quiet=True)
    git(dst, "init", "-q", "-b", "main")
    git(dst, "add", "-A")
    git(dst, "commit", "-qm", "generated")
    return dst


# the answers the component's own (rendered) Python files depend on
STARTER_SWITCHES = (
    "panel",
    "cards",
    "connection",
    "websocket",
    "http",
    "grants",
    "database",
    "video",
)


def test_every_pair_of_features_generates_clean_code(template: Path, tmp_path: Path) -> None:
    """The starter's code passes ruff check and format with none, each one, each pair and all
    of the answers its files depend on: an import only one combination needs, or one in the
    wrong place, fails here."""
    import itertools

    chosen = [(), STARTER_SWITCHES]
    chosen += [(one,) for one in STARTER_SWITCHES]
    chosen += itertools.combinations(STARTER_SWITCHES, 2)
    out = tmp_path / "pairs"
    for switches in chosen:
        dst = out / ("-".join(switches) or "none")
        data = ANSWERS | {
            "panel": "panel" in switches,
            "features": [name for name in switches if name != "panel"],
        }
        run_copy(str(template), dst, data=data, defaults=True, quiet=True)
    for command in (["check"], ["format", "--check"]):
        result = subprocess.run(
            [sys.executable, "-m", "ruff", *command, "--no-cache", str(out)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr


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
    assert manifest["documentation"] == "https://github.com/example/ha-demo-thing"
    # the panel kit, its dependencies and the frontend package only with a panel
    assert (comp / "_kit" / "panel.py").is_file() is panel
    assert (out / "tests" / "kit" / "test_panel.py").is_file() is panel
    panel_deps = ["frontend", "http", "panel_custom", "websocket_api"]
    # websocket (a default feature) needs websocket_api also without a panel
    assert manifest["dependencies"] == (panel_deps if panel else ["websocket_api"])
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
    assert "## 0.1.0\n" in (out / "CHANGELOG.md").read_text()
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
    for name in ("AGENTS.md.jinja", ".ruff.toml"):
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
    out = generate(template, tmp_path / "ha-demo-thing", panel=True, features=["actions"])
    kit = out / "custom_components" / "demo_thing" / "_kit"
    assert (kit / "services.py").is_file()
    assert (kit / "websocket.py").is_file()  # the panel brings it
    assert not (kit / "access.py").exists()
    assert not (out / "tools" / "kit" / "scripts" / "devha.py").exists()
    assert not (out / "tools" / "kit" / "dev").exists()
    kit_toml = (out / "kit.toml").read_text()
    assert 'features = ["actions", "panel"]' in kit_toml

    def update() -> subprocess.CompletedProcess[str]:
        env = dev_machine_env()
        command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
        return subprocess.run(command, cwd=out, env=env, capture_output=True, text=True)

    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.2.0")
    # grants and dev in; actions left out of the list stays (features are not removed)
    swap = 'features = ["actions", "panel"]', 'features = ["dev", "grants", "panel"]'
    (out / "kit.toml").write_text(kit_toml.replace(*swap))
    git(out, "commit", "-qam", "features")
    result = update()
    assert result.returncode == 0, result.stdout + result.stderr
    assert (kit / "access.py").is_file()
    assert (kit / "services.py").is_file()
    assert (out / "tools" / "kit" / "scripts" / "devha.py").is_file()
    assert (out / "tools" / "kit" / "dev" / "up").is_file()
    answers = (out / ".copier-answers.yml").read_text()
    assert "- grants" in answers
    assert "- actions" in answers
    assert 'features = ["actions", "dev", "grants", "panel"]' in (out / "kit.toml").read_text()
    # nothing of the component's own uses actions yet: a note names the files; grants was
    # added by this very update, so nothing is said about it
    assert "uses the actions feature yet" in result.stderr
    assert "custom_components/demo_thing/_kit/services.py" in result.stderr
    assert "delete" not in result.stderr
    assert "grants feature" not in result.stderr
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


def _kit_files_match(out: Path) -> None:
    """The component has exactly the lock's kit files its answers want (kitlock.features)."""
    kitlock = kit_lock._kitlock()
    lock = kitlock.Lock.load(out, "demo_thing")
    have = kitlock.features(out)
    missing = [p for p in lock.kit_files(have) if not (out / p).is_file()]
    extra = [p for p in lock.kit_files(have, on=False) if (out / p).exists()]
    assert not missing, missing
    assert not extra, extra


CI_TASKS = ["ci:check", "ci:hassfest", "ci:oldest-ha"]
WEEKLY_TASKS = ["weekly:beta", "weekly:stable"]


def ci_settings(out: Path) -> list[str]:
    """What ci.yaml and weekly.yaml read first (tools/kit/scripts/ci_settings.py)."""
    subprocess.run(["mise", "trust", "-q"], cwd=out, check=True, env=mise_env())
    return subprocess.run(
        [sys.executable, "tools/kit/scripts/ci_settings.py"],
        cwd=out,
        capture_output=True,
        text=True,
        check=True,
        # as on a push: in the kit's own CI the runner's event is this pull request's
        env=mise_env() | {"GITHUB_EVENT_NAME": "push"},
    ).stdout.splitlines()


DEFAULT_STEPS = ["hacs", "codeql", "dependabot", "dependency_review"]
ALL_STEPS = [*DEFAULT_STEPS, "scorecard", "windows"]


def test_repository_settings_default(template: Path, tmp_path: Path) -> None:
    """GitHub CI with its default steps (all but Scorecard), released directly."""
    out = generate(template, tmp_path / "ha-demo-thing")
    workflows = sorted(p.name for p in (out / ".github" / "workflows").iterdir())
    assert workflows == [
        "ci.yaml",
        "codeql.yaml",
        "dependency-review.yaml",
        "release.yaml",
        "weekly.yaml",
    ]
    assert (out / ".github" / "dependabot.yml").is_file()
    assert (out / "hacs.json").is_file()
    assert "HACS" in (out / "README.md").read_text()
    manifest = json.loads((out / "custom_components/demo_thing/manifest.json").read_text())
    assert manifest["documentation"] == "https://github.com/example/ha-demo-thing"
    assert manifest["issue_tracker"] == "https://github.com/example/ha-demo-thing/issues"
    assert manifest["codeowners"] == ["@example"]
    kit_toml = tomllib.loads((out / "kit.toml").read_text())
    assert kit_toml["repository"] == "https://github.com/example/ha-demo-thing"
    assert kit_toml["release"] == "github"
    assert kit_toml["ci"]["github"] == {"steps": DEFAULT_STEPS, "pull_request": []}
    # a pull request waits for neither CodeQL nor HACS's validation unless pull_request says so
    codeql = yaml.safe_load((out / ".github/workflows/codeql.yaml").read_text())
    assert set(codeql[True]) == {"push", "schedule"}  # YAML 1.1 reads the key `on` as True
    review = yaml.safe_load((out / ".github/workflows/dependency-review.yaml").read_text())
    assert set(review[True]) == {"push"}
    refs = review["jobs"]["review"]["steps"][0]["with"]  # a push names what to compare
    assert refs["base-ref"] == "${{ github.event.pull_request.base.sha || github.event.before }}"
    assert refs["head-ref"] == "${{ github.event.pull_request.head.sha || github.sha }}"
    assert kit_toml["ci"]["checks"] == ["check", "oldest-ha", "hassfest"]
    assert kit_toml["ci"]["weekly"] == ["stable", "beta"]
    # CI runs every ci:* and weekly:* task: the kit's, as [ci] lists them
    assert ci_settings(out) == [
        f"run={json.dumps(CI_TASKS)}",
        f"weekly={json.dumps(WEEKLY_TASKS)}",
        f"steps={json.dumps(DEFAULT_STEPS)}",
    ]
    assert "next_ha" not in kit_toml["features"]
    assert (out / "tools/kit/release").is_file()
    _kit_files_match(out)


def test_repository_settings_github_pr_and_every_step(template: Path, tmp_path: Path) -> None:
    """release = "github-pr" brings the kit's release-on-merge.yaml; each GitHub
    step its file, CodeQL and Dependabot for TypeScript and npm too with a frontend."""
    out = generate(
        template,
        tmp_path / "ha-demo-thing",
        panel=True,
        release="github-pr",
        ci_github_steps=ALL_STEPS,
    )
    workflows = out / ".github" / "workflows"
    names = sorted(p.name for p in workflows.iterdir())
    assert names == [
        "ci.yaml",
        "codeql.yaml",
        "dependency-review.yaml",
        "release-on-merge.yaml",
        "release.yaml",
        "scorecard.yaml",
        "weekly.yaml",
    ]
    merge = yaml.safe_load((workflows / "release-on-merge.yaml").read_text())
    tag, push = merge["jobs"]["tag"], merge["jobs"]["push"]
    assert tag["steps"][-1]["run"] == "mise exec -- python3 tools/kit/scripts/kit.py release:tag"
    # the tag job, which installs tools, can only read; the push job has the token that can
    # write and runs nothing but git
    assert "permissions" not in tag
    assert merge["permissions"] == {"contents": "read"}
    assert "token" not in json.dumps(tag).lower()
    assert push["permissions"] == {"contents": "write"}
    assert push["if"] == "needs.tag.outputs.created == 'true'"
    assert [step.get("uses", "").split("@")[0] for step in push["steps"]] == [
        "actions/checkout",
        "",
    ]
    assert push["steps"][0]["with"]["persist-credentials"] is False
    assert "refs/tags/${TAG}" in push["steps"][-1]["run"]
    assert merge["jobs"]["release"]["needs"] == ["tag", "push"]
    assert merge["jobs"]["release"]["uses"] == "./.github/workflows/release.yaml"
    assert merge["jobs"]["release"]["with"]["tag"] == "${{ needs.tag.outputs.tag }}"
    assert (out / "tools/kit/release").is_file()
    codeql = yaml.safe_load((workflows / "codeql.yaml").read_text())
    matrix = codeql["jobs"]["analyze"]["strategy"]["matrix"]["language"]
    assert matrix == ["python", "javascript-typescript", "actions"]
    init = [s for s in codeql["jobs"]["analyze"]["steps"] if "codeql-action/init" in s["uses"]]
    assert init[0]["with"]["languages"] == "${{ matrix.language }}"  # GitHub's, not copier's
    dependabot = yaml.safe_load((out / ".github" / "dependabot.yml").read_text())
    ecosystems = {u["package-ecosystem"]: u for u in dependabot["updates"]}
    assert sorted(ecosystems) == ["github-actions", "npm", "uv"]
    assert all(u["open-pull-requests-limit"] == 0 for u in ecosystems.values())  # security only
    kit_toml = tomllib.loads((out / "kit.toml").read_text())
    assert kit_toml["release"] == "github-pr"
    assert kit_toml["ci"]["github"]["steps"] == ALL_STEPS
    _kit_files_match(out)

    backend = generate(template, tmp_path / "backend", ci_github_steps=["codeql", "dependabot"])
    codeql = yaml.safe_load((backend / ".github/workflows/codeql.yaml").read_text())
    assert codeql["jobs"]["analyze"]["strategy"]["matrix"]["language"] == ["python", "actions"]
    dependabot = yaml.safe_load((backend / ".github/dependabot.yml").read_text())
    assert sorted(u["package-ecosystem"] for u in dependabot["updates"]) == ["github-actions", "uv"]
    # without the hacs step: no hacs.json, and ci.yaml's HACS job is skipped (it reads the steps)
    assert not (backend / "hacs.json").exists()
    assert "HACS" not in (backend / "README.md").read_text()
    ci = yaml.safe_load((backend / ".github/workflows/ci.yaml").read_text())
    assert ci["jobs"]["hacs"]["if"] == "contains(fromJSON(needs.settings.outputs.steps), 'hacs')"
    assert ci["jobs"]["run"]["strategy"]["matrix"]["task"] == (
        "${{ fromJSON(needs.settings.outputs.run) }}"
    )
    _kit_files_match(backend)


def test_a_github_repository_without_github_ci(template: Path, tmp_path: Path) -> None:
    """The repository only gives the links: on GitHub without CI there is no .github/, no
    hacs.json, and a direct release is a tag only."""
    out = generate(template, tmp_path / "ha-demo-thing", ci_github=False)
    assert not (out / ".github").exists()
    assert not (out / "hacs.json").exists()
    manifest = json.loads((out / "custom_components/demo_thing/manifest.json").read_text())
    assert manifest["issue_tracker"] == "https://github.com/example/ha-demo-thing/issues"
    kit_toml = tomllib.loads((out / "kit.toml").read_text())
    assert "github" not in kit_toml["ci"]  # no block: no GitHub CI
    _kit_files_match(out)
    env = os.environ | {"DOMAIN": "demo_thing"}
    assert "the tag is the release" in _release(out, env, "0.1.0", "--dry-run").stdout


def test_the_owner_is_asked_and_the_license_chosen(template: Path, tmp_path: Path) -> None:
    """No default owner (the kit's author is not everyone's): copier stops without one. The
    repository's default URL, the codeowner and the license's copyright line follow it; the
    license is MIT unless chosen, and "none" writes no LICENSE."""
    answers = {"domain": "demo_thing"}
    with pytest.raises(ValueError, match="codeowner"):
        run_copy(str(template), tmp_path / "none", data=answers, defaults=True, quiet=True)
    out = generate(template, tmp_path / "mit", codeowner="some-one")
    manifest = json.loads((out / "custom_components/demo_thing/manifest.json").read_text())
    assert manifest["codeowners"] == ["@some-one"]
    assert manifest["documentation"] == "https://github.com/some-one/ha-demo-thing"
    text = (out / "LICENSE").read_text()
    assert text.startswith("MIT License\n\nCopyright (c) some-one\n")
    assert text.endswith("SOFTWARE.\n")
    out = generate(template, tmp_path / "apache", license="Apache-2.0")
    text = (out / "LICENSE").read_text()
    assert "Apache License" in text.splitlines()[1]
    assert "Version 2.0, January 2004" in text
    assert text.endswith("END OF TERMS AND CONDITIONS\n")
    assert "{%" not in text
    out = generate(template, tmp_path / "nolicense", license="none")
    assert not (out / "LICENSE").exists()
    with pytest.raises(ValueError, match="GitHub user name"):
        generate(template, tmp_path / "bad", codeowner="not a name")


def test_a_repository_elsewhere(template: Path, tmp_path: Path) -> None:
    """Not on GitHub: the documentation link is the repository, with no issue tracker; HACS's
    install text is left out."""
    out = generate(
        template,
        tmp_path / "ha-demo-thing",
        panel=True,
        repository="https://example.com/demo",
        ci_github=False,
    )
    assert not (out / ".github").exists()
    assert not (out / "hacs.json").exists()
    manifest = json.loads((out / "custom_components/demo_thing/manifest.json").read_text())
    assert manifest["documentation"] == "https://example.com/demo"
    assert "issue_tracker" not in manifest
    assert manifest["codeowners"] == ["@example"]
    assert "HACS" not in (out / "README.md").read_text()
    _kit_files_match(out)
    kitlock = kit_lock._kitlock()
    assert kitlock.setting_problems(out, "demo_thing") == []  # no hacs.json wanted


def test_release_tag_publishes_nothing(template: Path, tmp_path: Path) -> None:
    """release = "tag" with GitHub CI: the release task tags, no workflow publishes."""
    out = generate(template, tmp_path / "ha-demo-thing", release="tag")
    names = sorted(p.name for p in (out / ".github/workflows").iterdir())
    assert "ci.yaml" in names
    assert "release.yaml" not in names
    assert (out / "tools/kit/release").is_file()
    env = os.environ | {"DOMAIN": "demo_thing"}
    plan = _release(out, env, "0.1.0", "--dry-run").stdout
    assert "directly (release: tag)" in plan
    assert "the tag is the release" in plan
    _kit_files_match(out)


def test_repository_settings_pr_needs_github_ci(template: Path, tmp_path: Path) -> None:
    for mode in ("github", "github-pr"):
        with pytest.raises(ValueError, match=f"{mode} needs GitHub CI"):
            generate(template, tmp_path / mode, ci_github=False, release=mode)


def test_release_none_releases_nothing(template: Path, tmp_path: Path) -> None:
    """release = "none": no release workflow, no release task and none of the release scripts;
    a "tag" release has the task without the scripts only a GitHub release runs."""
    out = generate(template, tmp_path / "ha-demo-thing", release="none")
    assert not (out / "tools/kit/release").exists()
    names = sorted(p.name for p in (out / ".github/workflows").iterdir())
    assert "release.yaml" not in names
    assert "release-on-merge.yaml" not in names
    assert not list((out / "tools/kit/scripts").glob("release*"))
    tagged = generate(template, tmp_path / "ha-tagged", release="tag")
    scripts = sorted(p.name for p in (tagged / "tools/kit/scripts").glob("release*"))
    assert scripts == ["release.py", "release_assets.py"]
    _kit_files_match(out)


def test_kit_update_follows_the_repository_settings(template: Path, tmp_path: Path) -> None:
    """A setting changed in kit.toml changes the files on the next kit:update; taking the
    [ci.github] block away turns GitHub CI off (its files stay, as every update leaves them)."""
    out = generate(template, tmp_path / "ha-demo-thing")

    def update() -> subprocess.CompletedProcess[str]:
        command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
        env = dev_machine_env()
        return subprocess.run(command, cwd=out, env=env, capture_output=True, text=True)

    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.2.0")
    kit_toml = (out / "kit.toml").read_text()
    kit_toml = kit_toml.replace('release = "github"', 'release = "github-pr"')
    steps = f"steps = {json.dumps(DEFAULT_STEPS)}"
    assert steps in kit_toml
    kit_toml = kit_toml.replace(steps, 'steps = ["codeql", "scorecard"]')
    (out / "kit.toml").write_text(kit_toml)
    kit_toml = (out / "kit.toml").read_text()
    kit_toml = kit_toml.replace('"oldest-ha", "hassfest"]', '"oldest-ha"]')
    kit_toml = kit_toml.replace('weekly = ["stable", "beta"]', 'weekly = ["stable"]')
    (out / "kit.toml").write_text(kit_toml)
    # a check of the component's own: a ci:* task in tools/tasks/ci/
    e2e = out / "tools/tasks/ci/e2e"
    e2e.parent.mkdir(parents=True)
    e2e.write_text(
        '#!/usr/bin/env -S uv run --no-project --quiet python\n# MISE description="CI: e2e"\n'
    )
    e2e.chmod(0o755)
    git(out, "add", "-A")
    git(out, "commit", "-qam", "settings")
    result = update()
    assert result.returncode == 0, result.stdout + result.stderr
    workflows = out / ".github" / "workflows"
    assert (workflows / "release-on-merge.yaml").is_file()
    assert (workflows / "scorecard.yaml").is_file()
    answers = (out / ".copier-answers.yml").read_text()
    assert "release: github-pr" in answers
    assert "- scorecard" in answers
    assert "- hacs" not in answers
    assert ci_settings(out) == [
        'run=["ci:check", "ci:e2e", "ci:oldest-ha"]',
        'weekly=["weekly:stable"]',
        'steps=["codeql", "scorecard"]',
    ]

    git(out, "add", "-A")
    git(out, "commit", "-qm", "updated")
    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.3.0")
    kit_toml = (out / "kit.toml").read_text()
    kit_toml = kit_toml.replace('release = "github-pr"', 'release = "tag"')
    kit_toml = re.sub(r"\[ci\.github\]\n(\w+ = .*\n)*", "", kit_toml)
    (out / "kit.toml").write_text(kit_toml)
    git(out, "commit", "-qam", "no CI")
    result = update()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ci_github: false" in (out / ".copier-answers.yml").read_text()
    # the kit removes files only in its own folders: the workflows stay, with a warning
    assert (out / ".github/workflows/ci.yaml").is_file()
    assert "warning: kept .github/workflows/ci.yaml" in result.stderr


@pytest.mark.full
@pytest.mark.parametrize(
    ("panel", "extra"),
    [
        (False, ["connection", "imaging", "video"]),
        (True, None),
        (True, ["http", "imaging", "video", "cards"]),
    ],
    ids=["backend", "panel", "panel-cards-http-media"],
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
    cards = out / "custom_components/demo_thing/frontend/demo-thing-cards.js"
    if extra and "cards" in extra:
        # Home Assistant loads the cards module on every page: the starter's one card, with what
        # it imports at once (not the theme variables, loaded with the first card), stays small
        text = cards.read_text()
        assert 'import("./chunks/theme-controller' in text
        static = re.findall(r'from"\./(chunks/[^"]+)"', text)
        size = cards.stat().st_size + sum((cards.parent / c).stat().st_size for c in static)
        assert size < 40_000, f"the cards module loads {size} bytes on every page"


@pytest.mark.beta
def test_generated_component_works_on_the_newest_beta(template: Path, tmp_path: Path) -> None:
    """What the next Home Assistant breaks in the kit shows here, weeks before a component moves."""
    features = [*DEFAULT_FEATURES, "connection", "http", "imaging", "video", "cards"]
    out = generate(template, tmp_path / "ha-demo-thing", panel=True, features=features)
    # as an entry of a component that has raised its version since
    flow = out / "custom_components" / "demo_thing" / "config_flow.py"
    text = flow.read_text()
    assert text.count("    VERSION = 1\n") == 1
    flow.write_text(text.replace("    VERSION = 1\n", "    VERSION = 2\n"))
    setup = out / "custom_components" / "demo_thing" / "__init__.py"
    setup.write_text(
        setup.read_text()
        + "\n\nasync def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:\n"
        + "    hass.config_entries.async_update_entry(entry, version=2)\n    return True\n"
    )
    env = mise_env()
    subprocess.run(["mise", "trust", "-q"], cwd=out, check=True, env=env)
    for task in ("setup", "weekly:beta"):
        subprocess.run(["mise", "run", task], cwd=out, check=True, env=env)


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
        if path.suffix in (".md", ".jinja", ".yaml", ".toml") or path.name.endswith(
            "compose.yaml{% endif %}"
        ):
            continue  # AGENTS.md, compose.yaml, .ruff.toml: not tasks
        text = path.read_text()
        assert text.startswith("#!/usr/bin/env -S uv run --no-project --quiet python\n"), path
        assert os.access(path, os.X_OK), f"{path} is not executable"
        rel = re.sub(r"\{%.*?%\}", "", path.relative_to(folder).as_posix())
        parts = rel.removesuffix("/_default").split("/")  # a folder's own task (release)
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


def _release(out: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "tools/kit/scripts/release.py", *args],
        cwd=out,
        capture_output=True,
        text=True,
        env=env,
    )


def test_release_opens_a_release_branch_with_the_stamps(template: Path, tmp_path: Path) -> None:
    """With release = "github-pr", `mise run release X.Y.Z` pushes the branch release-X.Y.Z with the
    version (manifest.json, the stamps) and CHANGELOG.md, for a pull request: no tag, nothing
    pushed to main."""
    out, env = _release_repo(template, tmp_path, release="github-pr")
    assert (out / ".github/workflows/release-on-merge.yaml").is_file()
    with (out / "pyproject.toml").open("a") as file:
        file.write(RELEASE_EXTRAS)
    (out / "worker").mkdir()
    (out / "worker" / "version.ts").write_text('export const VERSION = "0.0.0";\n')
    git(out, "add", "-A")
    git(out, "commit", "-qm", "extras")
    git(out, "push", "-q", "origin", "main")
    main_before = git(out, "rev-parse", "main")

    def release(*args: str) -> subprocess.CompletedProcess[str]:
        return _release(out, env, *args)

    shown = release()
    assert "worker/version.ts says 0.0.0, not 0.1.0" in shown.stdout
    assert "mise run release 0.1.0" in shown.stdout  # no `--` needed
    # the CHANGELOG section is the release's text: required
    git(out, "tag", "v0.1.0")
    git(out, "push", "-q", "origin", "v0.1.0")
    git(out, "tag", "-d", "v0.1.0")  # CI made it on origin, and it is not fetched yet
    assert "0.1.0 is not newer than 0.1.0" in release("0.1.0", "--dry-run").stderr
    refused = release("0.1.1", "--dry-run")
    assert refused.returncode == 1
    assert "CHANGELOG.md has no '## 0.1.1' section" in refused.stderr
    # written but not committed: it goes into the release commit
    changelog = out / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text().replace("## 0.1.0", "## 0.1.1\n\nA fix.\n\n## 0.1.0")
    )
    plan = release("0.1.1", "--dry-run")
    assert plan.returncode == 0, plan.stderr
    assert "branch release-0.1.1 off main" in plan.stdout
    assert "worker/version.ts: the version written as 0.1.1" in plan.stdout
    assert "through a pull request (release: github-pr)" in plan.stdout
    done = release("0.1.1", "--yes")
    assert done.returncode == 0, done.stderr
    assert git(out, "rev-parse", "--abbrev-ref", "HEAD").strip() == "release-0.1.1"
    assert not git(out, "status", "--porcelain").strip()
    assert set(git(out, "show", "--name-only", "--format=", "HEAD").split()) == {
        "CHANGELOG.md",
        "custom_components/demo_thing/manifest.json",
        "worker/version.ts",
    }
    assert git(out, "log", "-1", "--format=%s").strip() == "Release v0.1.1"
    assert 'VERSION = "0.1.1"' in (out / "worker" / "version.ts").read_text()
    origin = tmp_path / "origin.git"
    assert git(origin, "rev-parse", "release-0.1.1") == git(out, "rev-parse", "HEAD")
    assert git(origin, "rev-parse", "main") == main_before  # main is the pull request's
    assert git(origin, "tag", "--list").split() == ["v0.1.0"]  # tagged only after the merge
    assert not git(out, "tag", "--list").strip()

    # the branch is open: a second release of the version is refused
    git(out, "switch", "-q", "main")
    git(out, "branch", "-q", "-D", "release-0.1.1")
    again = release("0.1.1", "--dry-run")
    assert again.returncode == 1
    assert "origin already has branch release-0.1.1" in again.stderr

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
    refused = release("0.1.1", "--yes")
    assert refused.returncode == 1
    assert "matches 0 times" in refused.stderr
    assert '"version": "0.1.0"' in (out / "custom_components/demo_thing/manifest.json").read_text()
    assert git(out, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"


def test_release_tag_after_the_merge(template: Path, tmp_path: Path) -> None:
    """kit.py release:tag (release.py --tag; CI, after the merge, no git identity) tags
    manifest.json's version here (the workflow pushes it), once, only when the push brought the
    release task's commit and CHANGELOG.md has the section, and tells the workflow what it did."""
    out, env = _release_repo(template, tmp_path)
    ci = {k: v for k, v in env.items() if not k.startswith("GIT_")}
    ci |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(tmp_path)}
    output = tmp_path / "github_output"
    ci["GITHUB_OUTPUT"] = str(output)
    git(out, "push", "-q", "origin", "main")
    origin = tmp_path / "origin.git"
    manifest = out / "custom_components/demo_thing/manifest.json"

    def tag_run(said: str, written: str) -> None:
        output.unlink(missing_ok=True)
        result = _release(out, ci, "--tag")
        assert result.returncode == 0, result.stderr
        assert said in result.stdout, result.stdout
        assert output.read_text() == written

    # a new component's first push: the starter's 0.1.0 has its section, but nobody released it
    tag_run("no commit 'Release v0.1.0' since the last release", "tag=v0.1.0\ncreated=false\n")
    assert git(out, "tag", "--list") == ""

    git(out, "commit", "-q", "--allow-empty", "-m", "Release v0.1.0")
    tag_run("tagged v0.1.0", "tag=v0.1.0\ncreated=true\nmessage=Demo Thing 0.1.0\n")
    assert git(out, "rev-parse", "v0.1.0^{commit}") == git(out, "rev-parse", "HEAD")
    assert "github-actions[bot]" in git(out, "for-each-ref", "--format=%(taggername)", "refs/tags")
    assert git(origin, "tag", "--list") == ""  # the workflow's last step pushes it
    tag_run("v0.1.0 already exists", "tag=v0.1.0\ncreated=false\n")

    # a version set by hand: not without its CHANGELOG section, and not with it either
    manifest.write_text(manifest.read_text().replace('"0.1.0"', '"0.1.5"'))
    git(out, "commit", "-qam", "version by hand")
    tag_run("no '## 0.1.5' section", "tag=v0.1.5\ncreated=false\n")
    changelog = out / "CHANGELOG.md"
    changelog.write_text(changelog.read_text().replace("## 0.1.0", "## 0.1.5\n\nx\n\n## 0.1.0"))
    git(out, "commit", "-qam", "Release v0.1.0")  # an older release's subject does not count
    tag_run("no commit 'Release v0.1.5' since the last release", "tag=v0.1.5\ncreated=false\n")

    # a squash merge names the release commit with the pull request's number
    git(out, "commit", "-q", "--allow-empty", "-m", "Release v0.1.5 (#12)")
    tag_run("tagged v0.1.5", "tag=v0.1.5\ncreated=true\nmessage=Demo Thing 0.1.5\n")
    assert git(out, "tag", "--list").split() == ["v0.1.0", "v0.1.5"]


def test_the_kit_own_ci_is_the_template(tmp_path: Path) -> None:
    """The kit's workflows are written from the ones a component gets (tools/own_ci.py, mise run
    lock), its checks are ci:* and weekly:* tasks as a component's, and its tag job keeps the
    token to the last step."""
    import own_ci

    assert own_ci.main(["--check"]) == 0
    own = ROOT / ".github" / "workflows"
    assert sorted(p.name for p in own.iterdir()) == [
        "ci.yaml",
        "codeql.yaml",
        "dependency-review.yaml",
        "docs.yaml",
        "release.yaml",
        "weekly.yaml",
    ]
    ci = yaml.safe_load((own / "ci.yaml").read_text())
    assert sorted(ci["jobs"]) == ["run", "settings"]
    assert "template/tools/kit/scripts/ci_settings.py" in ci["jobs"]["settings"]["steps"][-1]["run"]
    codeql = yaml.safe_load((own / "codeql.yaml").read_text())
    assert codeql["jobs"]["analyze"]["strategy"]["matrix"]["language"] == [
        "python",
        "javascript-typescript",
        "actions",
    ]
    for folder, names in (("ci", ["lint", "test", "test-full"]), ("weekly", ["beta", "drift"])):
        tasks = sorted((ROOT / "tools" / "tasks" / folder).iterdir())
        assert [t.name for t in tasks] == names
        assert all(os.access(t, os.X_OK) for t in tasks)
    jobs = yaml.safe_load((own / "release.yaml").read_text())["jobs"]
    assert "permissions" not in jobs["tag"]
    assert "token" not in json.dumps(jobs["tag"]).lower()
    assert jobs["push"]["permissions"] == {"contents": "write"}
    assert [s.get("uses", "").split("@")[0] for s in jobs["push"]["steps"]] == [
        "actions/checkout",
        "",
    ]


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
    (tmp_path / "kit.toml").write_text('features = "actions"\n')
    with pytest.raises(kit_mod.TaskError, match="features is a list"):
        kit_mod.features_wanted()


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

    release.tag_here("v9.9.9", "ha-integration-kit 9.9.9", repo)
    assert release.released("v9.9.9", "origin", repo)
    assert not release.on_remote("origin", "v9.9.9", repo)  # release.yaml's last step pushes it


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ('colour = "red"\n[ci]', "kit.toml: unknown colour (it holds"),
        ('[ci]\nnightly = ["x"]', "kit.toml: unknown [ci] nightly"),
        ('release = "nope"', "kit.toml: release cannot be 'nope': one of none, tag"),
        ('checks = ["check", "smoke"]', "kit.toml: checks cannot be 'smoke': one of check"),
        ('steps = ["hacs", "sonar"]', "kit.toml: steps cannot be 'sonar'"),
        ('pull_request = ["dependabot"]', "kit.toml: pull_request cannot be 'dependabot'"),
    ],
)
def test_kit_toml_with_an_unknown_key_or_value_is_refused_in_one_line(
    template: Path, tmp_path: Path, change: str, said: str
) -> None:
    out = generate(template, tmp_path / "ha-demo-thing")
    text = (out / "kit.toml").read_text()
    key = change.split(" = ")[0].split("\n")[-1]
    line = next((x for x in text.splitlines() if x.startswith(f"{key} = ")), "[ci]")
    assert line in text
    (out / "kit.toml").write_text(text.replace(line, change, 1))
    git(out, "commit", "-qam", "setting")
    command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
    result = subprocess.run(command, cwd=out, env=dev_machine_env(), capture_output=True, text=True)
    assert result.returncode == 1
    assert said in result.stderr, result.stderr
    assert "Traceback" not in result.stderr
    assert len(result.stderr.strip().splitlines()) == 1
    assert git(out, "status", "--porcelain") == ""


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
    assert second.returncode == 0  # an edit warns, as in the kit test
    assert "newest     v0.2.0.1: mise run kit:update" in second.stdout
    assert "warning: edited here" in second.stdout
    assert "  custom_components/demo_thing/_kit/panel.py" in second.stdout

    # a workflow the kit renders (with or without a frontend) is a kit file too
    codeql = out / ".github" / "workflows" / "codeql.yaml"
    workflow = codeql.read_text()
    assert "  .github/workflows/codeql.yaml" not in second.stdout
    codeql.write_text(workflow.replace("cron:", "cron:  "))
    assert "  .github/workflows/codeql.yaml" in status().stdout
    codeql.write_text(workflow)

    text = kit.read_text().removesuffix("# local edit\n")
    kit.unlink()
    gone = status()
    assert gone.returncode == 1
    assert "missing (the kit test fails" in gone.stdout
    assert "  custom_components/demo_thing/_kit/panel.py (missing)" in gone.stdout
    kit.write_text(text)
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


def test_the_release_workflow_takes_a_tag_from_a_caller() -> None:
    """A tag pushed with GITHUB_TOKEN starts no workflow, so a component's workflow that tags in
    Actions calls release.yaml with the tag; a pushed tag still releases on its own."""
    workflow = yaml.safe_load(RELEASE_YAML.read_text())
    on = workflow[True]  # YAML 1.1 reads the key `on` as True
    assert on["push"] == {"tags": ["v*"]}
    assert on["workflow_call"]["inputs"]["tag"] == {
        "description": "The tag to release (vX.Y.Z), already pushed",
        "required": True,
        "type": "string",
    }
    assert workflow["env"]["TAG"] == "${{ inputs.tag || github.ref_name }}"
    steps = workflow["jobs"]["build"]["steps"]
    (checkout,) = [s for s in steps if s.get("uses", "").startswith("actions/checkout@")]
    assert checkout["with"]["ref"] == "refs/tags/${{ env.TAG }}"
    # called with a tag, CI is not run again (the pull request's checks were the gate), and the
    # jobs after the skipped one still run
    jobs = workflow["jobs"]
    assert jobs["ci"]["if"] == "${{ !inputs.tag }}"
    assert "needs.ci.result == 'skipped'" in jobs["build"]["if"]
    assert "!cancelled()" in jobs["build"]["if"]
    assert jobs["publish"]["if"] == "${{ !cancelled() && needs.build.result == 'success' }}"
    # when called, github.ref_name is the caller's branch: nothing reads it but TAG
    text = RELEASE_YAML.read_text()
    assert "GITHUB_REF_NAME" not in text
    code = "\n".join(line.split("#")[0] for line in text.splitlines())
    assert code.count("github.ref_name") == 1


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
    workflow = yaml.safe_load(RELEASE_YAML.read_text())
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
        "TAG": "v1.2.0",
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


def test_hassfest_makes_its_environment_again_when_its_python_is_dead(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cached environment is complete, but the interpreter its python links to is gone."""
    kit = kit_module()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HASSFEST_VERSION", "2026.12.3")
    monkeypatch.setenv("DOMAIN", "demo_thing")
    monkeypatch.setenv("KIT_HASSFEST_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(kit, "python_runs", lambda path: path.exists())
    home = tmp_path / "cache" / "2026.12.3"
    (home / "core").mkdir(parents=True)
    python = kit.venv_python(home / "venv")
    calls: list[str] = []

    def run(*command: object, **_: object) -> None:
        args = [str(part) for part in command]
        if args[:2] == ["uv", "venv"]:
            calls.append("venv")
            python.parent.mkdir(parents=True)
            shutil.copy(sys.executable, python)
        elif "script.hassfest" in args:
            calls.append("hassfest")

    monkeypatch.setattr(kit, "run", run)
    assert kit.hassfest([]) == 0
    assert kit.hassfest([]) == 0
    assert calls == ["venv", "hassfest", "hassfest"]  # kept while its python runs

    python.unlink()
    python.symlink_to(tmp_path / "gone" / "python3.14")
    assert kit.hassfest([]) == 0
    assert calls[3:] == ["venv", "hassfest"]
    assert python.exists()


@pytest.mark.parametrize(
    ("asked", "version", "python"),
    [
        (None, "2026.12.3", "3.14"),
        ("2027.4.0", "2027.4.0", "3.15"),
        ("beta", "2027.5.0b1", "3.14"),
    ],
)
def test_hassfest_is_of_the_home_assistant_the_tests_run_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, asked: str | None, version: str, python: str
) -> None:
    """Not of the newest. Its environment has the Python that Home Assistant asks for, without the
    component's version constraints."""
    kit = kit_module()
    import ha_upgrade  # kit_module() made it importable

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DOMAIN", "demo_thing")
    monkeypatch.setenv("KIT_HASSFEST_CACHE", str(tmp_path / "cache"))
    monkeypatch.delenv("HASSFEST_VERSION", raising=False)
    if asked:
        monkeypatch.setenv("HASSFEST_VERSION", asked)
    monkeypatch.setattr(ha_upgrade, "newest", lambda channel: {"beta": "2027.5.0b1"}[channel])
    monkeypatch.setattr(kit, "python_runs", lambda path: True)
    (tmp_path / "pyproject.toml").write_text('test = ["pytest-homeassistant[x]==2026.12.3"]')
    core = tmp_path / "cache" / version / "core"
    core.mkdir(parents=True)
    if python != "3.14":
        (core / ".python-version").write_text(f"{python}.2\n")
    calls: list[list[str]] = []

    def run(*command: object, **_: object) -> None:
        calls.append([str(part) for part in command])
        core.with_name("venv").mkdir(exist_ok=True)

    monkeypatch.setattr(kit, "run", run)
    assert kit.hassfest([]) == 0
    venv, install, _ = calls
    assert venv[venv.index("--python") + 1] == python
    assert f"homeassistant=={version}" in install
    assert "--no-config" in install


def hassfest_cache_module():  # type: ignore[no-untyped-def]
    kit_module()  # makes the scripts importable
    import hassfest_cache

    return hassfest_cache


def test_two_components_make_the_hassfest_environment_once(tmp_path: Path) -> None:
    """At the same time, when neither has it yet: two processes, as two components are."""
    code = f"""
import sys, time
from pathlib import Path
sys.path.insert(0, {str(ROOT / "template" / "tools" / "kit" / "scripts")!r})
import hassfest_cache
def make(home):
    with open({str(tmp_path / "made")!r}, "a") as log: log.write("x")
    time.sleep(0.5)
    (home / "done").touch()
with hassfest_cache.version("2027.1.0", lambda home: (home / "done").is_file(), make) as home:
    assert (home / "done").is_file()
"""
    env = os.environ | {"KIT_HASSFEST_CACHE": str(tmp_path / "cache")}
    runs = [subprocess.Popen([sys.executable, "-c", code], env=env) for _ in range(2)]
    assert [run.wait(timeout=30) for run in runs] == [0, 0]
    assert (tmp_path / "made").read_text() == "x"


def test_hassfest_deletes_old_versions_but_none_in_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = hassfest_cache_module()
    monkeypatch.setenv("KIT_HASSFEST_CACHE", str(tmp_path))
    for name in ("2026.11.1", "2026.12.3", "2026.12.4", "2027.1.0b0", "2027.1.0", "2026-notes"):
        (tmp_path / name).mkdir()
        lock = tmp_path / f"{name}.lock"
        lock.touch()
        os.utime(lock, (1, 1))
    os.utime(tmp_path / "2026.12.4.lock")  # used today
    with cache.locked(tmp_path / "2026.12.3.lock", shared=True):  # another run uses it
        assert cache.delete_unused("2027.1.0") == ["2026.11.1", "2027.1.0b0"]
    left = sorted(p.name for p in tmp_path.iterdir() if p.is_dir())
    assert left == ["2026-notes", "2026.12.3", "2026.12.4", "2027.1.0"]


def test_the_hassfest_cache_is_outside_the_component_and_per_system(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = hassfest_cache_module()
    monkeypatch.delenv("KIT_HASSFEST_CACHE", raising=False)
    monkeypatch.chdir(tmp_path)
    here = cache.folder()
    assert here.is_absolute()
    assert not here.is_relative_to(tmp_path)
    monkeypatch.setattr(cache.platform, "machine", lambda: "other")
    assert cache.folder() != here


def test_hassfest_without_a_pinned_home_assistant_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit = kit_module()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("HASSFEST_VERSION", raising=False)
    (tmp_path / "pyproject.toml").write_text('test = ["pytest-homeassistant"]')
    with pytest.raises(kit.TaskError, match="pytest-homeassistant"):
        kit.hassfest([])


@pytest.mark.parametrize("failed", [3, -9])
@pytest.mark.parametrize("with_hassfest", [True, False])
def test_weekly_runs_the_tests_and_hassfest_of_the_newer_home_assistant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_hassfest: bool, failed: int
) -> None:
    kit = kit_module()
    monkeypatch.chdir(tmp_path)
    if with_hassfest:  # kit.toml's [ci] checks has it
        (tmp_path / "tools/kit/ci").mkdir(parents=True)
        (tmp_path / "tools/kit/ci/hassfest").touch()
    calls: list[tuple[object, ...]] = []

    def run(*command: str, env: dict[str, str] | None = None) -> None:
        calls.append((command[2], env))
        if command[2] == "kit:ha":
            raise SystemExit(failed)

    monkeypatch.setattr(kit, "run", run)
    assert kit.TASKS["weekly:beta"]([]) == failed  # hassfest still ran
    hassfest = [("hassfest", {"HASSFEST_VERSION": "beta"})] if with_hassfest else []
    assert calls == [("kit:ha", None), *hassfest]


def test_a_python_that_does_not_start_does_not_run(tmp_path: Path) -> None:
    kit = kit_module()
    assert kit.python_runs(Path(sys.executable))
    assert not kit.python_runs(tmp_path / "missing")
    dead = tmp_path / "dead"
    dead.symlink_to(tmp_path / "gone")
    assert not kit.python_runs(dead)
    if os.name != "nt":
        other = tmp_path / "other-system"  # a binary of another system
        other.write_bytes(b"\xcf\xfa\xed\xfe" + bytes(64))
        other.chmod(0o755)
        assert not kit.python_runs(other)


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


def test_windows_is_a_step_a_component_turns_on() -> None:
    """A component's Windows job runs only with the `windows` step (off by default) and runs the
    tasks, never the tests (Home Assistant's test dependencies do not all build there); the kit
    itself has no Windows job."""
    component = yaml.safe_load((WORKFLOWS / "ci.yaml").read_text())
    on_windows = {
        name: job
        for name, job in component["jobs"].items()
        if "windows" in str(job.get("runs-on", ""))
    }
    assert list(on_windows) == ["windows"]
    assert "'windows'" in on_windows["windows"]["if"]
    runs = [step.get("run", "") for step in on_windows["windows"]["steps"]]
    assert "mise run lint" in runs
    assert not any("test" in run or "check" in run for run in runs)
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())["ci_github_steps"]
    assert "windows" in copier["choices"]
    assert "windows" not in copier["default"]
    kit = yaml.safe_load((ROOT / ".github/workflows/ci.yaml").read_text())
    assert "windows" not in kit["jobs"]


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
    # the kit's files of the new features, without the starter's example card and its tests:
    # nothing in this component's own __init__.py sets them up, and its check would fail
    assert (out / "custom_components/demo_thing/_kit/cards.py").is_file()
    assert (out / "frontend/src/kit/kit-card.ts").is_file()
    for starter in (
        "frontend/src/demo-thing-cards.ts",
        "frontend/src/cards",
        "tests/test_cards.py",
    ):
        assert not (out / starter).exists(), starter
    assert "Left out the starter's example code" in result.stdout
    # the next updates keep it so: another feature (whose starter would change the same
    # __init__.py and manifest.json: no conflict), then one that changes nothing
    git(out, "add", "-A")
    git(out, "commit", "-qm", "updated")
    text = (out / "kit.toml").read_text()
    (out / "kit.toml").write_text(
        text.replace(
            'features = ["cards", "dev", "http"]', 'features = ["cards", "dev", "http", "panel"]'
        )
    )
    git(out, "commit", "-qam", "panel")
    for _ in range(2):
        result = subprocess.run(command, cwd=out, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        status = git(out, "status", "--porcelain", "--untracked-files=all")
        assert "UU " not in status, status
        for starter in ("tests/test_cards.py", "tests/test_panel.py", "frontend/src/cards"):
            assert not (out / starter).exists(), starter
        init = (out / "custom_components/demo_thing/__init__.py").read_text()
        assert "<<<<<<<" not in init
        assert "async_serve_frontend" not in init
        git(out, "add", "-A")
        git(out, "commit", "-q", "--allow-empty", "-m", "updated again")
    manifest = json.loads((out / "custom_components/demo_thing/manifest.json").read_text())
    assert "panel_custom" in manifest["dependencies"]
    assert (out / "custom_components/demo_thing/_kit/panel.py").is_file()


def test_update_from_the_previous_release(tmp_path: Path) -> None:
    """A component made from the kit's newest release updates to the kit as it is here, with
    the release's own kit:update (the one a component has when it starts the update): no
    conflict, no kit file missing or edited, and code that still passes ruff."""
    tags = git(ROOT, "tag", "--list", "v[0-9]*", "--sort=-v:refname", "--merged", "HEAD")
    if not tags:
        pytest.skip("no release tag in this checkout (a shallow clone)")
    previous = tags.splitlines()[0]
    src = tmp_path / "template-repo"
    git(tmp_path, "clone", "-q", "--no-local", str(ROOT), str(src))
    for path in git(src, "ls-files").splitlines():
        (src / path).unlink()
    for path in git(ROOT, "ls-files", "-co", "--exclude-standard").splitlines():
        if (ROOT / path).is_file():
            (src / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, src / path)
    git(src, "add", "-A")
    git(src, "commit", "-q", "--allow-empty", "-m", "the kit as it is here")
    git(src, "tag", "v9999.1.0")

    out = tmp_path / "ha-demo-thing"
    # the features both versions know: one the kit dropped since is the CHANGELOG's to explain
    data = ANSWERS | {"features": DEFAULT_FEATURES}
    run_copy(str(src), out, data=data, defaults=True, quiet=True, vcs_ref=previous)
    git(out, "init", "-q", "-b", "main")
    git(out, "add", "-A")
    git(out, "commit", "-qm", "generated")
    command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
    result = subprocess.run(command, cwd=out, env=dev_machine_env(), capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "_commit: v9999.1.0" in (out / ".copier-answers.yml").read_text()
    changed = git(out, "status", "--porcelain")
    assert not [line for line in changed.splitlines() if line.endswith(".rej")], changed
    assert "<<<<<<<" not in git(out, "diff")
    kitlock = kitlock_module()
    lock = kitlock.Lock.load(out, "demo_thing")
    assert kitlock.edited(out, lock, kitlock.features(out)) == []
    for check in (["check"], ["format", "--check"]):
        ruff = subprocess.run(
            [sys.executable, "-m", "ruff", *check, "--no-cache", str(out)],
            capture_output=True,
            text=True,
        )
        assert ruff.returncode == 0, ruff.stdout + ruff.stderr


def test_github_ci_needs_a_repository_on_github(template: Path, tmp_path: Path) -> None:
    """Another host's repository gets no GitHub CI by default, and asking for it is refused."""
    elsewhere = "https://gitlab.com/example/ha-example"
    out = generate(template, tmp_path / "out", repository=elsewhere, release="tag")
    assert not (out / ".github").exists()
    assert not (out / "hacs.json").exists()
    with pytest.raises(ValueError, match="GitHub CI needs"):
        generate(template, tmp_path / "refused", repository=elsewhere, ci_github=True)


LACKING = {
    "dev": r"dev:\w|DEV_PORT|dev Home Assistant",
    "release": r"mise run release",
    "frontend": r"\bnpm\b|\bnode\b",
    "github": r"HACS|GitHub release",
}


@pytest.mark.parametrize("has", ["", "dev", "release", "frontend", "github"])
def test_a_component_names_nothing_it_lacks(template: Path, tmp_path: Path, has: str) -> None:
    """With none or one of the dev feature, releases, a frontend and GitHub CI, the component's
    own files (not the kit's, and not kit.toml, whose comments list every setting) name none of
    the others."""
    out = generate(
        template,
        tmp_path / "out",
        features=["dev"] if has == "dev" else [],
        release="tag" if has == "release" else "none",
        panel=has == "frontend",
        ci_github=has == "github",
    )
    lacking = re.compile("|".join(text for name, text in LACKING.items() if name != has))
    skipped = {"kit.toml", ".gitignore", ".kit-lock.json", ".copier-answers.yml", "LICENSE"}
    found = []
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = path.relative_to(out)
        if {".git", ".github", "kit", "_kit"} & set(rel.parts) or rel.as_posix() in skipped:
            continue  # .github/ is the kit's too: its steps ask mise whether a task exists
        if path.suffix in (".png", ".ico", ".json") and path.name != "manifest.json":
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if lacking.search(line):
                found.append(f"{rel}:{number}: {line.strip()}")
    assert not found, "\n".join(found)


def test_agent_instructions_hold_only_the_features_the_component_has(
    template: Path, tmp_path: Path
) -> None:
    """tools/kit/AGENTS.md has a section and a command only for what the component has, and is
    a kit file whatever it holds (the lock's "*")."""
    bare = generate(template, tmp_path / "bare", features=[], release="none")
    text = (bare / "tools/kit/AGENTS.md").read_text()
    assert "{%" not in text
    for absent in ("## A database", "## Grants", "## The panel", "dev:up", "# Show the version"):
        assert absent not in text, absent
    assert "## Testing" in text
    full = generate(template, tmp_path / "full", panel=True, features=["database", "dev"])
    text = (full / "tools/kit/AGENTS.md").read_text()
    for present in ("## A database", "## The panel", "dev:panel", "# Show the version"):
        assert present in text, present
    assert "## Grants" not in text
    _kit_files_match(full)


def test_a_misspelt_feature_is_refused_in_one_line(template: Path, tmp_path: Path) -> None:
    """A feature this kit.py does not know goes to copier (a newer kit may have it); copier's
    refusal of a misspelt one is one line, and the tree is as it was."""
    out = generate(template, tmp_path / "ha-demo-thing", features=["dev"])
    text = (out / "kit.toml").read_text()
    (out / "kit.toml").write_text(
        text.replace('features = ["dev"]', 'features = ["dev", "pannel"]')
    )
    git(out, "commit", "-qam", "a typo")
    git(template, "commit", "-q", "--allow-empty", "-m", "next")
    git(template, "tag", "v0.2.0")
    command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--defaults"]
    result = subprocess.run(command, cwd=out, env=dev_machine_env(), capture_output=True, text=True)
    assert result.returncode == 1
    assert "kit.toml: 'features': 'pannel' is not in [" in result.stderr
    assert "Traceback" not in result.stderr
    assert git(out, "status", "--porcelain") == ""


def test_a_failed_update_leaves_the_tree_as_it_was(template: Path, tmp_path: Path) -> None:
    """copier stopping halfway leaves .copier-answers.yml on the new version with only some of
    its files: kit:update puts the (clean) tree back and says so."""
    out = generate(template, tmp_path / "ha-demo-thing")
    command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update", "--vcs-ref", "no-such"]
    result = subprocess.run(command, cwd=out, env=dev_machine_env(), capture_output=True, text=True)
    assert result.returncode == 1
    assert "the working tree is back as it was before" in result.stderr
    assert git(out, "status", "--porcelain") == ""


def test_an_update_says_when_the_kit_checkout_is_not_there(template: Path, tmp_path: Path) -> None:
    """A component made from a checkout with a relative path names a folder the update cannot
    find: one line says what to set, before anything changes."""
    out = generate(template, tmp_path / "ha-demo-thing")
    answers = out / ".copier-answers.yml"
    text = re.sub(r"(?m)^_src_path:.*$", "_src_path: ./ha-integration-kit", answers.read_text())
    answers.write_text(text)
    git(out, "commit", "-qam", "a relative kit path")
    command = [sys.executable, "tools/kit/scripts/kit.py", "kit:update"]
    result = subprocess.run(command, cwd=out, env=dev_machine_env(), capture_output=True, text=True)
    assert result.returncode == 1
    assert "the kit is not at ./ha-integration-kit" in result.stderr
    assert "Traceback" not in result.stderr
    assert git(out, "status", "--porcelain") == ""


def script_module(name: str, folder: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A module of tools/kit/scripts/ with its neighbours, named as a component has them."""
    scripts = folder / "kit-scripts"
    scripts.mkdir()
    for path in (ROOT / "template" / "tools" / "kit" / "scripts").iterdir():
        if path.is_file():
            shutil.copy(path, scripts / re.sub(r"\{%.*?%\}", "", path.name))
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("script_under_test", scripts / name)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("current", "target", "released", "refused"),
    [
        ("0.7.2", "0.8.0", True, None),
        ("0.7.2", "2026.12.3", True, None),
        ("2026.12.3", "2026.12.3.1", True, None),
        ("1.2.0", "1.3.0b1", True, None),
        ("1.3.0b1", "1.3.0", True, None),
        ("0.1.0", "0.1.0", False, None),  # a new component's first release
        ("0.1.0", "0.1.0", True, "is not newer"),
        ("1.3.0", "1.3.0b1", True, "is not newer"),
        ("1.2.0", "patch", True, "is not a version"),
        ("1.2.0", "1.3", True, "is not like"),  # the release workflow would refuse the tag
        ("1.2.0", "1.3.0.1.1", True, "is not like"),
    ],
)
def test_a_release_names_a_newer_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    current: str,
    target: str,
    released: bool,
    refused: str | None,
) -> None:
    manifest = tmp_path / "custom_components" / "demo" / "manifest.json"
    _write_json(manifest, {"name": "Demo", "version": current})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DOMAIN", "demo")
    module = script_module("release.py", tmp_path, monkeypatch)
    if refused:
        with pytest.raises(module.ReleaseError, match=refused):
            module.next_version(current, target, released=released)
    else:
        assert module.next_version(current, target, released=released) == target


@pytest.mark.parametrize(
    ("version", "channel"),
    [
        ("2026.12.3", "latest"),
        ("2026.12.3.1", "latest"),
        ("2026.12.3b1", "prerelease"),
        ("2026.12.3.1rc2", "prerelease"),
        ("2026.12.3.1.1", None),
        ("next", None),
    ],
)
def test_the_release_workflow_knows_the_versions(
    tmp_path: Path, version: str, channel: str | None
) -> None:
    script = "template/tools/kit/scripts/{% if github_release %}release_channel.sh{% endif %}"
    _write_json(tmp_path / "manifest.json", {"version": version})
    done = subprocess.run(
        ["bash", str(ROOT / script), f"v{version}", str(tmp_path / "manifest.json")],
        capture_output=True,
        text=True,
        env=os.environ | {"DOMAIN": "demo"},
    )
    assert (done.stdout.strip() or None, done.returncode) == (channel, 0 if channel else 1)


def test_the_lock_takes_home_assistants_versions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """kit:lock: the packages in uv.lock that Home Assistant names get its versions, also after an
    upgrade and with another Home Assistant; the rest stays uv's choice."""
    ha_lock = script_module("ha_lock.py", tmp_path, monkeypatch)
    fixed = {
        "1": [
            "idna==3.7\ncertifi>=2021.5.30\n# x\ntyping==1000000000.0.0\n",
            "-r requirements.txt\n",
        ],
        "2": ["idna==3.10\n", "Sniffio[extra]==1.3.0\n"],
    }
    monkeypatch.setattr(ha_lock, "home_assistant", lambda version: ha_lock.parse(*fixed[version]))
    monkeypatch.chdir(tmp_path)
    head = '[project]\nname = "demo"\nversion = "1"\nrequires-python = ">=3.14"\n'
    project = head + 'dependencies = ["idna", "certifi", "sniffio"]\n\n[tool.uv]\npackage = false\n'
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(project)

    def versions() -> dict[str, str]:
        packages = tomllib.loads((tmp_path / "uv.lock").read_text())["package"]
        return {p["name"]: p["version"] for p in packages}

    def constraints() -> list[str]:
        return tomllib.loads(pyproject.read_text())["tool"]["uv"]["constraint-dependencies"]

    ha_lock.lock("1")
    assert constraints() == ["certifi>=2021.5.30", "idna==3.7"]  # only what is in uv.lock
    assert versions()["idna"] == "3.7"
    subprocess.run(["uv", "lock", "--quiet", "--upgrade"], check=True)  # also by hand
    assert versions()["idna"] == "3.7"

    ha_lock.lock("2")
    assert constraints() == ["idna==3.10", "sniffio==1.3.0"]
    assert (versions()["idna"], versions()["sniffio"]) == ("3.10", "1.3.0")

    # every pin that differs is named at once, except the integration's own in a trial
    good = pyproject.read_text()
    tests = '\n[dependency-groups]\ntest = ["idna==3.7", "Sniffio==1.2.0", "certifi==2020.1.1"]\n'
    pyproject.write_text(good + tests)
    with pytest.raises(ha_lock.LockError) as refused:
        ha_lock.lock("2")
    assert "idna==3.7: Home Assistant has 3.10\n" in str(refused.value)
    assert "Sniffio==1.2.0: Home Assistant has 1.3.0" in str(refused.value)
    pyproject.write_text(good + tests.replace(', "Sniffio==1.2.0", "certifi==2020.1.1"', ""))
    ha_lock.lock("2", own=["idna"])
    assert versions()["idna"] == "3.7"

    # a list of the component's own is not taken for the kit's, nor what follows it
    own = project + 'constraint-dependencies = ["idna<4"]\n\n[tool.demo]\nlist = [\n  "x",\n]\n'
    pyproject.write_text(own)
    with pytest.raises(ha_lock.LockError, match="constraint-dependencies of its own"):
        ha_lock.lock("2")
    assert pyproject.read_text() == own


def test_a_new_component_with_a_database_opens_and_backs_it_up(
    template: Path, tmp_path: Path
) -> None:
    """The database feature has starter code like the others: the store, the backup platform,
    the file kept on removal; none of it when an existing integration adopts the kit."""
    out = generate(template, tmp_path / "new", features=["database"])
    component = out / "custom_components" / "demo_thing"
    init = (component / "__init__.py").read_text()
    assert "await store.async_open()" in init
    assert "kept=[database_path(hass, entry)]" in init
    assert "return data_folder(hass, DOMAIN) /" in (component / "database.py").read_text()
    assert "hold_writes_during_backup" in (component / "backup.py").read_text()
    assert "database_info" in (component / "diagnostics.py").read_text()
    assert "database_too_new" in (component / "translations" / "en.json").read_text()
    assert (out / "tests" / "test_database.py").is_file()
    adopted = generate(template, tmp_path / "adopted", features=["database"], starter=False)
    assert not (adopted / "custom_components" / "demo_thing" / "backup.py").exists()
    assert not (adopted / "tests" / "test_database.py").exists()


def test_the_oldest_home_assistant_without_hacs_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ci:oldest-ha (kit:ha minimum): hacs.json's homeassistant, and without a hacs.json (no
    HACS step, no GitHub CI) the min_ha_version answer."""
    import importlib.util

    path = ROOT / "template" / "tools" / "kit" / "scripts" / "ha_upgrade.py"
    spec = importlib.util.spec_from_file_location("ha_upgrade_under_test", path)
    assert spec
    assert spec.loader
    ha_upgrade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ha_upgrade)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="no oldest Home Assistant"):
        ha_upgrade.hacs_minimum()
    (tmp_path / ".copier-answers.yml").write_text("domain: demo\nmin_ha_version: 2026.11.0\n")
    assert ha_upgrade.hacs_minimum() == "2026.11.0"
    (tmp_path / "hacs.json").write_text('{"homeassistant": "2026.12.0"}')
    assert ha_upgrade.hacs_minimum() == "2026.12.0"


@pytest.mark.parametrize(
    ("commit", "newest", "stays"),
    [
        ("v2026.12.2.2-2-ga4debee", "v2026.12.2.2", True),  # commits after the newest release
        ("v2026.12.2.2-2-ga4debee", None, True),  # the kit cannot be reached
        ("v2026.12.2.2-2-ga4debee", "v2026.12.3.1", False),  # a release came since
        ("v2026.12.2.2", "v2026.12.3.1", False),
    ],
)
def test_kit_ha_goes_to_a_newer_kit_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, commit: str, newest: str | None, stays: bool
) -> None:
    """A component on kit commits after a release stays on them only until a newer release."""
    monkeypatch.syspath_prepend(str(ROOT / "template" / "tools" / "kit" / "scripts"))
    ha_upgrade, kit_status = (importlib.import_module(m) for m in ("ha_upgrade", "kit_status"))
    monkeypatch.setattr(kit_status, "newest_tag", lambda src: newest)
    answers = f"_commit: {commit}\n_src_path: gh:MarZab/ha-integration-kit\n"
    assert ha_upgrade.kit_version(answers) == (["--vcs-ref", commit] if stays else [])


def test_kit_ha_gives_copier_its_arguments_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "template" / "tools" / "kit" / "scripts"))
    ha_upgrade = importlib.import_module("ha_upgrade")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".copier-answers.yml").write_text("_commit: v2026.12.2\npanel: false\n")
    ran: list[list[str]] = []

    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        ran.append(args)
        return subprocess.CompletedProcess(args, 1)  # it stops there

    monkeypatch.setattr(ha_upgrade, "published", lambda version: True)
    monkeypatch.setattr(ha_upgrade.subprocess, "run", run)
    assert ha_upgrade.main(["2026.12.3", "--defaults", "--vcs-ref", "v2026.12.3.1"]) == 1
    update = ["mise", "run", "kit:update", "--", "--defaults", "--data", "ha_version=2026.12.3"]
    assert ran == [[*update, "--vcs-ref", "v2026.12.3.1"]]


def test_kit_ha_stops_at_conflicts_and_names_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """uv lock on a file with conflict markers blames a pin. Text that only looks like a marker,
    in a file of the component's own, is not a conflict."""
    monkeypatch.syspath_prepend(str(ROOT / "template" / "tools" / "kit" / "scripts"))
    ha_upgrade = importlib.import_module("ha_upgrade")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".copier-answers.yml").write_text("_commit: v2026.12.2\npanel: false\n")
    (tmp_path / "notes.md").write_text("<<<<<<< HEAD\nhow to solve one\n")
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("a = 1\n")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    assert ha_upgrade.conflicted() == []

    git(tmp_path, "checkout", "-q", "-b", "kit")
    pyproject.write_text("a = 2\n")
    git(tmp_path, "commit", "-qam", "kit")
    git(tmp_path, "checkout", "-q", "main")
    pyproject.write_text("a = 3\n")
    git(tmp_path, "commit", "-qam", "own")
    with pytest.raises(subprocess.CalledProcessError):
        git(tmp_path, "merge", "-q", "kit")
    assert ha_upgrade.conflicted() == ["pyproject.toml"]
    (tmp_path / "hacs.json.rej").write_text("")  # copier's --conflict rej
    real, ran = subprocess.run, []

    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if args[0] == "git":
            return real(args, **kwargs)
        ran.append(args[0])
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(ha_upgrade, "published", lambda version: True)
    monkeypatch.setattr(ha_upgrade.subprocess, "run", run)
    assert ha_upgrade.main(["2026.12.3"]) == 1
    assert ran == ["mise"]  # the update, no uv lock
    assert "conflicts in pyproject.toml, hacs.json.rej:" in capsys.readouterr().err


def test_an_update_renews_uv_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The kit's pins in pyproject.toml change with an update: uv.lock follows, or CI's
    `uv sync --locked` fails."""
    monkeypatch.syspath_prepend(str(ROOT / "template" / "tools" / "kit" / "scripts"))
    kit_mod = importlib.import_module("kit")
    ha_lock = importlib.import_module("ha_lock")
    monkeypatch.setattr(ha_lock, "home_assistant", lambda version: {})
    monkeypatch.setattr(ha_lock, "tested", lambda: "2026.12.3")
    monkeypatch.chdir(tmp_path)
    project = '[project]\nname = "demo"\nversion = "1"\nrequires-python = ">=3.14"\n'
    pyproject, lock = tmp_path / "pyproject.toml", tmp_path / "uv.lock"
    pyproject.write_text(project)
    kit_mod.renew_uv_lock(b"")
    assert not lock.exists()  # a component without one gets none
    subprocess.run(["uv", "lock", "--quiet"], check=True)
    pyproject.write_text(project.replace('"1"', '"2"'))
    kit_mod.renew_uv_lock(pyproject.read_bytes())  # as it was before the update
    assert 'version = "1"' in lock.read_text()
    kit_mod.renew_uv_lock(project.encode())
    assert 'version = "2"' in lock.read_text()
    assert not capsys.readouterr().err
    pyproject.write_text(project + 'dependencies = ["demo-a==1", "demo-a==2"]\n')
    kit_mod.renew_uv_lock(project.encode())  # the update itself is done: only say so
    assert "run `mise run kit:lock`" in capsys.readouterr().err


def test_kit_ha_moves_a_pin_with_an_extra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The template pins pytest-homeassistant[bluetooth]: kit:ha reads and moves it, and the "]"
    of the extra does not end the test group, so the pins after it are still relaxed."""
    import importlib.util

    path = ROOT / "template" / "tools" / "kit" / "scripts" / "ha_upgrade.py"
    spec = importlib.util.spec_from_file_location("ha_upgrade_under_test", path)
    assert spec
    assert spec.loader
    ha_upgrade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ha_upgrade)
    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        'test = [\n  "pytest-homeassistant[bluetooth]==2026.12.2",\n  "ha-ffmpeg==3.2.2",\n]\n'
    )
    assert ha_upgrade.tested() == "2026.12.2"
    _write_json(
        tmp_path / "custom_components" / "demo" / "manifest.json",
        {"requirements": ["Some_Lib>=1.2", "aiohue[x]==4.9.2", "idna == 3.7"]},
    )
    assert ha_upgrade.own_requirements() == {"some-lib", "aiohue", "idna"}
    ha_upgrade.set_pins({"pytest-homeassistant": "2026.12.3"})
    assert ha_upgrade.relax_pins({"pytest-homeassistant"}) == ["ha-ffmpeg"]
    assert pyproject.read_text() == (
        'test = [\n  "pytest-homeassistant[bluetooth]==2026.12.3",\n  "ha-ffmpeg",\n]\n'
    )


def _release_repo(
    template: Path, tmp_path: Path, **settings: object
) -> tuple[Path, dict[str, str]]:
    out = generate(template, tmp_path / "ha-demo-thing", **settings)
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
    """A release branches off the default branch as origin has it; --branch (a fix for an older
    version, tagged and pushed directly) only from another branch, never a detached HEAD."""
    out, env = _release_repo(template, tmp_path)

    def release(*args: str) -> subprocess.CompletedProcess[str]:
        # 0.1.0: the generated version, untagged, with its CHANGELOG section
        return _release(out, env, "0.1.0", "--dry-run", *args)

    assert release().returncode == 0, release().stderr  # main, origin has no main yet
    on_main = release("--branch")
    assert on_main.returncode == 1
    assert "--branch is for another branch than main" in on_main.stderr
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
    (out / "notes.txt").write_text("y")  # only CHANGELOG.md may be uncommitted
    assert "uncommitted changes" in release().stderr


def test_release_directly(template: Path, tmp_path: Path) -> None:
    """With release = "github", the release commit (with the uncommitted CHANGELOG.md section)
    and its tag go to main at once; a refused push undoes both and keeps the CHANGELOG.md
    edit."""
    out, env = _release_repo(template, tmp_path)
    assert not (out / ".github/workflows/release-on-merge.yaml").exists()
    git(out, "push", "-q", "origin", "main")
    origin = tmp_path / "origin.git"
    changelog = out / "CHANGELOG.md"
    git(out, "tag", "v0.1.0")
    git(out, "push", "-q", "origin", "v0.1.0")
    notes = changelog.read_text().replace("## 0.1.0", "## 0.1.1\n\nA fix.\n\n## 0.1.0")
    changelog.write_text(notes)
    plan = _release(out, env, "0.1.1", "--dry-run")
    assert plan.returncode == 0, plan.stderr
    assert "directly (release: github)" in plan.stdout
    assert "push main and v0.1.1 to origin" in plan.stdout

    hook = origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho refused >&2\nexit 1\n")
    hook.chmod(0o755)
    head = git(out, "rev-parse", "HEAD").strip()
    failed = _release(out, env, "0.1.1", "--yes")
    assert failed.returncode == 1
    assert "nothing changed" in failed.stderr
    assert git(out, "rev-parse", "HEAD").strip() == head
    assert git(out, "tag", "--list").split() == ["v0.1.0"]
    assert changelog.read_text() == notes  # the notes are kept
    status = git(out, "status", "--porcelain").splitlines()
    assert [line.strip() for line in status] == ["M CHANGELOG.md"]  # the version is not

    hook.unlink()
    # every connection to origin may ask for a key or a password: one for the checks, one push
    shim = tmp_path / "shim"
    shim.mkdir()
    real = shutil.which("git")
    (shim / "git").write_text(f'#!/bin/sh\necho "$@" >> "{tmp_path}/git.log"\nexec "{real}" "$@"\n')
    (shim / "git").chmod(0o755)
    counted = env | {"PATH": f"{shim}{os.pathsep}{env['PATH']}"}
    done = _release(out, counted, "0.1.1", "--yes")
    assert done.returncode == 0, done.stderr
    calls = (tmp_path / "git.log").read_text().splitlines()
    remote = [c for c in calls if c.split()[0] in ("ls-remote", "push", "fetch", "pull")]
    assert [c.split()[0] for c in remote] == ["ls-remote", "push"], remote
    assert git(origin, "rev-parse", "main") == git(out, "rev-parse", "HEAD")
    assert git(origin, "rev-parse", "v0.1.1^{commit}") == git(out, "rev-parse", "HEAD")
    assert set(git(out, "show", "--name-only", "--format=", "HEAD").split()) == {
        "CHANGELOG.md",
        "custom_components/demo_thing/manifest.json",
    }


def test_release_branch_tags_and_pushes(template: Path, tmp_path: Path) -> None:
    """--branch: the release commit and the tag pushed at once from the fix's branch."""
    out, env = _release_repo(template, tmp_path)
    git(out, "push", "-q", "origin", "main")
    git(out, "checkout", "-q", "-b", "fix-0.1")
    done = _release(out, env, "0.1.0", "--branch", "--yes")
    assert done.returncode == 0, done.stderr
    origin = tmp_path / "origin.git"
    assert git(origin, "rev-parse", "v0.1.0^{commit}") == git(out, "rev-parse", "HEAD")
    assert git(origin, "rev-parse", "fix-0.1") == git(out, "rev-parse", "HEAD")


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

    package = webawesome_docs.docs_package("3.15.0-ha.1", "7.4.47")
    versions = package["dependencies"].values()
    assert all(re.fullmatch(r"\d+\.\d+\.\d+(-[\w.]+)?", v) for v in versions), versions
    assert package["dependencies"]["@home-assistant/webawesome"] == "3.15.0-ha.1"
    assert "--ignore-scripts" in webawesome_docs.NPM_INSTALL


def test_ci_settings_reads_the_answers() -> None:
    """ci_settings.py, which ci.yaml and weekly.yaml run first: one folder's tasks each, and the
    steps from copier's YAML (empty, or none in answers from before the settings: HACS)."""
    spec = importlib.util.spec_from_file_location(
        "ci_settings", ROOT / "template/tools/kit/scripts/ci_settings.py"
    )
    assert spec is not None
    assert spec.loader is not None
    ci = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ci)
    names = ["check", "ci:b", "ci:a", "ci:deep:x", "weekly:stable", "civic"]
    text = "ci_github: true\nci_github_steps:\n- hacs\n- 'codeql'\nrelease: github\n"
    assert ci.settings(text, names) == {
        "run": ["ci:a", "ci:b"],
        "weekly": ["weekly:stable"],
        "steps": ["hacs", "codeql"],
    }
    assert ci.settings("ci_github_steps: []\n", [])["steps"] == []
    # on a pull request HACS's validation is a step only when pull_request names it
    assert ci.settings(text, names, "push")["steps"] == ["hacs", "codeql"]
    assert ci.settings(text, names, "pull_request")["steps"] == ["codeql"]
    wanted = text + "ci_github_pull_request:\n- hacs\n"
    assert ci.settings(wanted, names, "pull_request")["steps"] == ["hacs", "codeql"]
    assert ci.settings("_commit: v2026.12.2.1\n", [])["steps"] == ["hacs"]


def test_pull_request_steps_are_a_setting(template: Path, tmp_path: Path) -> None:
    """[ci.github] pull_request puts CodeQL and HACS's validation back on pull requests."""
    out = generate(
        template,
        tmp_path / "ha-demo-thing",
        ci_github_pull_request=["hacs", "codeql", "dependency_review"],
    )
    kit_toml = tomllib.loads((out / "kit.toml").read_text())
    assert kit_toml["ci"]["github"]["pull_request"] == ["hacs", "codeql", "dependency_review"]
    review = yaml.safe_load((out / ".github/workflows/dependency-review.yaml").read_text())
    assert set(review[True]) == {"push", "pull_request"}
    codeql = yaml.safe_load((out / ".github/workflows/codeql.yaml").read_text())
    assert set(codeql[True]) == {"push", "pull_request", "schedule"}
    lock = kit_lock._kitlock().Lock.load(out, "demo_thing")
    kitlock = kit_lock._kitlock()
    assert kitlock.edited(out, lock, kitlock.features(out)) == []  # the lock knows this one too
    _kit_files_match(out)
