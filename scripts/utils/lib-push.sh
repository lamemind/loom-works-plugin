#!/bin/bash

# Usage: sourcato da lib.sh — chi sourca lib.sh ha anche queste funzioni.

# git pubblica un commit insieme ai suoi antenati, quindi il push di una skill
# pubblica anche i commit locali che altre session hanno lasciato sul branch. Il
# push non viene rifiutato: alcuni script committano senza push (la prune delle
# task chiuse, triage.sh, bump-gitlink.sh), e un loro commit fermerebbe ogni push
# successivo del progetto. Quando i commit pubblicati sono più di uno vengono
# elencati, perché chi ha chiesto il push si aspetta di pubblicare il proprio.
#
# L'elenco contiene i commit che i ref di origin raggiungono dopo il push e non
# raggiungevano prima: non dipende dal nome del branch, che senza argomento decide
# la configurazione di git, e comprende un commit arrivato a push già avviato.
#
# Senza `origin` non fallisce: avvisa su stderr ed esce 0, così la skill chiamante
# prosegue invece di rompersi a metà. Il warning NON è cosmetico — è l'unica
# differenza percepibile fra "pushato" e "resta locale". Un no-op muto lascerebbe
# credere che il lavoro sia remoto, e ogni skill task-level chiude con un push.
lw_git_push() {  # [<branch>]
    if ! lw_has_remote; then
        echo "WARNING: nessun remote 'origin' — commit locali, niente push." >&2
        return 0
    fi
    local branch="${1:-}" root
    local -a before=() published=()
    root="$(lw_find_project_root)"
    mapfile -t before < <(git -C "$root" for-each-ref --format='^%(objectname)' refs/remotes/origin)
    if [[ -n "$branch" ]]; then
        git -C "$root" push origin "$branch" || return
    else
        git -C "$root" push || return
    fi
    mapfile -t published < <(git -C "$root" log --reverse --format='%h %<(100,trunc)%s' \
        --remotes=origin "${before[@]}" | sed 's/ *$//')
    if [[ ${#published[@]} -gt 1 ]]; then
        echo "-> il push ha pubblicato ${#published[@]} commit, alcuni possono essere di altre session:"
        printf '   %s\n' "${published[@]}"
    fi
    return 0
}
