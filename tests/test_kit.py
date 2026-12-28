"""Тести набору CurInSync на реальному репозиторії ОП.

Шлях до клону репозиторію ОП задається змінною OP_REPO (у CI — steamhubpuet/op-F3-cs_robotics_3d).
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1]
OP = os.environ.get("OP_REPO")
pytestmark = pytest.mark.skipif(not OP or not Path(OP, "program_passport.yaml").exists(),
                                reason="задайте OP_REPO — шлях до клону репозиторію ОП")
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def sh(cwd, *cmd, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=ENV)
    if check and r.returncode:
        raise AssertionError(f"{cmd}: {r.stdout}\n{r.stderr}")
    return r


@pytest.fixture
def repo(tmp_path):
    dst = tmp_path / "op"
    shutil.copytree(OP, dst, ignore=shutil.ignore_patterns("raw_docs", "build", ".pio"))
    sh(dst, "git", "checkout", "-q", "-B", "main")
    sh(dst, str(KIT / "install.sh"), ".", "--with-examples")
    sh(dst, "git", "add", "-A")
    sh(dst, "git", "commit", "-q", "--allow-empty", "-m", "install CurInSync")  # набір може бути вже встановлено
    return dst


def syllabus(repo, prefix):
    return next(repo.glob(f"courses/*/{prefix}-*/syllabus.md"))


def check(repo, *extra):
    return sh(repo, sys.executable, "scripts/check_structure.py", "--base-ref", "main", *extra, check=False)


def test_install_keeps_program_valid(repo):
    r = sh(repo, sys.executable, "scripts/check_matrix.py", check=False)
    assert r.returncode == 0, r.stdout
    assert check(repo).returncode == 0


def test_install_does_not_touch_data(repo):
    r = sh(repo, "git", "diff", "--name-only", "HEAD~1", "HEAD")
    changed = r.stdout.split()
    assert not any(f in changed for f in ("program_passport.yaml", "matrix_competencies.csv", "scripts/check_matrix.py"))
    assert not any(f.endswith("syllabus.md") for f in changed)


def test_hours_change_blocked(repo):
    p = syllabus(repo, "ok-09")
    t = p.read_text(encoding="utf-8")
    m = re.search(r"  lectures: (\d+)\n  practicals: (\d+)", t)
    assert m and int(m[2]) >= 4  # від конкретних годин ОП тест не залежить
    t2 = t.replace(m[0], f"  lectures: {int(m[1]) + 4}\n  practicals: {int(m[2]) - 4}", 1)
    p.write_text(t2, encoding="utf-8")
    assert sh(repo, sys.executable, "scripts/check_matrix.py", check=False).returncode == 0  # баланс збережено
    r = check(repo)
    assert r.returncode == 1 and "hours" in r.stdout
    assert check(repo, "--allow-structure-change").returncode == 0


def test_prn_and_prerequisite_change_blocked(repo):
    p = syllabus(repo, "ok-09")
    t = p.read_text(encoding="utf-8")
    t2 = re.sub(r"^prerequisites: \[[^,\]]+(, )?", "prerequisites: [", t, count=1, flags=re.M)
    assert t2 != t
    p.write_text(t2, encoding="utf-8")
    r = check(repo)
    assert r.returncode == 1 and "prerequisites" in r.stdout


def test_matrix_and_passport_blocked(repo):
    m = repo / "matrix_competencies.csv"
    m.write_text(m.read_text(encoding="utf-8-sig").replace("OK-01,Тренінг: Моя громадянська позиція,+", "OK-01,Тренінг: Моя громадянська позиція,", 1), encoding="utf-8-sig")
    p = repo / "program_passport.yaml"
    p.write_text(p.read_text(encoding="utf-8").replace("  total: 180", "  total: 181"), encoding="utf-8")
    r = check(repo)
    assert r.returncode == 1 and "matrix_competencies.csv" in r.stdout and "credits" in r.stdout


def test_guard_files_blocked(repo):
    f = repo / "scripts/check_matrix.py"
    f.write_text(f.read_text(encoding="utf-8") + "\n# послаблено\n", encoding="utf-8")
    r = check(repo)
    assert r.returncode == 1 and "check_matrix.py" in r.stdout


def test_content_and_tech_stack_allowed(repo):
    p = syllabus(repo, "ok-09")
    t = p.read_text(encoding="utf-8").replace("Arduino IDE,", "Arduino IDE 2.3,", 1)
    p.write_text(t + "\nНова підтема: тестування прошивок у CI.\n", encoding="utf-8")
    r = check(repo)
    assert r.returncode == 0, r.stdout


def test_lab_examples_pass(repo):
    r = sh(repo, sys.executable, "-m", "pytest", "-q", str(next(repo.glob("courses/*/ok-28-*/tests"))), check=False)
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(not (shutil.which("pandoc") and shutil.which("typst")), reason="потрібні pandoc і typst")
def test_pdf_build(repo):
    r = sh(repo, "bash", "scripts/build_pdf.sh", syllabus(repo, "ok-09").as_posix(), check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert list((repo / "build/pdf").glob("ok-09-*.pdf"))


def test_html_report(repo):
    """Звіт будується для поточного стану й показує зміну дисципліни відносно тегу."""
    sh(repo, "git", "tag", "-f", "pdf-1")
    f = syllabus(repo, "ok-09")
    f.write_text(f.read_text(encoding="utf-8").replace("## Мета та завдання", "## Мета та завдання\n\nНовий абзац звіту.", 1), encoding="utf-8")
    sh(repo, "git", "commit", "-qam", "зміна змісту")
    sh(repo, sys.executable, "scripts/build_report.py", "--out", "build/report", "--current-tag", "pdf-99")
    page = (repo / "build/report/pdf-99.html").read_text(encoding="utf-8")
    assert "OK-09" in page and "Новий абзац звіту." in page
    assert (repo / "build/report/index.html").exists()
