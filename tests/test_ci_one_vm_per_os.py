"""ci.yml runs one VM per operating system; path filters live in ci_areas.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
JOBS = WORKFLOW["jobs"]
spec = importlib.util.spec_from_file_location("ci_areas", ROOT / ".github/scripts/ci_areas.py")
areas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(areas)


def test_one_job_per_operating_system():
    # approve-external only gets a runner for pull requests from forks.
    assert {name: job["runs-on"] for name, job in JOBS.items() if name != "approve-external"} == {
        "linux": "ubuntu-22.04", "macos": "macos-15", "windows": "windows-2022"}


def test_only_linux_runs_on_the_schedule_and_may_write_security_results():
    assert JOBS["linux"]["permissions"]["security-events"] == "write"
    assert "schedule" not in JOBS["linux"]["if"]
    for name in ("macos", "windows"):
        assert "security-events" not in JOBS[name]["permissions"]
        assert "github.event_name != 'schedule'" in JOBS[name]["if"]


@pytest.mark.parametrize("job", ["linux", "macos", "windows"])
def test_a_failed_step_does_not_hide_later_results(job):
    for step in JOBS[job]["steps"][1:]:
        assert step["if"].startswith(("${{ !cancelled()", "${{ always()", "${{ failure()")), step


@pytest.mark.parametrize("path,pattern,expected", [
    ("mobile/android/app/x.kt", "mobile/**", True),
    ("scripts/install.sh", "scripts/install.sh", True),
    ("electron/tests/shell-installer.test.mjs", "electron/tests/*installer*", True),
    ("electron/tests/a/installer.mjs", "electron/tests/*installer*", False),
    ("docs/mobile/x.md", "mobile/**", False),
])
def test_path_globs(path, pattern, expected):
    assert areas.matches(path, pattern) is expected


def test_selection_is_conservative():
    assert all(areas.select("workflow_dispatch", None).values())
    assert not any(areas.select("schedule", None).values())
    unknown = areas.select("push", None)
    assert unknown["mobile"] and not unknown["cosyvoice"], "cosyvoice runs on pull requests only"
    assert not any(areas.select("push", ["backend/other.py"]).values())
    assert areas.select("pull_request", ["mobile/x"])["mobile"]
