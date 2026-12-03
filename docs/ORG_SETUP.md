# Що зробити адміністратору й гаранту ОП

Ці кроки потребують прав власника організації `steamhubpuet` або адміністратора репозиторію
`op-F3-cs_robotics_3d`, тому виконуються вручну. Порядок важливий: спершу налаштування GitHub (1–3),
потім PR встановлення (4), далі захист гілки (5) і перший запуск (6).

## 1. Організація та GitHub Campus Program

1. Подати заявку на [GitHub Campus Program](https://education.github.com/schools) від імені ПУЕТ.
2. **Organization settings → Verified and approved domains**: додати й верифікувати `puet.edu.ua` (TXT-запис у DNS).
3. **Authentication security**: увімкнути *Require two-factor authentication*.
4. **Teams**: `garanty-op` (*Maintain*), `vykladachi` і `steam-lab` (*Write*), `students` (*Read*).

## 2. Гарант ОП і CODEOWNERS

Гарант за паспортом — Матвієнко Юрій. Тег `[ALLOW-STRUCTURE-CHANGE]` зараховується, лише коли його поставив гарант
(в описі PR, який відкрив гарант, у коментарі гаранта або в його рев'ю).

- **Settings → Secrets and variables → Actions → Variables**: `GUARANTOR_GITHUB` = GitHub-логін(и) гаранта через кому.
  Без змінної гарантом вважаються власники `/program_passport.yaml` у `.github/CODEOWNERS` (зараз `@steamhubpuet`).
- `steamhubpuet` — особистий обліковий запис, а не організація. Якщо Claude чи інший агент працює від цього самого
  облікового запису, його тексти мають підпис «Generated with/by Claude Code», і `validate-program` не зараховує тег
  у підписаних текстах. Надійніше дати гаранту окремий особистий логін, а агенту — окремий токен.
- Команди (`garanty-op`, `vykladachi`) можливі лише в організації: для цього створіть організацію й перенесіть до неї
  репозиторій (*Settings → Transfer ownership*). До того в `.github/CODEOWNERS` вказуйте особисті логіни викладачів
  (у коментарях поруч — укладачі РПНД), яким надано доступ *Write*.

## 3. Секрети та змінні Actions

| Назва | Тип | Призначення |
|---|---|---|
| `ANTHROPIC_API_KEY` | secret | ключ Claude API або ключ університетського шлюзу LiteLLM з лімітом витрат |
| `OPENAI_API_KEY` | secret | необов'язково, для агента Codex CLI |
| `CURINSYNC_PR_TOKEN` | secret | fine-grained PAT або токен GitHub App (Contents + Pull requests: write). Без нього PR агента не запускає `validate-program` |
| `GUARANTOR_GITHUB` | variable | логін(и) гаранта (див. крок 2) |
| `ANTHROPIC_BASE_URL` / `OPENAI_BASE_URL` | variable | адреса корпоративного API-шлюзу |
| `CURINSYNC_MODEL` | variable | необов'язково, модель агента |
| `CURINSYNC_PUBLISH_RELEASE` | variable | `false`, щоб не створювати GitHub Release з PDF |

**Settings → Actions → General → Workflow permissions**: *Read and write* і
*Allow GitHub Actions to create and approve pull requests*.

## 4. PR встановлення CurInSync

У локальному каталозі `op-F3-cs_robotics_3d` (поруч із ним — клон CurInSync; `raw_docs/` уже в `.gitignore`):

```bash
cd op-F3-cs_robotics_3d
git pull
git switch -c curinsync-install
../CurInSync/install.sh . --with-examples
pip install pyyaml
python scripts/check_matrix.py            # має бути «Помилок: 0», 29 попереджень як і до встановлення
git add -A
git commit -m "CurInSync: встановлення workflows і запобіжників [ALLOW-STRUCTURE-CHANGE]"
git push -u origin curinsync-install
```

Відкрийте PR у `main`. Гарант пише `[ALLOW-STRUCTURE-CHANGE]` в описі PR: встановлення додає нові workflows
і доповнює `CLAUDE.md`, а це файли-запобіжники. Якщо тег з'явився в коментарі вже після запуску перевірки,
перезапустіть її (*Re-run jobs*) або відредагуйте опис PR. Після зеленого `validate` — merge.

## 5. Захист гілки `main` (Settings → Rules → Rulesets)

- *Require a pull request before merging*, щонайменше 1 схвалення, *Require review from Code Owners*;
- *Require status checks to pass*: `validate`;
- заборонити force-push і видалення гілки, без обходу правил.

## 6. Перший запуск

**Actions → curriculum-sync → Run workflow** (можна задати `custom_focus`, наприклад «ОК 09, ОК 24: версії ESP-IDF і MQTT»).
Агент відкриє PR `ai-sync/curriculum-<N>` зі звітом. Після merge `build-official-pdfs` збере PDF РПНД
(артефакт запуску й розділ *Releases*). Далі запуск відбувається автоматично 1-го числа щомісяця о 06:00 UTC.

## 7. Рішення, які чекають на гаранта

- Відкриті питання в `MIGRATION_NOTES.md` (N-01 кредити ОК 21; пререквізити, що не передують семестру; форми контролю).
- Чи вмикати розширений технологічний профіль: `kit/patches/check_matrix-tech-profile.patch` дозволяє
  `tech_stack` з версіями (`{name, version, role, eol, source}`) і поле `industry_benchmarks`.
  Це зміна `scripts/check_matrix.py`, тобто захищена; застосовується `git apply` у PR з тегом.
