#!/usr/bin/env bash

# Il nome di prima di scarti.sh: inoltra argomenti, stdin ed exit
# Usage: come scarti.sh, con gli stessi sottocomandi
#
# Il comando vero e' scarti.sh, nella stessa cartella; questo file
# resta perche' l'orchestrator (checkpoint-perimeter) chiama `adr.sh cerca` per nome e
# l'orchestrator non si modifica. Senza questo file l'orchestrator non troverebbe il comando,
# leggerebbe un exit diverso da 0 come «nessuno scarto» e riporterebbe
# segnalazioni gia' scartate, senza un errore visibile.
#
# `exec` e non una chiamata: il processo diventa scarti.sh, e exit code, stdin e
# stdout sono i suoi senza una riga di codice qui che possa alterarli.

exec "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scarti.sh" "$@"
