#!/usr/bin/env python3
"""Генерує Markdown-версію паспорта ОП (для PDF) з program_passport.yaml і matrix_competencies.csv."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from curinsync_lib import REPO_ROOT, dump_yaml, iter_syllabi, load_matrix, load_passport, read_syllabus  # noqa: E402

GROUPS = {"general": "Освітні компоненти, що формують загальні компетентності",
          "special": "Освітні компоненти, що формують спеціальні компетентності",
          "practice": "Практична підготовка", "attestation": "Атестація здобувачів освіти"}


def main(out: Path):
    pp = load_passport()
    d = pp.data
    prog, cr = d["program"], d["credits"]
    sem = {}
    for p in iter_syllabi():
        fm, _ = read_syllabus(p)
        sem[fm["course_id"]] = fm.get("semester")
    L = [f"# Опис освітньо-професійної програми", "",
         "| Параметр | Значення |", "|---|---|",
         f"| Заклад освіти | {prog['institution']} |",
         f"| Ступінь | {prog['degree_level']} (НРК — {prog['nqf_level']} рівень) |",
         f"| Галузь знань | {prog['field_of_knowledge']['code']} «{prog['field_of_knowledge']['title']}» |",
         f"| Спеціальність | {prog['specialty']['code']} «{prog['specialty']['title']}» |",
         f"| Кваліфікація | {prog['qualification']} |",
         f"| Обсяг програми | {cr['total']} кредитів ЄКТС ({cr['basis']}) |",
         f"| Мова викладання | {prog['language']} |",
         f"| Стандарт | {prog['standard']['title']}, {prog['standard']['order']} |", "",
         "## Інтегральна компетентність", "", d["competencies"]["integral"], "",
         "## Загальні компетентності", ""]
    L += [f"- **{c['code']}.** {c['text']}" for c in d["competencies"]["general"]]
    L += ["", "## Спеціальні компетентності", ""]
    L += [f"- **{c['code']}.** {c['text']}" for c in d["competencies"]["special"]]
    L += ["", "## Програмні результати навчання", ""]
    L += [f"- **{c['code']}.** {c['text']}" for c in d["program_learning_outcomes"]]
    L += ["", "## Перелік освітніх компонентів", "",
          "| Код | Освітній компонент | ЄКТС | Семестр | Форма контролю |", "|---|---|---:|---|---|"]
    for g, title in GROUPS.items():
        items = [c for c in d["components"] if c["group"] == g]
        L.append(f"| | **{title}** | **{sum(c['credits'] for c in items)}** | | |")
        for c in items:
            s = sem.get(c["id"])
            s = ", ".join(map(str, s)) if isinstance(s, list) else (s or "—")
            L.append(f"| {c['id']} | {c['title']} | {c['credits']} | {s} | {c.get('control') or '—'} |")
    L.append(f"| | **Вибіркові освітні компоненти** | **{cr['elective']}** | | |")
    for s in d.get("elective_slots", []):
        L.append(f"| {s['id']} | {s['title']} | {s['credits']} | — | {s['control']} |")
    L.append(f"| | **Загальний обсяг ОПП** | **{cr['total']}** | | |")
    L += ["", "## Матриця відповідності ПРН освітнім компонентам", ""]
    cols, m = load_matrix()
    used = [c for c in cols if any(c in v for k, v in m.items() if k.startswith("ПРН"))]
    L.append("| ПРН | " + " | ".join(used) + " |")
    L.append("|---|" + "---|" * len(used))
    for k, v in m.items():
        if k.startswith("ПРН"):
            L.append(f"| {k} | " + " | ".join("+" if c in v else "" for c in used) + " |")
    meta = {"title": prog["title"], "doc_kind": "ОСВІТНЬО-ПРОФЕСІЙНА ПРОГРАМА",
            "doc_subtitle": prog["degree_level"], "degree_level": prog["degree_level"],
            "specialty": f"{prog['specialty']['code']} {prog['specialty']['title']}",
            "academic_year": prog["academic_year"]}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("---\n" + dump_yaml(meta) + "---\n\n" + "\n".join(L) + "\n", encoding="utf-8")
    print(f"Записано {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "build" / "program_passport.md")
