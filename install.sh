#!/usr/bin/env bash
# CurInSync: встановлення / оновлення інструментів у репозиторії освітньої програми.
#
#   ./install.sh ../op-F3-cs_robotics_3d [--with-examples]
#
# Копіює workflows, шаблон PDF і скрипти CurInSync; додає розділ про агента в CLAUDE.md
# (лише якщо його там немає) та службові рядки в .gitignore. Наявні дані ОП
# (паспорт, матриця, силабуси) і scripts/check_matrix.py НЕ змінюються.
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?Вкажіть шлях до репозиторію ОП}"
WITH_EXAMPLES=0; [[ "${2:-}" == "--with-examples" ]] && WITH_EXAMPLES=1
DEST="$(cd "$DEST" && pwd)"
[[ -f "$DEST/program_passport.yaml" ]] || { echo "У $DEST немає program_passport.yaml — це не репозиторій ОП" >&2; exit 1; }

copy() { mkdir -p "$(dirname "$DEST/$2")"; cp "$SRC/kit/$1" "$DEST/$2"; echo "  + $2"; }

echo "Встановлення CurInSync у $DEST"
for f in curriculum-sync.yml validate-program.yml build-official-pdfs.yml; do copy ".github/workflows/$f" ".github/workflows/$f"; done
copy .github/prompts/curriculum-sync.md .github/prompts/curriculum-sync.md
[[ -f "$DEST/.github/pull_request_template.md" ]] || copy .github/pull_request_template.md .github/pull_request_template.md
copy templates/puet_rpnd_template.typ templates/puet_rpnd_template.typ
for f in curinsync_common.py check_structure.py render_pdf_source.py build_pdf.sh run_lab_tests.py build_report.py; do
  copy "scripts/$f" "scripts/$f"; chmod +x "$DEST/scripts/$f"
done
[[ -f "$DEST/.mcp.json" ]] || copy .mcp.json .mcp.json
[[ -f "$DEST/AGENTS.md" ]] || copy AGENTS.md AGENTS.md

if ! grep -q "CurInSync: сценарії агента" "$DEST/CLAUDE.md" 2>/dev/null; then
  { echo; cat "$SRC/kit/CLAUDE.curinsync.md"; } >> "$DEST/CLAUDE.md"; echo "  + CLAUDE.md (додано розділ CurInSync)"
fi
touch "$DEST/.gitignore"
while IFS= read -r line; do
  [[ -z "$line" || "$line" == \#* ]] && continue
  grep -qxF "$line" "$DEST/.gitignore" || { echo "$line" >> "$DEST/.gitignore"; echo "  + .gitignore: $line"; }
done < "$SRC/kit/gitignore.curinsync"

if [[ $WITH_EXAMPLES -eq 1 ]]; then
  for ex in "$SRC"/examples/*/; do
    id="$(basename "$ex")"                       # ok-09
    target="$(ls -d "$DEST"/courses/*/"$id"-*/ 2>/dev/null | head -1 || true)"
    [[ -n "$target" ]] || { echo "  ! немає каталогу для $id"; continue; }
    (cd "$ex" && find . -type f) | while IFS= read -r f; do
      [[ -e "$target/$f" ]] && continue
      mkdir -p "$(dirname "$target/$f")"; cp "$ex/$f" "$target/$f"
    done
    echo "  + приклади лабораторних → ${target#$DEST/}"
  done
fi
echo "Готово. Перевірте: python scripts/check_matrix.py && python scripts/check_structure.py --base-ref HEAD"
