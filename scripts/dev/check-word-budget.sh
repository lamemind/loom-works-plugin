#!/usr/bin/env bash
# Conta le parole delle skill e dei testi iniettati del plugin e le confronta con
# scripts/dev/word-budget.tsv: un testo oltre il suo tetto ferma il rilascio, un
# testo cresciuto rispetto all'ultimo rilascio produce un avviso.
#
# Una skill viene letta per intero a ogni invocazione e un testo iniettato a ogni
# session: la lunghezza e' un costo che si paga a ogni uso, e cresce una frase
# alla volta senza che nessun commit la renda visibile. Il gate gira nel rilascio
# e non a ogni commit, perche' durante una riscrittura un testo puo' crescere
# prima di essere ridotto.
#
# Uso interno pre-publish (publish-plugin.sh, passo 1 e passo 2):
#   ./scripts/dev/check-word-budget.sh            # misura e confronta
#   ./scripts/dev/check-word-budget.sh --update   # scrive i conteggi correnti come
#                                                 # parole dell'ultimo rilascio
#
# Il file ha una riga per testo: `<path dal plugin>\t<parole all'ultimo rilascio>\t<tetto>`,
# con `-` al posto del tetto per un testo che non ne ha. Le righe che cominciano
# con `#` sono commenti. Una skill di skills/ assente dal file produce un avviso,
# un testo elencato e assente dal disco ferma il rilascio: il file va riallineato
# quando una skill viene aggiunta o rimossa.
#
# Le parole sono quelle di `LC_ALL=C wc -w`: sequenze di byte separate da spazi
# ASCII. Con una locale UTF-8 wc salta i token fatti di soli simboli, come un'emoji,
# e il conto dipende dalla versione di coreutils e dalla macchina; in Git Bash la
# locale e' spesso vuota. Il conto in C e' uguale su ogni piattaforma e supera di
# poche unita' quello in UTF-8.
#
# Exit: 0 = nessun tetto superato · 1 = almeno un tetto superato o un testo assente · 2 = errore d'uso.

set -u

UPDATE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --update) UPDATE=1; shift ;;
    *) echo "arg sconosciuto: $1" >&2; exit 2 ;;
  esac
done

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BUDGET="$ROOT/scripts/dev/word-budget.tsv"
[ -f "$BUDGET" ] || { echo "file dei tetti non trovato: $BUDGET" >&2; exit 2; }

count_words() { LC_ALL=C wc -w < "$1" | tr -d ' '; }

if [ "$UPDATE" -eq 1 ]; then
  tmp="$(mktemp)"
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      ''|'#'*) printf '%s\n' "$line" ;;
      *)
        IFS=$'\t' read -r path _ cap <<< "$line"
        [ -f "$ROOT/$path" ] || { rm -f "$tmp"; echo "testo elencato assente: $path" >&2; exit 1; }
        printf '%s\t%s\t%s\n' "$path" "$(count_words "$ROOT/$path")" "${cap:--}"
        ;;
    esac
  done < "$BUDGET" > "$tmp"
  mv "$tmp" "$BUDGET"
  echo "parole dell'ultimo rilascio aggiornate in scripts/dev/word-budget.tsv"
  exit 0
fi

fail=0
grew=0
declare -A listed=()
printf '%-40s %8s %8s %8s  %s\n' "TESTO" "PAROLE" "RILASCIO" "TETTO" "ESITO"
while IFS=$'\t' read -r path base cap || [ -n "$path" ]; do
  case "$path" in ''|'#'*) continue ;; esac
  listed["$path"]=1
  if [ ! -f "$ROOT/$path" ]; then
    printf '%-40s %8s %8s %8s  %s\n' "$path" "-" "$base" "${cap:--}" "ASSENTE"
    fail=1
    continue
  fi
  n="$(count_words "$ROOT/$path")"
  status="OK"
  if [ "${cap:--}" != "-" ] && [ "$n" -gt "$cap" ]; then
    status="OLTRE IL TETTO"
    fail=1
  elif [ "$n" -gt "$base" ]; then
    status="CRESCIUTO di $((n - base))"
    grew=1
  fi
  printf '%-40s %8s %8s %8s  %s\n' "$path" "$n" "$base" "${cap:--}" "$status"
done < "$BUDGET"

for skill in "$ROOT"/skills/*/SKILL.md; do
  path="${skill#"$ROOT"/}"
  [ -n "${listed["$path"]:-}" ] && continue
  printf '%-40s %8s %8s %8s  %s\n' "$path" "$(count_words "$skill")" "-" "-" "NON ELENCATA"
  grew=1
done

echo
if [ "$fail" -eq 1 ]; then
  echo "FAIL: almeno un testo supera il suo tetto o manca dal disco. Riduci il testo, o riallinea scripts/dev/word-budget.tsv a una skill aggiunta o rimossa."
elif [ "$grew" -eq 1 ]; then
  echo "OK con avvisi: nessun tetto superato, ma almeno un testo e' cresciuto dall'ultimo rilascio o non e' elencato."
else
  echo "OK: nessun tetto superato e nessun testo cresciuto dall'ultimo rilascio."
fi
exit "$fail"
