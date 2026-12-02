#!/usr/bin/env python3
"""Детермінована валідація освітньої програми (CurInSync).

Перевіряє:
  1. Паспорт ОП: обов'язкові поля, сума кредитів компонентів = нормативу рівня освіти.
  2. Кожен syllabus.md: схема frontmatter, відповідність кредитів паспорту,
     баланс годин (total = кредити × 30 = лекції + лаб/практ. + самостійна),
     збіг підсумкового рядка таблиці «Інформаційний обсяг» із frontmatter.
  3. Матрицю matrix_competencies.csv: відомі коди, відомі компоненти,
     збіг ПРН/компетентностей у syllabus.md із матрицею, покриття кожного ПРН.
  4. Пререквізити: існування, відсутність циклів, порядок семестрів (попередження).
  5. Захист нормативних параметрів: якщо задано --base-ref, порівнює захищені поля
     з базовою гілкою. Зміни без дозволу гаранта ([ALLOW-STRUCTURE-CHANGE]) — помилка.

Код виходу: 0 — помилок немає (попередження допускаються), 1 — є помилки.
--strict перетворює попередження на помилки.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from curinsync_lib import (  # noqa: E402
    MATRIX, PASSPORT, REPO_ROOT, norm_code, split_frontmatter,
)

ALLOW_TAG = "[ALLOW-STRUCTURE-CHANGE]"

# Нормативний обсяг програм, ЄКТС (Закони «Про вищу освіту», «Про фахову передвищу освіту»)
CREDIT_NORMS = {
    "fmb": {180},          # фаховий молодший бакалавр (на основі профільної середньої освіти)
    "jb": {120},           # молодший бакалавр
    "bachelor": {240},     # бакалавр (на основі ПЗСО)
    "master": {90, 120},   # магістр ОПП
}
HOURS_PER_CREDIT = 30
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED_FM = ["course_id", "title", "degree_level", "specialty", "academic_year", "semester",
               "credits_ects", "hours", "prerequisites", "program_learning_outcomes",
               "tech_stack", "industry_benchmarks", "last_synced_with_industry"]
PROTECTED_SYLLABUS = ["credits_ects", "hours", "program_learning_outcomes", "prerequisites",
                      "degree_level", "specialty"]


class Report:
    def __init__(self, strict: bool = False):
        self.errors: list[tuple[str, str]] = []
        self.warnings: list[tuple[str, str]] = []
        self.strict = strict

    def error(self, where: str, msg: str):
        self.errors.append((where, msg))

    def warn(self, where: str, msg: str):
        (self.errors if self.strict else self.warnings).append((where, msg))

    def emit(self, fmt: str):
        gha = fmt == "github" or (fmt == "auto" and os.environ.get("GITHUB_ACTIONS") == "true")
        for kind, items in (("error", self.errors), ("warning", self.warnings)):
            for where, msg in items:
                if gha:
                    print(f"::{kind} file={where}::{msg}")
                else:
                    label = "ПОМИЛКА" if kind == "error" else "ПОПЕРЕДЖЕННЯ"
                    print(f"[{label}] {where}: {msg}")
        print(f"\nПідсумок: помилок — {len(self.errors)}, попереджень — {len(self.warnings)}")
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("## Результати check_matrix.py\n\n")
                f.write(f"**Помилок:** {len(self.errors)} · **Попереджень:** {len(self.warnings)}\n\n")
                for title, items in (("Помилки", self.errors), ("Попередження", self.warnings)):
                    if items:
                        f.write(f"### {title}\n\n| Файл | Повідомлення |\n|---|---|\n")
                        for where, msg in items:
                            f.write(f"| `{where}` | {msg.replace('|', '/')} |\n")
                        f.write("\n")


# --------------------------------------------------------------------------- джерела (робоча копія або git-ревізія)
class Source:
    def __init__(self, root: Path, ref: str | None = None):
        self.root, self.ref = root, ref

    def read(self, rel: str) -> str | None:
        if self.ref is None:
            p = self.root / rel
            return p.read_text(encoding="utf-8") if p.exists() else None
        r = subprocess.run(["git", "-C", str(self.root), "show", f"{self.ref}:{rel}"],
                           capture_output=True)
        return r.stdout.decode("utf-8") if r.returncode == 0 else None

    def syllabi(self) -> list[str]:
        if self.ref is None:
            return sorted(str(p.relative_to(self.root)) for p in (self.root / "courses").glob("*/*/syllabus.md"))
        r = subprocess.run(["git", "-C", str(self.root), "ls-tree", "-r", "--name-only", self.ref, "courses"],
                           capture_output=True, text=True)
        return sorted(x for x in r.stdout.splitlines() if re.fullmatch(r"courses/[^/]+/[^/]+/syllabus\.md", x))


def parse_matrix(text: str):
    rows = list(csv.reader(io.StringIO(text)))
    header = rows[0]
    cols = [norm_code(c) for c in header[2:]]
    data = {}
    for r in rows[1:]:
        if r and r[0].strip():
            data[norm_code(r[0])] = {cols[i] for i, v in enumerate(r[2:]) if i < len(cols) and v.strip() in ("+", "1", "x", "X")}
    return header, cols, data


# --------------------------------------------------------------------------- перевірки
def check_passport(pp: dict, rep: Report) -> dict:
    w = PASSPORT
    for key in ("program", "credits", "competencies", "program_learning_outcomes", "components"):
        if key not in pp:
            rep.error(w, f"відсутній обов'язковий розділ '{key}'")
    prog, cr = pp.get("program", {}), pp.get("credits", {})
    level = prog.get("degree_level_code")
    total = cr.get("total")
    if level not in CREDIT_NORMS:
        rep.error(w, f"невідомий degree_level_code '{level}' (допустимі: {', '.join(CREDIT_NORMS)})")
    elif total not in CREDIT_NORMS[level]:
        rep.error(w, f"загальний обсяг {total} ЄКТС не відповідає нормативу для рівня '{level}': {sorted(CREDIT_NORMS[level])}")
    mand = sum(c.get("credits", 0) for c in pp.get("components", []))
    elec = sum(s.get("credits", 0) for s in pp.get("elective_slots", []))
    if mand != cr.get("mandatory"):
        rep.error(w, f"сума кредитів обов'язкових компонентів {mand} ≠ credits.mandatory {cr.get('mandatory')}")
    if elec != cr.get("elective"):
        rep.error(w, f"сума кредитів вибіркових слотів {elec} ≠ credits.elective {cr.get('elective')}")
    if mand + elec != total:
        rep.error(w, f"обов'язкові ({mand}) + вибіркові ({elec}) = {mand + elec} ≠ загальний обсяг {total} ЄКТС")
    min_share = cr.get("min_elective_share")  # напр. 0.25 для бакалавра; задається в паспорті
    if total and min_share and elec / total < min_share - 1e-9:
        rep.error(w, f"частка вибіркових компонентів {elec / total:.0%} менша за мінімум {min_share:.0%}")
    ids = [c["id"] for c in pp.get("components", [])] + [c["id"] for c in pp.get("elective_pool", [])]
    for d in {i for i in ids if ids.count(i) > 1}:
        rep.error(w, f"дублікат ідентифікатора компонента {d}")
    slot_credits = {s.get("group"): s.get("credits") for s in pp.get("elective_slots", [])}
    for e in pp.get("elective_pool", []):
        for g in e.get("eligible_groups", []):
            if g not in slot_credits:
                rep.error(w, f"{e['id']}: невідома група вибіркових слотів '{g}'")
            elif slot_credits[g] != e.get("credits"):
                rep.error(w, f"{e['id']}: {e.get('credits')} ЄКТС не відповідає обсягу слота групи '{g}' ({slot_credits[g]} ЄКТС)")
    codes = set()
    comp = pp.get("competencies", {})
    for group in ("general", "special"):
        for it in comp.get(group, []):
            codes.add(it["code"])
    for it in pp.get("program_learning_outcomes", []):
        codes.add(it["code"])
    return {"ids": set(ids), "codes": codes | {"ІК"},
            "components": {c["id"]: c for c in pp.get("components", []) + pp.get("elective_pool", [])},
            "prn": {it["code"]: it["text"] for it in pp.get("program_learning_outcomes", [])}}


TOTAL_ROW_RE = re.compile(r"^\|\s*\*\*Разом\*\*\s*\|(.+)\|\s*$", re.M)


def check_syllabus(rel: str, text: str, ctx: dict, rep: Report) -> dict | None:
    try:
        fm, body = split_frontmatter(text)
    except Exception as e:  # noqa: BLE001
        rep.error(rel, f"некоректний frontmatter: {e}")
        return None
    for k in REQUIRED_FM:
        if k not in fm:
            rep.error(rel, f"відсутнє обов'язкове поле '{k}'")
    cid = norm_code(fm.get("course_id", ""))
    comp = ctx["components"].get(cid)
    if comp is None:
        rep.error(rel, f"course_id '{cid}' відсутній у {PASSPORT}")
        return fm
    if comp.get("path") and not rel.startswith(comp["path"] + "/"):
        rep.error(rel, f"{cid}: розташування не відповідає шляху з паспорта ({comp['path']})")
    credits = fm.get("credits_ects")
    if credits != comp.get("credits"):
        rep.error(rel, f"{cid}: credits_ects={credits} ≠ {comp.get('credits')} у паспорті ОП")
    h = fm.get("hours") or {}
    stub = fm.get("status") == "stub"
    if isinstance(credits, (int, float)) and h.get("total") != credits * HOURS_PER_CREDIT:
        rep.error(rel, f"{cid}: hours.total={h.get('total')} ≠ {credits} ЄКТС × {HOURS_PER_CREDIT} = {credits * HOURS_PER_CREDIT}")
    parts = [h.get("lectures"), h.get("labs"), h.get("self_study")]
    if all(isinstance(x, int) for x in parts):
        if sum(parts) != h.get("total"):
            rep.error(rel, f"{cid}: лекції ({parts[0]}) + практичні/лабораторні ({parts[1]}) + самостійна ({parts[2]}) = {sum(parts)} ≠ hours.total {h.get('total')}")
        if h.get("total") and parts[2] / h["total"] > 2 / 3 + 1e-9:
            rep.warn(rel, f"{cid}: частка самостійної роботи {parts[2] / h['total']:.0%} перевищує 2/3 обсягу")
        m = TOTAL_ROW_RE.search(body)
        if m:
            nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
            if len(nums) >= 5:
                t, aud, lec, lab, sr = nums[:5]
                if (t, lec, lab, sr) != (h["total"], parts[0], parts[1], parts[2]) or aud != lec + lab:
                    rep.error(rel, f"{cid}: рядок «Разом» таблиці обсягу ({t}/{aud}/{lec}/{lab}/{sr}) не збігається з frontmatter hours")
    elif not stub:
        rep.error(rel, f"{cid}: години lectures/labs/self_study мають бути цілими числами (дозволено null лише для status: stub)")
    for o in fm.get("program_learning_outcomes") or []:
        code = norm_code(o.get("code", "")) if isinstance(o, dict) else norm_code(o)
        if code not in ctx["prn"]:
            rep.error(rel, f"{cid}: невідомий ПРН '{code}'")
        elif isinstance(o, dict) and o.get("description") and o["description"].strip() != ctx["prn"][code].strip():
            rep.error(rel, f"{cid}: формулювання {code} відрізняється від паспорта ОП")
    for c in fm.get("competencies") or []:
        if norm_code(c) not in ctx["codes"]:
            rep.error(rel, f"{cid}: невідома компетентність '{c}'")
    for t in fm.get("tech_stack") or []:
        if not isinstance(t, dict) or not t.get("name") or "version" not in t or not t.get("role"):
            rep.error(rel, f"{cid}: кожен елемент tech_stack має містити name, version, role")
    norm = lambda x: (x or "").lower().replace("екзамен", "іспит")
    pc, sc = norm(comp.get("control")), norm(fm.get("control_form"))
    if pc and sc and not any(part.strip() in sc for part in pc.split("/")):
        rep.warn(rel, f"{cid}: форма контролю «{fm.get('control_form')}» не збігається з ОПП («{comp.get('control')}»)")
    d = fm.get("last_synced_with_industry")
    if d is not None and not DATE_RE.match(str(d)):
        rep.error(rel, f"{cid}: last_synced_with_industry має формат YYYY-MM-DD або null")
    if fm.get("degree_level") != ctx["degree_level"]:
        rep.error(rel, f"{cid}: degree_level '{fm.get('degree_level')}' ≠ '{ctx['degree_level']}' у паспорті")
    return fm


def check_matrix(cols, data, ctx, syllabi: dict, rep: Report):
    w = MATRIX
    for c in cols:
        if c not in ctx["ids"]:
            rep.error(w, f"стовпець '{c}' не є освітнім компонентом паспорта")
    for code in data:
        if code not in ctx["codes"]:
            rep.error(w, f"рядок '{code}' — невідомий код компетентності / ПРН")
    for code in ctx["codes"]:
        if code not in data:
            rep.error(w, f"код '{code}' з паспорта відсутній у матриці")
        elif not data[code]:
            rep.error(w, f"'{code}' не забезпечується жодним освітнім компонентом")
    for cid, fm in syllabi.items():
        rel = fm["_rel"]
        if cid not in cols:
            rep.error(w, f"компонент {cid} ({rel}) відсутній у матриці")
            continue
        m_prn = {k for k, s in data.items() if k.startswith("ПРН") and cid in s}
        s_prn = {norm_code(o["code"] if isinstance(o, dict) else o) for o in fm.get("program_learning_outcomes") or []}
        if m_prn != s_prn:
            rep.error(rel, f"{cid}: конфлікт ПРН із матрицею — лише в syllabus: {sorted(s_prn - m_prn) or '—'}; лише в матриці: {sorted(m_prn - s_prn) or '—'}")
        if fm.get("competencies") is not None:
            m_c = {k for k, s in data.items() if k[:2] in ("ЗК", "СК") and cid in s}
            s_c = {norm_code(c) for c in fm.get("competencies") or []}
            if m_c != s_c:
                rep.error(rel, f"{cid}: конфлікт компетентностей із матрицею — лише в syllabus: {sorted(s_c - m_c) or '—'}; лише в матриці: {sorted(m_c - s_c) or '—'}")


def sem_min(s):
    if isinstance(s, list):
        return min(s) if s else None
    return s


def check_prerequisites(syllabi: dict, ctx, rep: Report):
    graph = {}
    for cid, fm in syllabi.items():
        rel = fm["_rel"]
        pre = [norm_code(p) for p in fm.get("prerequisites") or []]
        graph[cid] = pre
        for p in pre:
            if p not in ctx["ids"]:
                rep.error(rel, f"{cid}: пререквізит {p} відсутній у паспорті ОП")
                continue
            if p == cid:
                rep.error(rel, f"{cid}: компонент не може бути пререквізитом сам для себе")
                continue
            s_self, s_pre = sem_min(fm.get("semester")), sem_min(syllabi.get(p, {}).get("semester"))
            if isinstance(s_self, int) and isinstance(s_pre, int) and s_pre >= s_self:
                rep.warn(rel, f"{cid} (семестр {s_self}): пререквізит {p} вивчається у семестрі {s_pre} — не раніше за сам компонент")
    # цикли (DFS)
    state: dict[str, int] = {}
    def dfs(n, path):
        state[n] = 1
        for m in graph.get(n, []):
            if state.get(m) == 1:
                cyc = path[path.index(m):] + [m] if m in path else [n, m]
                rep.error(syllabi[n]["_rel"], "цикл пререквізитів: " + " → ".join(cyc))
            elif state.get(m) is None and m in graph:
                dfs(m, path + [m])
        state[n] = 2
    for n in graph:
        if state.get(n) is None:
            dfs(n, [n])


# --------------------------------------------------------------------------- захист нормативних параметрів
def protected_snapshot(src: Source) -> dict:
    snap = {}
    t = src.read(PASSPORT)
    if t:
        pp = yaml.safe_load(t) or {}
        prog = pp.get("program", {})
        snap["passport.program"] = {k: prog.get(k) for k in ("degree_level", "degree_level_code", "nqf_level", "specialty", "field_of_knowledge")}
        snap["passport.credits"] = pp.get("credits")
        snap["passport.competencies"] = pp.get("competencies")
        snap["passport.program_learning_outcomes"] = pp.get("program_learning_outcomes")
        snap["passport.components"] = [(c.get("id"), c.get("credits")) for c in pp.get("components", [])]
        snap["passport.elective_slots"] = [(c.get("id"), c.get("credits")) for c in pp.get("elective_slots", [])]
        snap["passport.elective_pool"] = [(c.get("id"), c.get("credits")) for c in pp.get("elective_pool", [])]
    t = src.read(MATRIX)
    if t:
        _, cols, data = parse_matrix(t)
        snap["matrix"] = {k: sorted(v) for k, v in sorted(data.items())}
    for rel in src.syllabi():
        try:
            fm, _ = split_frontmatter(src.read(rel) or "")
        except Exception:  # noqa: BLE001
            continue
        snap[rel] = {k: fm.get(k) for k in PROTECTED_SYLLABUS}
    return snap


def check_protected(root: Path, base_ref: str, allowed: bool, rep: Report):
    base, head = protected_snapshot(Source(root, base_ref)), protected_snapshot(Source(root))
    changed = []
    for key in sorted(set(base) | set(head)):
        if key in base and key not in head and key.startswith("courses/"):
            changed.append((key, "видалено освітній компонент"))
        elif key not in base:
            if key.startswith("courses/"):
                changed.append((key, "додано новий освітній компонент"))
        elif base[key] != head[key]:
            if isinstance(base[key], dict) and isinstance(head[key], dict):
                fields = [f for f in set(base[key]) | set(head[key]) if base[key].get(f) != head[key].get(f)]
                changed.append((key, "змінено захищені поля: " + ", ".join(sorted(fields))))
            else:
                changed.append((key, "змінено захищені нормативні дані"))
    for where, what in changed:
        if allowed:
            rep.warn(where, f"{what} — дозволено тегом {ALLOW_TAG} гаранта ОП")
        else:
            rep.error(where, f"{what} без дозволу гаранта ОП (потрібен тег {ALLOW_TAG})")
    return changed


# --------------------------------------------------------------------------- main
def run(root: Path, base_ref: str | None, allowed: bool, strict: bool, fmt: str, as_json: bool) -> int:
    rep = Report(strict)
    pt = (root / PASSPORT)
    if not pt.exists():
        rep.error(PASSPORT, "файл не знайдено")
        rep.emit(fmt)
        return 1
    pp = yaml.safe_load(pt.read_text(encoding="utf-8")) or {}
    ctx = check_passport(pp, rep)
    ctx["degree_level"] = pp.get("program", {}).get("degree_level")
    syllabi = {}
    found = set()
    for p in sorted((root / "courses").glob("*/*/syllabus.md")):
        rel = str(p.relative_to(root))
        fm = check_syllabus(rel, p.read_text(encoding="utf-8"), ctx, rep)
        if fm and fm.get("course_id"):
            cid = norm_code(fm["course_id"])
            if cid in syllabi:
                rep.error(rel, f"дублікат course_id {cid} (також {syllabi[cid]['_rel']})")
            fm["_rel"] = rel
            syllabi[cid] = fm
            found.add(cid)
    for cid, c in ctx["components"].items():
        if cid not in found:
            rep.error(c.get("path", PASSPORT), f"{cid}: відсутній syllabus.md для компонента паспорта")
    mt = root / MATRIX
    if mt.exists():
        _, cols, data = parse_matrix(mt.read_text(encoding="utf-8"))
        check_matrix(cols, data, ctx, syllabi, rep)
    else:
        rep.error(MATRIX, "файл не знайдено")
    check_prerequisites(syllabi, ctx, rep)
    if base_ref:
        check_protected(root, base_ref, allowed, rep)
    if as_json:
        print(json.dumps({"errors": rep.errors, "warnings": rep.warnings}, ensure_ascii=False, indent=2))
    else:
        rep.emit(fmt)
    return 1 if rep.errors else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=REPO_ROOT)
    ap.add_argument("--base-ref", help="git-ревізія для перевірки захищених полів (напр. origin/main)")
    ap.add_argument("--allow-structure-change", action="store_true",
                    help="гарант ОП дозволив зміну нормативних параметрів (також env ALLOW_STRUCTURE_CHANGE=true)")
    ap.add_argument("--strict", action="store_true", help="попередження вважати помилками")
    ap.add_argument("--format", choices=["auto", "text", "github"], default="auto")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    allowed = a.allow_structure_change or os.environ.get("ALLOW_STRUCTURE_CHANGE", "").lower() == "true"
    sys.exit(run(a.root.resolve(), a.base_ref, allowed, a.strict, a.format, a.json))


if __name__ == "__main__":
    main()
