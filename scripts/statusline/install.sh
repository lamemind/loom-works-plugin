#!/bin/bash
# Riallinea il widget 📌 della task nella statusLine globale di Claude Code e ne
# verifica il funzionamento.
#
# Usage: install.sh
# Env:   HOME, da cui resolve-target.sh legge ~/.claude/settings*.json
#
# Il blocco installato fra i marker viene confrontato con task-widget.block.sh e,
# se differisce, sostituito sul posto, con la variabile JSON dello script ospite.
# Un widget assente non viene inserito: il punto di inserimento e la variabile di
# output dipendono dallo script ospite, e li sceglie chi lo legge (skill init).
#
# Stdout:
#   STATUSLINE=nessuna       nessuno script di statusLine (assente o comando inline)
#   STATUSLINE=assente       lo script esiste e non contiene il widget
#   STATUSLINE=allineato     il blocco installato è uguale a quello del plugin
#   STATUSLINE=riallineato   il blocco installato è stato sostituito
#   TARGET=<path>            lo script, quando esiste
#   CHECK|<caso>|ok|FAIL     con il widget installato: slug, id, senza-task
# Exit: 0 · 1 begin marker senza end marker, oppure una riga CHECK in FAIL
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BLOCK_FILE="${HERE}/task-widget.block.sh"
BEGIN='# >>> loom-works:task-widget >>>'
END='# <<< loom-works:task-widget <<<'

if ! TARGET="$("${HERE}/resolve-target.sh" 2>/dev/null)"; then
    echo "STATUSLINE=nessuna"
    exit 0
fi

if ! grep -qF "$BEGIN" "$TARGET"; then
    echo "STATUSLINE=assente"
    echo "TARGET=${TARGET}"
    exit 0
fi
if ! grep -qF "$END" "$TARGET"; then
    echo "install: begin marker senza end marker in ${TARGET}, il file resta com'è" >&2
    exit 1
fi

installed="$(awk -v b="$BEGIN" -v e="$END" 'index($0, b) { on = 1 } on { print } on && index($0, e) { exit }' "$TARGET")"
# Lo script ospite può leggere il JSON in una variabile diversa da `data`, e la
# patch iniziale l'ha sostituita nel blocco: il riallineamento la conserva.
json_var="$(sed -n "s/^LW_proj=\$(printf '%s' \"\\\$\([A-Za-z_][A-Za-z0-9_]*\)\".*/\1/p" <<<"$installed" | head -1)"
canonical="$(sed "s/\"\\\$data\"/\"\\\$${json_var:-data}\"/" "$BLOCK_FILE")"

if [[ "$installed" == "$canonical" ]]; then
    echo "STATUSLINE=allineato"
else
    tmp="$(mktemp)"
    printf '%s\n' "$canonical" > "$tmp.block"
    awk -v b="$BEGIN" -v e="$END" -v f="$tmp.block" '
        index($0, b) { while ((getline line < f) > 0) print line; skip = 1; next }
        skip && index($0, e) { skip = 0; next }
        skip { next }
        { print }
    ' "$TARGET" > "$tmp"
    # cat e non mv: lo script ospite conserva permessi e proprietario.
    cat "$tmp" > "$TARGET"
    rm -f "$tmp" "$tmp.block"
    echo "STATUSLINE=riallineato"
fi
echo "TARGET=${TARGET}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "${work}/tasks"
echo x > "${work}/tasks/T99-smoke.md"
json='{"model":{"display_name":"X"},"workspace":{"project_dir":"'"$work"'"},"context_window":{"context_window_size":200000,"used_percentage":10}}'
failed=0
check() {  # <caso> <atteso: testo dopo 📌, oppure - per nessun 📌> <comando…>
    local name="$1" want="$2" got
    shift 2
    # Il widget chiude il colore con una sequenza ANSI attaccata al nome.
    got="$("$@" bash "$TARGET" <<<"$json" 2>/dev/null | sed $'s/\x1b\\[[0-9;]*m//g' | grep -o '📌 [^ ]*' | head -1)"
    if { [[ "$want" == - && -z "$got" ]]; } || [[ "$got" == "📌 ${want}" ]]; then
        echo "CHECK|${name}|ok"
    else
        echo "CHECK|${name}|FAIL (atteso ${want}, avuto ${got:-niente})"
        failed=1
    fi
}
check slug T99-smoke env LOOM_TASK=T99
check id T42 env LOOM_TASK=T42
check senza-task - env -u LOOM_TASK
exit "$failed"
