"""Тести детермінованого валідатора check_matrix.py (запуск: pytest scripts/tests)."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_matrix.py"
SYL = "courses/mandatory/ok-09-microcontrollers/syllabus.md"


def run(root, *args, env=None):
    r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), "--format", "text", *args],
                       capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


@pytest.fixture
def repo(tmp_path):
    dst = tmp_path / "op"
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "raw_docs", "build", "__pycache__", ".pytest_cache"))
    return dst


def edit(path: Path, old: str, new: str, count=1):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"'{old}' не знайдено у {path}"
    path.write_text(text.replace(old, new, count), encoding="utf-8")


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin"})


def test_current_repository_is_valid():
    code, out = run(ROOT)
    assert code == 0, out


def test_course_credits_mismatch_is_blocked(repo):
    edit(repo / SYL, "credits_ects: 5", "credits_ects: 6")
    code, out = run(repo)
    assert code == 1
    assert "credits_ects=6" in out


def test_program_total_must_match_norm(repo):
    edit(repo / "program_passport.yaml", "  total: 180", "  total: 185")
    code, out = run(repo)
    assert code == 1 and "185" in out


def test_hours_balance(repo):
    edit(repo / SYL, "  self_study: 90", "  self_study: 80")
    code, out = run(repo)
    assert code == 1 and "≠ hours.total" in out


def test_matrix_conflict(repo):
    p = repo / "matrix_competencies.csv"
    lines = p.read_text(encoding="utf-8").splitlines()
    header = lines[0].split(",")
    col = header.index("ОК09")
    for i, line in enumerate(lines):
        cells = line.split(",")
        if cells[0] == "ПРН05":
            cells[col] = ""
            lines[i] = ",".join(cells)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, out = run(repo)
    assert code == 1 and "конфлікт ПРН" in out


def test_unknown_prn(repo):
    edit(repo / SYL, "- code: ПРН05", "- code: ПРН99")
    code, out = run(repo)
    assert code == 1 and "ПРН99" in out


def test_prerequisite_cycle(repo):
    # ОК08 вимагає ОК04; додаємо ОК04 → ОК08
    p = repo / "courses/mandatory/ok-04-physics/syllabus.md"
    edit(p, "prerequisites: []", "prerequisites:\n- ОК08")
    code, out = run(repo)
    assert code == 1 and "цикл пререквізитів" in out


def test_missing_syllabus(repo):
    shutil.rmtree(repo / "courses/mandatory/ok-13-web-design")
    code, out = run(repo)
    assert code == 1 and "ОК13" in out


def test_strict_turns_warnings_into_errors():
    code, out = run(ROOT, "--strict")
    assert code == 1


def test_protected_fields_need_guarantor_tag(repo):
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    # агент «непомітно» змінює годину та формулювання ПРН (баланс годин зберігається)
    edit(repo / SYL, "  lectures: 20\n  labs: 40", "  lectures: 24\n  labs: 36")
    edit(repo / SYL, "| **Разом** | **150** | **60** | **20** | **40** | **90** |",
         "| **Разом** | **150** | **60** | **24** | **36** | **90** |")
    code, out = run(repo, "--base-ref", "main")
    assert code == 1 and "ALLOW-STRUCTURE-CHANGE" in out and "hours" in out
    code, out = run(repo, "--base-ref", "main", "--allow-structure-change")
    assert code == 0, out


def test_content_change_is_not_blocked(repo):
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    p = repo / SYL
    text = p.read_text(encoding="utf-8")
    text = re.sub(r"name: PlatformIO\n  version: null", "name: PlatformIO\n  version: '6.1'", text)
    text = text.replace("last_synced_with_industry: null", "last_synced_with_industry: '2026-12-01'")
    p.write_text(text + "\nНова підтема: Rust для вбудованих систем.\n", encoding="utf-8")
    code, out = run(repo, "--base-ref", "main")
    assert code == 0, out
