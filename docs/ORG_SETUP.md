# Кроки, які потребують дій адміністратора (етап 1 ТЗ та налаштування GitHub)

Ці дії неможливо виконати автоматично з цього репозиторію — потрібні права власника організації.

## 1. Організація та GitHub Campus Program
1. Створити або використати організацію (зараз — `steamhubpuet`) і подати заявку на
   [GitHub Campus Program](https://education.github.com/schools) від імені ПУЕТ.
2. **Settings → Verified and approved domains**: додати й верифікувати домен `puet.edu.ua` (TXT-запис у DNS університету).
3. **Settings → Authentication security**: увімкнути *Require two-factor authentication* для всіх учасників.
4. **Teams**: створити `garanty-op`, `vykladachi`, `steam-lab`, `students`. Права на репозиторій ОП:
   `garanty-op` — *Maintain*, `vykladachi` і `steam-lab` — *Write*, `students` — *Read*.

## 2. Перенесення вмісту в `steamhubpuet/op-F3-cs_robotics_3d`
У вас уже є локальний каталог `op-F3-cs_robotics_3d` (клон цільового репозиторію) і `raw_docs/` поруч:
```bash
cd op-F3-cs_robotics_3d
git remote add curinsync https://github.com/wasilews2009/CurInSync.git
git fetch curinsync main
git merge --allow-unrelated-histories curinsync/main   # конфлікт можливий лише в README.md
git push origin main
```
`raw_docs/` у `.gitignore`: вихідні .docx можна тримати в `op-F3-cs_robotics_3d/raw_docs/` — у git вони не потраплять.

## 3. Секрети та змінні (Settings → Secrets and variables → Actions)
| Назва | Тип | Призначення |
|---|---|---|
| `ANTHROPIC_API_KEY` | secret | ключ Claude API або ключ університетського шлюзу LiteLLM з лімітом витрат |
| `OPENAI_API_KEY` | secret | (необов’язково) для агента Codex CLI |
| `CURINSYNC_PR_TOKEN` | secret | токен GitHub App або fine-grained PAT (Contents + Pull requests: write). Потрібен, щоб PR агента запускав `validate-program` |
| `ANTHROPIC_BASE_URL` / `OPENAI_BASE_URL` | variable | адреса корпоративного API-шлюзу |
| `CURINSYNC_MODEL` | variable | (необов’язково) модель агента |
| `CURINSYNC_PUBLISH_RELEASE` | variable | `false`, щоб не створювати GitHub Release з PDF |

Також: **Settings → Actions → General → Workflow permissions** — дозволити *Allow GitHub Actions to create and approve pull requests*.

## 4. Захист гілки `main` (Settings → Rules → Rulesets або Branches)
- *Require a pull request before merging*, мінімум 1 схвалення;
- *Require review from Code Owners*;
- *Require status checks to pass*: `validate`;
- *Do not allow bypassing* / заборонити force-push і видалення.

## 5. CODEOWNERS
Замінити в `.github/CODEOWNERS` логін `@wasilews2009` на GitHub-логіни відповідальних викладачів (поруч у коментарях —
укладачі з РПНД) або на команду `@steamhubpuet/vykladachi`; для кореневих файлів — `@steamhubpuet/garanty-op`.
У `program_passport.yaml` → `guarantor` вказати ПІБ і GitHub-логін(и) гаранта ОП (поле `github` може бути списком).

## 6. Перший запуск (етап 3–4)
**Actions → curriculum-sync → Run workflow** (можна задати `custom_focus`). Після злиття PR у `main`
`build-official-pdfs` збере PDF; їх видно в артефактах запуску та в розділі *Releases*.
