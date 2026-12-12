---
name: pull-repos
description: Aggiorna dal remote il cappello e i submodule (registro: .gitmodules, nessuna lista a mano). Non è presidiata.
allowed-tools: Bash(*), Read, Write, Edit, Glob, Grep
model: sonnet
---

Scarichi il lavoro altrui nel cappello e nei submodule, senza rivolgere nessuna domanda all'utente.

## 1. Pull — il registro è `.gitmodules`

```bash
git pull --ff-only 2>&1 || echo "RED FLAG: pull non fast-forward sul cappello"
git config -f .gitmodules --get-regexp path | awk '{print $2}'
```

Esegui il comando seguente per ogni submodule elencato (nessuna lista viene scritta a mano, perché un registro parallelo diverge al primo add):

```bash
git -C <submodule> pull --ff-only 2>&1 || echo "RED FLAG: <submodule>"
```

## 2. Report

Nel report elenchi i repo su cui hai eseguito il pull e quelli che hanno prodotto una red flag.
