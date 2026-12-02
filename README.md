# CurInSync — Curriculum-to-Industry Sync

Автоматизована система синхронізації освітніх програм (ОП) та робочих програм навчальних дисциплін (РПНД)
із вимогами індустрії та стандартів освіти в парадигмі **Education-as-Code**.

Цей репозиторій містить **пілотний монорепозиторій** освітньо-професійної програми
«Комп’ютерні науки, робототехніка та 3D друк» (фаховий молодший бакалавр, F3 «Комп’ютерні науки», 180 ЄКТС)
Полтавського фахового коледжу ПУЕТ та НН центру «STEAM-Хаб». Цільовий репозиторій пілоту —
[`steamhubpuet/op-F3-cs_robotics_3d`](https://github.com/steamhubpuet/op-F3-cs_robotics_3d); див.
[docs/ORG_SETUP.md](docs/ORG_SETUP.md), як перенести вміст.

## Як це працює

```text
 raw_docs/ (.docx, локально)            щомісяця / вручну
        │ scripts/migrate_rpnd.py               │
        ▼                                       ▼
 courses/**/syllabus.md  ◄──── PR ──── curriculum-sync.yml (Claude Code / Codex, CLAUDE.md)
 program_passport.yaml          │
 matrix_competencies.csv        ▼
                       validate-program.yml ── check_matrix.py + автотести labs/
                                │  рев'ю CODEOWNERS (викладач, гарант ОП)
                                ▼ merge у main
                       build-official-pdfs.yml ── Pandoc + Typst ── PDF (артефакт + Release)
```

## Структура

| Шлях | Призначення |
|---|---|
| [`CLAUDE.md`](CLAUDE.md), [`AGENTS.md`](AGENTS.md) | Конституція AI-агента та жорсткі обмеження (`[ALLOW-STRUCTURE-CHANGE]`) |
| [`program_passport.yaml`](program_passport.yaml) | Паспорт ОП: рівень, спеціальність, кредити, ІК/ЗК/СК, ПРН, перелік компонентів |
| [`matrix_competencies.csv`](matrix_competencies.csv) | Матриця компетентностей і ПРН × освітні компоненти |
| `courses/mandatory/ok-NN-*/` | 35 обов’язкових компонентів (ОК01–ОК35): `syllabus.md`, `labs/`, `tests/` |
| `courses/elective/vk-NN-*/` | Вибіркові дисципліни (ВД1 «ШІ», ВД2 «Імерсивні технології») |
| [`templates/puet_rpnd_template.typ`](templates/puet_rpnd_template.typ) | Шаблон верстки РПНД (Pandoc → Typst) |
| [`scripts/check_matrix.py`](scripts/check_matrix.py) | Валідація кредитів, годин, матриці ПРН, пререквізитів, захищених полів |
| [`scripts/migrate_rpnd.py`](scripts/migrate_rpnd.py) | Конвертація РПНД `.docx` → `syllabus.md` |
| [`scripts/build_pdf.sh`](scripts/build_pdf.sh) | Генерація офіційних PDF |
| [`scripts/run_lab_tests.py`](scripts/run_lab_tests.py) | Збірка й автотести лабораторних (pytest, PlatformIO, npm, CMake) |
| `.github/workflows/` | `curriculum-sync.yml`, `validate-program.yml`, `build-official-pdfs.yml` |
| [`.github/CODEOWNERS`](.github/CODEOWNERS) | Відповідальність викладачів і гаранта |

## Стан міграції

- Паспорт ОП, усі компетентності (ІК, ЗК01–08, СК01–19), ПРН01–22 і обидві матриці перенесено з
  «ОПП_КНР3D перевірено_.docx»; семестри та пререквізити — зі структурно-логічної схеми ОПП.
- **16 РПНД мігровано повністю** (ОК07, 08, 09, 12, 14, 17, 18, 22, 23, 24, 25, 28, 29, 30, ВД1, ВД2).
- **21 компонент — заготовки** (`status: stub`) з нормативними даними з ОПП; РПНД для них ще немає у вихідних документах.
- Розбіжності, знайдені у вихідних документах, — у [docs/MIGRATION_REPORT.md](docs/MIGRATION_REPORT.md).

## Локальна робота

```bash
pip install -r requirements.txt
python scripts/check_matrix.py                      # валідація
python -m pytest -q scripts/tests                   # тести валідатора
python scripts/run_lab_tests.py                     # автотести лабораторних
scripts/build_pdf.sh                                # PDF у build/pdf/ (потрібні pandoc ≥ 3.1, typst ≥ 0.12)

# міграція нової РПНД (файл кладемо в raw_docs/, який не потрапляє в git)
python scripts/migrate_rpnd.py "raw_docs/ОК19 - бази даних.docx" --course-id ОК19
```

Робота з Claude Code локально: відкрийте каталог репозиторію й виконайте `claude` — агент автоматично прочитає `CLAUDE.md`.

## Зміна нормативних параметрів

Кредити, години, ПРН, компетентності, пререквізити, рівень і шифр спеціальності змінюються **лише** з дозволу гаранта ОП:
гарант залишає в PR рев’ю (або коментар) із текстом `[ALLOW-STRUCTURE-CHANGE]`, або сам створює PR із цим тегом в описі.
Без цього `validate-program` блокує злиття.
