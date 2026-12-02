#!/usr/bin/env python3
"""Міграція РПНД (.docx) у syllabus.md (YAML frontmatter + Markdown).

Використання:
    python scripts/migrate_rpnd.py raw_docs/<файл>.docx --course-id ОК09 [--out PATH] [--json]

Скрипт читає типову структуру програми навчальної дисципліни ПУЕТ
(розділи «Вступ», «1. Мета і завдання», «2. Перелік компетентностей»,
«3. Нормативний зміст…», «4. Інформаційний обсяг», «5. Список літератури»,
«6. Форма підсумкового контролю», «7. Зміст програми», далі — критерії оцінювання)
і формує syllabus.md. Нормативні дані (кредити, семестр, пререквізити) береться з
program_passport.yaml та, якщо файл уже існує, з поточного frontmatter syllabus.md —
мігрування ніколи не перезаписує нормативні поля, вже затверджені в репозиторії.

Вихідні .docx мають лежати в raw_docs/ (каталог у .gitignore).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import docx  # python-docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
except ImportError:  # pragma: no cover
    sys.exit("Потрібен пакет python-docx: pip install python-docx")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from curinsync_lib import (  # noqa: E402
    load_passport, read_syllabus, write_syllabus, norm_code, REPO_ROOT,
)

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# --------------------------------------------------------------------------- docx → потік елементів
def iter_blocks(path: Path):
    d = docx.Document(str(path))
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(el, d)
            text = " ".join(p.text.split())
            if not text:
                continue
            is_list = el.find(f"{W_NS}pPr/{W_NS}numPr") is not None
            yield ("p", text, is_list)
        elif tag == "tbl":
            rows = []
            for r in Table(el, d).rows:
                cells, prev = [], None
                for c in r.cells:
                    if c._tc is prev:
                        continue
                    prev = c._tc
                    cells.append(" ".join(c.text.split()))
                rows.append(cells)
            yield ("t", rows, False)


SEC_RE = re.compile(r"^([1-9]|1[0-2])\.\s+(.+)$")
SUB_RE = re.compile(r"^(\d\.\d)\.\s+(.*)$")
MOD_RE = re.compile(r"^(Змістовий модуль|Розділ|Модуль)\s*\d+", re.I)
TOPIC_RE = re.compile(r"^Тема\.?\s*\d+(\.\d+)?\.?", re.I)
KNOWN_SECTIONS = ("мета", "перелік", "нормативний", "інформаційний", "список", "форма",
                  "зміст", "порядок", "критерії", "методи", "засоби", "оцінювання")


def is_section_heading(text: str) -> bool:
    m = SEC_RE.match(text)
    if not m or len(text) > 260:
        return False
    head = m.group(2).lower()
    return any(head.startswith(k) for k in KNOWN_SECTIONS)


def to_int(v: str):
    v = v.strip().replace(",", ".")
    if v in ("", "-", "–", "—"):
        return 0
    try:
        return int(float(v))
    except ValueError:
        return None


# --------------------------------------------------------------------------- розбір
def parse(path: Path) -> dict:
    blocks = list(iter_blocks(path))
    res = {"title": None, "authors": [], "intro": [], "related": [], "sections": [],
           "competencies": [], "prn": [], "topics": [], "totals": None,
           "control_form": None, "literature": {}}

    # назва: перший рядок у «…» або великими літерами після назви закладу
    for kind, text, _ in blocks[:25]:
        if kind == "p" and text.startswith("«"):
            res["title"] = text.strip("«»\" ")
            break
    if not res["title"]:
        caps = []
        for kind, text, _ in blocks[1:12]:
            if kind != "p":
                continue
            if text.isupper() and "ПОЛТАВ" not in text:
                caps.append(text)
            elif caps:
                break
        res["title"] = " ".join(caps).capitalize() if caps else path.stem

    # укладачі
    i = 0
    while i < len(blocks):
        kind, text, _ = blocks[i]
        if kind == "p" and re.match(r"^Укладач(і)?:?$", text):
            j = i + 1
            while j < len(blocks) and blocks[j][0] == "p" and not re.match(r"^(ЗМІСТ|Вступ|Рецензент)", blocks[j][1]):
                m = re.match(r"^([А-ЯІЇЄҐ’'\-]{2,}\s+[А-ЯІЇЄҐ][а-яіїєґ’'\-]+)", blocks[j][1])
                if m:
                    res["authors"].append(m.group(1))
                j += 1
            break
        i += 1

    # початок змістовної частини: останній «Вступ» перед «1. Мета»
    start = 0
    for idx, (kind, text, _) in enumerate(blocks):
        if kind == "p" and re.match(r"^Вступ\b", text) and not re.search(r"\t|\s\d+$", text):
            start = idx
        if kind == "p" and is_section_heading(text) and text.lower().startswith("1. мета") and idx > start and start:
            break
    body = blocks[start + 1:] if start else blocks

    current = {"heading": "Вступ", "items": []}
    for kind, text, is_list in body:
        if kind == "p" and re.match(r"^Рецензент", text):
            break
        if kind == "p" and is_section_heading(text):
            res["sections"].append(current)
            current = {"heading": text, "items": []}
            continue
        current["items"].append((kind, text, is_list))
    res["sections"].append(current)

    for sec in res["sections"]:
        h = sec["heading"].lower()
        texts = [t for k, t, _ in sec["items"] if k == "p"]
        if h == "вступ":
            res["intro"] = texts
            for t in texts:
                if t.startswith("Міждисциплінарні"):
                    res["related"] = re.findall(r"«([^»]+)»", t)
        elif re.match(r"^2\.\s*перелік", h):
            seen = []
            for t in texts:
                m = re.match(r"^(ЗК|СК)\s*(\d+)", t)
                if m:
                    c = norm_code(m.group(1) + m.group(2))
                    if c not in seen:
                        seen.append(c)
            res["competencies"] = seen
        elif re.match(r"^3\.\s*нормативний", h):
            seen = []
            for t in texts:
                m = re.match(r"^П?РН\s*0?(\d+)", t)
                if m:
                    c = norm_code("ПРН" + m.group(1))
                    if c not in seen:
                        seen.append(c)
            res["prn"] = seen
        elif re.match(r"^4\.\s*інформаційний", h):
            tables = [t for k, t, _ in sec["items"] if k == "t"]
            if tables:
                res["topics"], res["totals"] = parse_topic_table(tables[0])
        elif re.match(r"^5\.\s*список", h):
            group = "Базова"
            for k, t, _ in sec["items"]:
                if k != "p":
                    continue
                m = re.match(r"^(Базова|Основна|Допоміжна|Додаткова|Інтернет[ -]ресурси|Інформаційні ресурси)\b.*?:?$", t, re.I)
                if m and len(t) < 60:
                    group = t.rstrip(":")
                    continue
                res["literature"].setdefault(group, []).append(re.sub(r"^\d+\.\s*", "", t))
        elif re.match(r"^6\.\s*форма", h):
            m = re.search(r"[–—-]\s*(.+)$", sec["heading"])
            form = m.group(1) if m else (texts[0] if texts else None)
            if form:
                res["control_form"] = form.strip(" .").capitalize()
    return res


def parse_topic_table(rows):
    topics, totals, module = [], None, None
    for r in rows:
        cells = [c for c in r]
        joined = " ".join(cells)
        if len(set(cells)) == 1 and MOD_RE.match(cells[0] or ""):
            module = cells[0]
            continue
        if any(re.match(r"^(Разом|Усього|Всього)", c or "", re.I) for c in cells[:2]):
            nums = [to_int(c) for c in cells[1:] if to_int(c) is not None]
            if len(nums) >= 5:
                totals = dict(zip(("total", "classroom", "lectures", "labs", "self_study"), nums[-5:]))
            continue
        # рядок теми: назва + 5 чисел у кінці
        nums = [to_int(c) for c in cells[-5:]]
        if len(cells) >= 6 and all(n is not None for n in nums):
            name = next((c for c in cells[:-5] if c and not re.fullmatch(r"[\d.]+", c)), "")
            if MOD_RE.match(name):
                module = name
                continue
            num = next((c for c in cells[:-5] if re.fullmatch(r"\d+(\.\d+)?", c or "")), None)
            if num and not TOPIC_RE.match(name):
                name = f"Тема {num}. {name}"
            if name:
                topics.append({"module": module, "title": name, "total": nums[0], "classroom": nums[1],
                               "lectures": nums[2], "labs": nums[3], "self_study": nums[4]})
        elif MOD_RE.match(joined):
            module = cells[0] if cells[0] else joined
    return topics, totals


# --------------------------------------------------------------------------- Markdown
def md_table(rows):
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    esc = lambda c: c.replace("|", "\\|")
    lens = [max(len(r[i]) for r in rows) for i in range(width)]
    total = sum(lens) or 1
    seps = ["-" * max(3, round(60 * n / total)) for n in lens]
    out = ["| " + " | ".join(esc(c) for c in rows[0]) + " |", "|" + "|".join(seps) + "|"]
    for r in rows[1:]:
        out.append("| " + " | ".join(esc(c) for c in r) + " |")
    return "\n".join(out)


def render_body(res: dict, course: dict) -> str:
    out = [f"# {course['title']}", ""]
    for sec in res["sections"]:
        h = sec["heading"]
        hl = h.lower()
        if re.match(r"^6\.\s*форма", hl):
            out += ["## 6. Форма підсумкового контролю", "", res["control_form"] or "", ""]
            out += [t for k, t, _ in sec["items"] if k == "p"]
            out.append("")
            continue
        out += [f"## {h}", ""]
        if re.match(r"^4\.\s*інформаційний", hl) and res["topics"]:
            out.append("| Модуль / тема | Усього | Ауд. | Лекц. | Практ. / лаб. | Самост. |")
            out.append("|" + "-" * 40 + "|" + "|".join(["--------:"] * 5) + "|")
            mod = object()
            for t in res["topics"]:
                if t["module"] != mod and t["module"]:
                    out.append(f"| **{t['module']}** | | | | | |")
                mod = t["module"]
                out.append(f"| {t['title']} | {t['total']} | {t['classroom']} | {t['lectures']} | {t['labs']} | {t['self_study']} |")
            if res["totals"]:
                tt = res["totals"]
                out.append(f"| **Разом** | **{tt['total']}** | **{tt['classroom']}** | **{tt['lectures']}** | **{tt['labs']}** | **{tt['self_study']}** |")
            out += ["", "> Код лабораторних / практичних робіт — у каталозі [`labs/`](labs/), автотести — у [`tests/`](tests/).", ""]
            continue
        if re.match(r"^5\.\s*список", hl) and res["literature"]:
            for group, items in res["literature"].items():
                out += [f"### {group}", ""]
                out += [f"{n}. {it}" for n, it in enumerate(items, 1)]
                out.append("")
            continue
        for kind, text, is_list in sec["items"]:
            if kind == "t":
                out += [md_table(text), ""]
                continue
            sm = SUB_RE.match(text)
            if MOD_RE.match(text) and len(text) < 300:
                out += [f"### {text}", ""]
            elif TOPIC_RE.match(text) and len(text) < 300:
                out += [f"#### {text}", ""]
            elif sm:
                out += [f"**{sm.group(1)}.** {sm.group(2)}", ""]
            elif is_list:
                out.append(f"- {text}")
            else:
                if out and out[-1].startswith("- "):
                    out.append("")
                out += [text, ""]
        out.append("")
    md = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"


def build(docx_path: Path, course_id: str, out: Path | None):
    passport = load_passport()
    course = passport.component(course_id)
    if course is None:
        sys.exit(f"Освітній компонент {course_id} відсутній у program_passport.yaml")
    res = parse(docx_path)
    target = out or (REPO_ROOT / course["path"] / "syllabus.md")
    existing = read_syllabus(target)[0] if target.exists() else {}
    fm = dict(existing)
    fm.setdefault("course_id", course_id)
    fm.setdefault("title", course["title"])
    fm.setdefault("credits_ects", course["credits"])
    if res["totals"] and "hours" not in existing:
        t = res["totals"]
        fm["hours"] = {"total": t["total"], "lectures": t["lectures"], "labs": t["labs"], "self_study": t["self_study"]}
    if res["prn"] and "program_learning_outcomes" not in existing:
        fm["program_learning_outcomes"] = [
            {"code": c, "description": passport.outcome_text(c)} for c in res["prn"]]
    if res["competencies"] and "competencies" not in existing:
        fm["competencies"] = res["competencies"]
    if res["authors"] and "authors" not in existing:
        fm["authors"] = res["authors"]
    fm.setdefault("control_form", res["control_form"])
    fm.setdefault("related_courses", res["related"])
    fm["source_document"] = docx_path.name
    body = render_body(res, course)
    write_syllabus(target, fm, body)
    return target, res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docx", type=Path)
    ap.add_argument("--course-id", required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", action="store_true", help="лише вивести результат розбору у JSON")
    a = ap.parse_args()
    if a.json:
        r = parse(a.docx)
        r.pop("sections")
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    target, _ = build(a.docx, a.course_id, a.out)
    print(f"Записано {target}")


if __name__ == "__main__":
    main()
