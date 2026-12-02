# CurInSync — Curriculum-to-Industry Sync

Набір інструментів, що перетворює репозиторій освітньої програми (ОП) у парадигмі **Education-as-Code**
на систему, яка сама перевіряє цілісність ОП, щомісяця пропонує оновлення змісту дисциплін
відповідно до індустрії та верстає офіційні PDF робочих програм.

**Дані ОП тут не зберігаються.** Джерелом істини є репозиторій програми, у пілоті —
[`steamhubpuet/op-F3-cs_robotics_3d`](https://github.com/steamhubpuet/op-F3-cs_robotics_3d)
(«Комп’ютерні науки, робототехніка та 3D друк», ФМБ, 180 ЄКТС): `program_passport.yaml`,
`matrix_competencies.csv`, `courses/**/syllabus.md`, `MIGRATION_NOTES.md`, `scripts/check_matrix.py`, `CLAUDE.md`.
CurInSync пристосовано саме до цієї схеми; аналіз — у [docs/ANALYSIS.md](docs/ANALYSIS.md).

## Як це працює

```text
 courses/**/syllabus.md ◄── PR ── curriculum-sync.yml   (щомісяця 1-го о 06:00 UTC або вручну;
 program_passport.yaml          │                         Claude Code / Codex за CLAUDE.md)
 matrix_competencies.csv        ▼
                     validate-program.yml
                       ├ scripts/check_matrix.py    (власний валідатор ОП: кредити, години, ПРН, пререквізити)
                       ├ scripts/check_structure.py (захищені поля змінено лише з [ALLOW-STRUCTURE-CHANGE] від гаранта)
                       └ scripts/run_lab_tests.py   (pytest / PlatformIO / npm / CMake у змінених дисциплінах)
                                │  рев'ю CODEOWNERS → merge у main
                                ▼
                     build-official-pdfs.yml ── Pandoc + Typst ── PDF РПНД (артефакт + Release)
```

## Склад набору

| Шлях | Куди потрапляє в репозиторії ОП | Призначення |
|---|---|---|
| `kit/.github/workflows/validate-program.yml` | `.github/workflows/` | Перевірки кожного PR, обов'язковий check `validate` |
| `kit/.github/workflows/curriculum-sync.yml` | `.github/workflows/` | Агент синхронізації з індустрією, PR у гілці `ai-sync/curriculum-<N>` |
| `kit/.github/workflows/build-official-pdfs.yml` | `.github/workflows/` | Офіційні PDF після merge у `main` |
| `kit/.github/prompts/curriculum-sync.md` | `.github/prompts/` | Завдання агенту й формат звіту PR (Що застаріло / Що змінено / Обґрунтування / Верифікація) |
| `kit/scripts/check_structure.py` | `scripts/` | Порівняння захищених полів з базовою гілкою (поля з розділу «Захищена структура» `CLAUDE.md`) |
| `kit/scripts/render_pdf_source.py`, `build_pdf.sh` | `scripts/` | `syllabus.md` → Markdown для верстки → PDF |
| `kit/scripts/run_lab_tests.py` | `scripts/` | Автотести лабораторних |
| `kit/templates/puet_rpnd_template.typ` | `templates/` | Шаблон РПНД (Typst) |
| `kit/CLAUDE.curinsync.md` | дописується в `CLAUDE.md` | Сценарії агента (не змінює наявний розділ «Захищена структура») |
| `kit/AGENTS.md`, `kit/.mcp.json` | корінь (якщо немає) | Інструкції для Codex, MCP-сервери (fetch, GitHub) |
| `kit/patches/check_matrix-tech-profile.patch` | вручну, з тегом | Необов'язково: `tech_stack` з версіями й `industry_benchmarks` |
| `examples/ok-09`, `examples/ok-28` | `--with-examples` | Еталонні лабораторні з автотестами (PlatformIO + Unity, pytest) |

`install.sh` не змінює паспорт, матрицю, силабуси й `scripts/check_matrix.py`, а наявні файли прикладів не перезаписує.

## Встановлення

```bash
git clone https://github.com/wasilews2009/CurInSync.git
cd op-F3-cs_robotics_3d && git switch -c curinsync-install
../CurInSync/install.sh . --with-examples
python scripts/check_matrix.py && python scripts/check_structure.py --base-ref main
git add -A && git commit -m "CurInSync: встановлення [ALLOW-STRUCTURE-CHANGE]"
```

Перше встановлення додає workflows і файли-запобіжники, тому `check_structure.py` його блокує:
PR встановлення відкриває або схвалює гарант ОП із тегом `[ALLOW-STRUCTURE-CHANGE]`.
Повний покроковий порядок і налаштування GitHub — у [docs/ORG_SETUP.md](docs/ORG_SETUP.md).

Оновлення набору — та сама команда; вона перезаписує лише файли CurInSync.

## Розробка набору

```bash
pip install pyyaml pytest platformio
git clone https://github.com/steamhubpuet/op-F3-cs_robotics_3d.git /tmp/op
OP_REPO=/tmp/op python -m pytest -q tests
```

Тести копіюють репозиторій ОП у тимчасовий каталог, встановлюють набір і перевіряють, що дані ОП не змінились,
валідація проходить, зміни годин / ПРН / пререквізитів / матриці / паспорта / запобіжників блокуються без тегу,
зміни змісту й `tech_stack` дозволені, приклади лабораторних проходять, PDF збирається (потрібні Pandoc ≥ 3.2 і Typst 0.13).
Те саме виконує [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Безпека

- API-ключі — лише в GitHub Actions Secrets або за корпоративним шлюзом (`ANTHROPIC_BASE_URL`, `OPENAI_BASE_URL`).
- У репозиторій ОП не потрапляють персональні дані студентів (оцінки, ІПН, номери залікових книжок);
  `raw_docs/` — у `.gitignore`. Телефони й особисті email викладачів також лишаються в `raw_docs/`.
- `curriculum-sync` запускається лише за розкладом і вручну (`workflow_dispatch`), тому PR агента не запускає агента повторно.
