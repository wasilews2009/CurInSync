"""Спільні функції CurInSync: читання паспорта ОП, syllabus.md та матриці."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
PASSPORT = "program_passport.yaml"
MATRIX = "matrix_competencies.csv"

_CODE_RE = re.compile(r"^\s*(ІК|ЗК|СК|ПРН|РН|ОК|ВК|ВД)\s*0*(\d*)\s*$")


def norm_code(code: str) -> str:
    """'ЗК 4' → 'ЗК04', 'РН5' → 'ПРН05', 'ОК 9' → 'ОК09', 'ВД1' → 'ВД1'."""
    m = _CODE_RE.match(str(code))
    if not m:
        return str(code).strip()
    prefix, num = m.groups()
    if prefix == "РН":
        prefix = "ПРН"
    if prefix in ("ІК",) or not num:
        return prefix
    if prefix == "ВД":
        return f"ВД{int(num)}"
    return f"{prefix}{int(num):02d}"


class _Dumper(yaml.SafeDumper):
    pass


def _str_presenter(dumper, data):
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _str_presenter)


def dump_yaml(data) -> str:
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=4096)


@dataclass
class Passport:
    data: dict
    path: Path = field(default=REPO_ROOT / PASSPORT)

    @property
    def components(self) -> list[dict]:
        return list(self.data.get("components", []))

    @property
    def elective_slots(self) -> list[dict]:
        return list(self.data.get("elective_slots", []))

    @property
    def elective_pool(self) -> list[dict]:
        return list(self.data.get("elective_pool", []))

    def component(self, cid: str) -> dict | None:
        cid = norm_code(cid)
        for c in self.components + self.elective_pool:
            if c["id"] == cid:
                return c
        return None

    def outcomes(self) -> dict[str, str]:
        res = {}
        comp = self.data.get("competencies", {})
        if comp.get("integral"):
            res["ІК"] = comp["integral"]
        for group in ("general", "special"):
            for item in comp.get(group, []):
                res[item["code"]] = item["text"]
        for item in self.data.get("program_learning_outcomes", []):
            res[item["code"]] = item["text"]
        return res

    def outcome_text(self, code: str) -> str:
        return self.outcomes().get(norm_code(code), "")


def load_passport(root: Path = REPO_ROOT) -> Passport:
    p = root / PASSPORT
    return Passport(yaml.safe_load(p.read_text(encoding="utf-8")), p)


_FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.S)


def split_frontmatter(text: str) -> tuple[dict, str]:
    m = _FM_RE.match(text)
    if not m:
        raise ValueError("файл не містить YAML frontmatter між рядками ---")
    fm = yaml.safe_load(m.group(1)) or {}
    if not isinstance(fm, dict):
        raise ValueError("YAML frontmatter має бути словником")
    return fm, m.group(2)


def read_syllabus(path: Path) -> tuple[dict, str]:
    return split_frontmatter(path.read_text(encoding="utf-8"))


def write_syllabus(path: Path, fm: dict, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + dump_yaml(fm) + "---\n\n" + body, encoding="utf-8")


def load_matrix(root: Path = REPO_ROOT) -> tuple[list[str], dict[str, set[str]]]:
    """Повертає (список стовпців-компонентів, {код результату: множина компонентів з '+'})."""
    with open(root / MATRIX, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    header = rows[0]
    if header[0] != "code":
        raise ValueError(f"{MATRIX}: перший стовпець має називатися 'code'")
    cols = [norm_code(c) for c in header[2:]]
    out: dict[str, set[str]] = {}
    for r in rows[1:]:
        if not r or not r[0].strip():
            continue
        code = norm_code(r[0])
        marks = r[2:]
        out[code] = {cols[i] for i, v in enumerate(marks) if i < len(cols) and v.strip() in ("+", "1", "x", "X")}
    return cols, out


def iter_syllabi(root: Path = REPO_ROOT):
    for p in sorted((root / "courses").glob("*/*/syllabus.md")):
        yield p
