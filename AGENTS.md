# AGENTS.md (OpenAI Codex CLI та інші агенти)

Єдиний джерельний документ правил для всіх AI-агентів цього репозиторію — **[CLAUDE.md](CLAUDE.md)**.
Прочитай його повністю перед будь-якою дією та дотримуйся без винятків.

Ключові заборони (повний перелік — розділ 3 CLAUDE.md): без тегу `[ALLOW-STRUCTURE-CHANGE]` від гаранта ОП
не змінюй кредити ЄКТС, години, коди та формулювання ПРН/компетентностей, пререквізити, рівень освіти, шифр спеціальності,
`matrix_competencies.csv`, `program_passport.yaml`, `.github/`, `templates/`, `scripts/`, `CLAUDE.md`, `AGENTS.md`.
Не додавай персональні дані здобувачів і секрети. Перед завершенням запусти
`python scripts/check_matrix.py --base-ref origin/main` і `python scripts/run_lab_tests.py --changed origin/main`,
а звіт запиши в `build/ai-sync/pr_body.md` у форматі розділу 5 CLAUDE.md.
