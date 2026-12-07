#!/usr/bin/env bash

# L'unico script che sa scrivere e contare gli scenari di triage.
# Usage:
#   triage.sh scenario --slug <slug> --uscita subito|task|ignora
#                      --chi umano|agente|delega --momento flusso|posteriori --skill <nome>
#                      [--delega <testo> [--directive <id> [--mechanical]]]
#                      [--progetto <id>] [--sessione <id>]
#                      [--ancora <path>]... [--no-commit]
#                      [--segnalazione <testo>] [--approfondimento <testo>]
#                      [--gravita bassa|media|alta --semplicita bassa|media|alta
#                       --bloccante 'no'|'sì, per <cosa blocca>']
#                      [< riga 1 = la segnalazione, riga 2 = l'approfondimento]
#   triage.sh conta    [--dal <YYYY-MM-DD[ HH:MM]>] [--sessione <id>]
#
# Stato e requisiti rinviati: factory · T12 §Custodia — un limite del triage si segnala lì, non si apre una task qui.
#
# Questa e' la v0 di una feature progettata in factory: cio' che non fa e' scritto
# nel custode col segnale che lo renderebbe dovuto. Chi urta un limite usando gli
# scenari non ricostruisce da se' cosa manca e non apre una task in questo repo:
# il piano di crescita sta in un posto solo, e la riga sopra dice quale. Sta
# nell'artefatto e non nella doc perche' la doc e' as-is e non ammette id di task,
# e non in un task file perche' clean-tasks lo purga.
#
# Uno SCENARIO e' la decisione presa su una segnalazione del report di fine skill:
# la segnalazione alla lettera, l'uscita (subito|task|ignora), chi l'ha presa.
# Formato del record, sede e regole: ${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md.
#
# Sede: {docs_root}/triage/, un file per record, il nome del file E' l'id
# (YYYY-MM-DD-HHMM-<slug>). Un file per record e non un file unico perche' chi
# scrive e' una sessione detached: un file condiviso entrerebbe intero nel commit
# della prima sessione che lo tocca, record altrui compresi.
#
# LA SEGNALAZIONE ARRIVA SU STDIN, riga 1; le righe dopo sono le parole di chi
# decide — l'umano, o la conversazione che decide su delega —, cioe'
# l'approfondimento. Un heredoc col delimitatore fra apici e' l'unico canale che
# porta un testo arbitrario intatto — fra virgolette doppie la shell eseguirebbe i
# backtick, fra apici singoli ogni apostrofo va spezzato a mano. Riga 1 e' scritta
# byte per byte nella riga 1 del record: e' la chiave con cui il transcript si
# accoppia allo scenario. `--segnalazione` e `--approfondimento` restano per chi
# chiama da uno script; con `--segnalazione` lo stdin non si legge affatto, e lo
# stesso campo passato sui due canali e' un rifiuto.
#
# APPROFONDIMENTO — le parole con cui chi decide accompagna l'uscita, alla lettera:
# il criterio con cui la sceglie, la forma dell'azione, il progetto dove
# eseguirla. Un'uscita copre forme diverse («task» e' una task nuova, una task in
# un altro progetto, un DLV aggiunto a una task che c'e' gia', l'umano che se ne
# occupa da se'), e senza quelle parole due scenari `task` della stessa sessione
# sono indistinguibili. Campo di header su UNA riga, dopo Data e prima di Ancore,
# scritto solo quando c'e': i lettori del record (l'awk di `conta`, i grep delle
# misure) cercano righe `- **Campo**:` su tutto il file, e un valore scritto dopo
# l'etichetta non puo' essere scambiato per un campo, una riga di un corpo libero
# si'. Rifiutato con --chi agente: lo scenario dell'agente nasce prima che una
# risposta esista.
#
# GRAVITA', SEMPLICITA' DEL RIMEDIO, BLOCCANTE — i valori della riga della
# tabella delle segnalazioni del report, copiati da chi scrive lo scenario. Sono
# il self-report dell'agente che ha prodotto la segnalazione, non una misura, e
# restano i suoi anche quando l'umano li contesta: la correzione dell'umano sta
# nell'approfondimento, e il confronto fra i valori dell'agente e le parole
# dell'umano misura quanto l'agente pesa le segnalazioni come l'umano. Tutti e tre o
# nessuno, perche' vengono dalla stessa riga; vocabolario chiuso, perche' chi
# decide un'uscita leggendo questi campi applica una regola a valori che si
# confrontano. Campi di header dopo Data e prima di Approfondimento. Un report
# senza tabella non ha valori da copiare: lo scenario nasce senza i tre campi.
#
# CONTRATTO ASIMMETRICO — l'agente non ignora: ignora con --chi agente e' un
# rifiuto, prima di ogni scrittura. Un ignora dell'agente e' una segnalazione non
# stampata, e l'agente riporta tutto.
#
# DELEGA — il terzo autore: la conversazione che decide una segnalazione su una
# delega che l'utente le ha dato nella sua chat. Non e' l'umano, che non ha letto
# la segnalazione, e non e' l'agente che decide da se': mescolarla a uno dei due
# falserebbe la raccolta che `Chi` separa. Tiene le regole dell'umano, uscita per
# uscita — tre uscite, approfondimento ammesso (le parole di chi decide su
# delega), ancore obbligatorie sull'ignora — e in piu' vuole le parole con cui
# l'utente ha dato la delega, alla lettera e su una riga (--delega): sono cio' che
# rende la decisione riconducibile all'umano che l'ha affidata, e uno scenario
# scritto senza non si completa dopo. Campo di header `Delega`, subito dopo `Chi`.
# --delega con un altro autore e' un rifiuto: il record non avrebbe dove scriverlo.
#
# DIRECTIVE — l'id della direttiva del triage su cui si fonda una decisione su
# delega: la delega permanente e' un record nella sede delle direttive, e la
# applica la session di un antenato (docs/escalation-format.md) o il comando di
# valutazione, signal_evaluation.py (docs/triage-format.md §Le direttive). L'id sta in un
# campo suo, e non dentro Delega, che resta una citazione intatta: con l'id si
# contano le decisioni prese con ciascuna direttiva, e uno scenario scritto senza
# non si completa dopo. Campo di header dopo Delega, solo con --chi delega. Lo
# script ne controlla la forma e non l'esistenza: la sede puo' mancare su chi
# rilegge, e chi riceve la firma l'ha gia' verificata.
#
# MECHANICAL — lo scenario lo scrive il comando di valutazione, e nessuno ha
# risposto: l'approfondimento e' un rifiuto, perche' citerebbe parole che nessuno
# ha detto. Il flag vuole --directive, i tre valori della tabella, che sono cio'
# che il trigger ha letto, e --momento flusso, perche' la session del report esegue
# l'uscita. Nel record non lascia un campo.
#
# IGNORA — «non si fa, e se torna parla»: scrive lo scenario, e una segnalazione
# che torna arriva di nuovo all'umano. Le ancore sono obbligatorie e stanno nel
# campo Ancore dello scenario: sono la chiave che accoppia la segnalazione che
# torna all'ignora di prima, e un record scritto senza non si completa dopo. La
# normalizzazione e' lw_norm_ancora di lib.sh. Le parole con cui l'umano lo
# accompagna («S5 ignora: gia' gestito in S4») sono un approfondimento.
#
# LO SCARTO NON ESISTE PIU'. Il triage aveva una quarta uscita, `scarto`, che
# scriveva il motivo in un registro perche' la segnalazione tacesse quando
# tornava. Uno scarto motivato e' una decisione, e le decisioni appartengono alle
# figure agentiche, non a loom-works: il registro e' stato eliminato, e
# `--uscita scarto` e' un rifiuto. Gli scenari gia' scritti con `Uscita: scarto` e
# col campo `Scarto` (o `ADR`, il suo nome di prima) restano su disco, perche' il
# file degli scenari e' append-only, e `conta` li conta ancora nelle righe
# `scarto.<chi>`: sono storico.
#
# NESSUN DEFAULT: nessun flag scrive un record per una segnalazione non decisa.
# Uno scenario e' sempre una risposta vera; il recupero delle segnalazioni senza
# risposta e' un'operazione a posteriori (--momento posteriori), non del flusso.
#
# APPEND-ONLY: un path che esiste gia' e' un rifiuto (exit 2). Una decisione che
# ne ribalta un'altra e' un record nuovo; i due si accoppiano per Sessione + riga 1.
#
# Exit code per sottocomando:
#   scenario 0 scenario scritto
#            1 input malformato, --uscita scarto, ignora con chi = agente,
#              ancora assente o inesistente, approfondimento con chi = agente o
#              su piu' righe, chi = delega senza --delega o --delega con un
#              altro autore, --directive con un altro autore o fuori forma,
#              --mechanical senza --directive o con un approfondimento,
#              gravita', semplicita' o bloccante fuori vocabolario
#              o passati non tutti e tre, progetto o sessione non risolvibili —
#              NESSUNA scrittura
#            2 scenario gia' esistente con lo stesso id — NESSUNA scrittura
#   conta    0 tabella stampata (anche a zero record: 0 e' un numero, non un verdetto)
#            1 errore d'uso
#
# Nelle famiglie di exit code del repo `2` e' sempre un VERDETTO e `1` un errore:
# chi chiama sa se riprovare con altri argomenti o con un altro slug.
#
# Env letto:
#   CLAUDE_CODE_SESSION_ID — fonte di Sessione (override: --sessione)
#   LOOM_TRIAGE_NOW        — epoch che sostituisce `now` (solo banco di test)

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../utils/lib.sh
source "${SCRIPT_DIR}/../utils/lib.sh"

ROOT="$(lw_find_project_root)"
DOCS_ROOT="$(lw_docs_root)"
TRIAGE_DIR="${ROOT}/${DOCS_ROOT}/triage"
TRIAGE_REL="${DOCS_ROOT}/triage"

# `die` di lib.sh esce sempre 1 e suona il TTS: qui l'exit code e' il contratto,
# e un errore d'uso non e' un evento da annunciare a voce.
fail() {
    local rc="$1"; shift
    echo "[triage] ERROR: $*" >&2
    exit "$rc"
}

cmd_scenario() {
    local slug="" uscita="" chi="" momento="" skill="" progetto="" sessione=""
    local segnalazione="" approfondimento="" delega="" no_commit=0
    local gravita="" semplicita="" bloccante="" directive="" mechanical=0
    local seg_flag=0 appro_flag=0 delega_flag=0 peso_flags=0 directive_flag=0
    local -a ancore=()

    while [[ $# -gt 0 ]]; do
        case "$1" in
            --slug)         slug="${2:-}"; shift 2 ;;
            --uscita)       uscita="${2:-}"; shift 2 ;;
            --chi)          chi="${2:-}"; shift 2 ;;
            --momento)      momento="${2:-}"; shift 2 ;;
            --skill)        skill="${2:-}"; shift 2 ;;
            --progetto)     progetto="${2:-}"; shift 2 ;;
            --sessione)     sessione="${2:-}"; shift 2 ;;
            --ancora)       ancore+=("${2:-}"); shift 2 ;;
            --segnalazione) segnalazione="${2:-}"; seg_flag=1; shift 2 ;;
            --approfondimento) approfondimento="${2:-}"; appro_flag=1; shift 2 ;;
            --delega)       delega="${2:-}"; delega_flag=1; shift 2 ;;
            --directive)    directive="${2:-}"; directive_flag=1; shift 2 ;;
            --mechanical)   mechanical=1; shift ;;
            --gravita)      gravita="${2:-}"; peso_flags=$((peso_flags | 1)); shift 2 ;;
            --semplicita)   semplicita="${2:-}"; peso_flags=$((peso_flags | 2)); shift 2 ;;
            --bloccante)    bloccante="${2:-}"; peso_flags=$((peso_flags | 4)); shift 2 ;;
            --no-commit)    no_commit=1; shift ;;
            *) fail 1 "argomento ignoto: $1" ;;
        esac
    done

    case "$uscita" in
        subito|task|ignora) ;;
        scarto) fail 1 "l'uscita scarto non esiste piu': il registro che conservava gli scarti e' stato eliminato, e una decisione motivata appartiene alle figure agentiche. Le uscite sono subito, task e ignora" ;;
        "") fail 1 "--uscita obbligatoria (subito|task|ignora) — senza default: una segnalazione non decisa non produce uno scenario" ;;
        *)  fail 1 "--uscita deve essere subito|task|ignora (ricevuto: '${uscita}')" ;;
    esac
    case "$chi" in
        umano|agente|delega) ;;
        "") fail 1 "--chi obbligatorio (umano|agente|delega) — senza default: separa il corpus dell'umano, il campione delle decisioni dell'agente e le decisioni dell'orchestrator su delega" ;;
        *)  fail 1 "--chi deve essere umano|agente|delega (ricevuto: '${chi}')" ;;
    esac
    if [[ "$uscita" == ignora && "$chi" == agente ]]; then
        fail 1 "l'agente non ignora: un ignora dell'agente e' una segnalazione non stampata — riportala e lascia la decisione all'umano"
    fi

    if [[ "$chi" == delega ]]; then
        [[ -n "${delega//[[:space:]]/}" ]] \
            || fail 1 "--chi delega vuole --delega <le parole con cui l'utente ha dato la delega, alla lettera> — sono cio' che riconduce la decisione all'umano, e uno scenario scritto senza non si completa dopo"
        [[ "$delega" == *$'\n'* ]] \
            && fail 1 "la delega sta su UNA riga: e' un campo di header — parole su piu' righe si uniscono con uno spazio"
    elif (( delega_flag )); then
        fail 1 "--delega vale solo con --chi delega: lo scenario di '${chi}' non ha dove scriverla"
    fi
    if (( directive_flag )); then
        [[ "$chi" == delega ]] \
            || fail 1 "--directive vale solo con --chi delega: lo scenario di '${chi}' non ha dove scriverla"
        [[ "$directive" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}-[a-z0-9]+(-[a-z0-9]+)*$ ]] \
            || fail 1 "--directive fuori forma: '${directive}' (atteso l'id di un record della sede, YYYY-MM-DD-HHMM-<slug>)"
    fi
    if (( mechanical )); then
        (( directive_flag )) \
            || fail 1 "--mechanical vuole --directive: la decisione e' di una direttiva, e lo scenario ne riporta l'id"
        (( peso_flags == 7 )) \
            || fail 1 "--mechanical vuole --gravita, --semplicita e --bloccante: sono i valori che il trigger della direttiva ha letto"
        [[ "$momento" == flusso ]] \
            || fail 1 "--mechanical vuole --momento flusso: la session del report esegue l'uscita"
    fi

    if (( peso_flags )); then
        (( peso_flags == 7 )) \
            || fail 1 "--gravita, --semplicita e --bloccante vanno passati tutti e tre o nessuno: sono i valori della stessa riga della tabella delle segnalazioni"
        case "$gravita" in
            bassa|media|alta) ;;
            *) fail 1 "--gravita deve essere bassa|media|alta (ricevuto: '${gravita}')" ;;
        esac
        case "$semplicita" in
            bassa|media|alta) ;;
            *) fail 1 "--semplicita deve essere bassa|media|alta (ricevuto: '${semplicita}')" ;;
        esac
        [[ "$bloccante" == *$'\n'* ]] \
            && fail 1 "il bloccante sta su UNA riga: e' un campo di header"
        [[ "$bloccante" == no || "$bloccante" =~ ^sì,\ per\ [^[:space:]] ]] \
            || fail 1 "--bloccante deve essere 'no' o 'sì, per <cosa blocca>' (ricevuto: '${bloccante}')"
    fi

    case "$momento" in
        flusso|posteriori) ;;
        "") fail 1 "--momento obbligatorio (flusso|posteriori) — senza default: nel flusso «subito» e' operativo, a posteriori e' solo un esito" ;;
        *)  fail 1 "--momento deve essere flusso|posteriori (ricevuto: '${momento}')" ;;
    esac
    [[ -n "$skill" ]] || fail 1 "--skill obbligatoria: il nome della skill del report"
    [[ "$skill" =~ ^[a-z0-9][a-z0-9-]*$ ]] \
        || fail 1 "skill fuori formato: '${skill}' (atteso [a-z0-9-])"
    [[ -n "$slug" ]] || fail 1 "--slug obbligatorio — lo slug lo da' chi scrive"
    [[ "$slug" =~ ^[a-z0-9][a-z0-9-]*$ ]] \
        || fail 1 "slug fuori formato: '${slug}' (atteso [a-z0-9-], iniziale alfanumerica)"

    if [[ -z "$progetto" ]]; then
        local cfg="${ROOT}/.claude/loom-works.json"
        [[ -f "$cfg" ]] && progetto="$(jq -r '.id // empty' "$cfg" 2>/dev/null)"
    fi
    [[ -n "$progetto" ]] \
        || fail 1 "progetto non risolvibile: nessun --progetto e nessun id in .claude/loom-works.json"
    [[ "$progetto" =~ ^[A-Za-z0-9._-]+$ ]] \
        || fail 1 "progetto fuori formato: '${progetto}'"
    [[ -n "$sessione" ]] || sessione="${CLAUDE_CODE_SESSION_ID:-}"
    [[ -n "$sessione" ]] \
        || fail 1 "sessione non risolvibile: nessun --sessione e CLAUDE_CODE_SESSION_ID assente — un valore di comodo renderebbe invisibile l'ambiente che non la porta"
    [[ "$sessione" =~ ^[A-Za-z0-9._:-]+$ ]] \
        || fail 1 "sessione fuori formato: '${sessione}'"

    # Grammatica di stdin fissa: riga 1 = la segnalazione, il resto = le parole
    # di chi decide, cioe' l'approfondimento. Si legge solo se --segnalazione
    # manca: con due canali per lo stesso campo non si saprebbe quale vince.
    if (( ! seg_flag )) && [[ ! -t 0 ]]; then
        local input
        input="$(cat)"
        if [[ "$input" == *$'\n'* ]]; then
            segnalazione="${input%%$'\n'*}"
            local resto="${input#*$'\n'}"
            if [[ -n "${resto//[[:space:]]/}" ]]; then
                (( appro_flag )) && fail 1 "approfondimento passato due volte: su stdin dopo la riga 1 e con --approfondimento"
                approfondimento="$resto"
                appro_flag=1
            fi
        else
            segnalazione="$input"
        fi
    fi
    [[ -n "$segnalazione" ]] \
        || fail 1 "segnalazione obbligatoria: riga 1 di stdin (heredoc fra apici) o --segnalazione"
    [[ "$segnalazione" == *$'\n'* ]] \
        && fail 1 "la segnalazione sta su UNA riga: e' la riga 1 del record, citata alla lettera"

    # trim delle righe vuote di testa e coda delle parole di chi decide: gli a-capo
    # di bordo li porta l'heredoc, non chi ha parlato
    while [[ "$approfondimento" == $'\n'* ]]; do approfondimento="${approfondimento#$'\n'}"; done
    while [[ "$approfondimento" == *$'\n' ]]; do approfondimento="${approfondimento%$'\n'}"; done

    # Le parole di chi decide — l'umano, o la conversazione che decide su delega —,
    # alla lettera e su una riga. Un valore accettato dove il record non lo scrive
    # si perderebbe in silenzio: con --chi agente non c'e' ancora nessuna risposta.
    if (( appro_flag )); then
        [[ -n "${approfondimento//[[:space:]]/}" ]] \
            || fail 1 "approfondimento vuoto: senza parole di chi decide il campo non si scrive — ometti --approfondimento"
        (( mechanical )) \
            && fail 1 "con --mechanical l'approfondimento non esiste: ha deciso un comando, e nessuno ha risposto"
        [[ "$chi" == agente ]] \
            && fail 1 "l'approfondimento porta le parole di chi risponde, l'umano o chi decide su delega: con --chi agente non c'e' ancora nessuna risposta da citare"
        [[ "$approfondimento" == *$'\n'* ]] \
            && fail 1 "l'approfondimento sta su UNA riga: e' un campo di header, e una riga in piu' potrebbe essere letta come un campo"
    fi

    # Ancore: obbligatorie sull'ignora, che le porta nel campo Ancore; rifiutate su
    # subito e task. Un valore accettato senza un campo dove metterlo si perderebbe
    # in silenzio.
    if [[ "$uscita" == ignora ]]; then
        [[ ${#ancore[@]} -gt 0 ]] \
            || fail 1 "l'ignora vuole almeno un --ancora: e' la chiave che accoppia la segnalazione che torna a questo scenario, e non si aggiunge dopo"
    elif [[ ${#ancore[@]} -gt 0 ]]; then
        fail 1 "--ancora vale solo con --uscita ignora: lo scenario di '${uscita}' non ha dove scriverla"
    fi

    # Le ancore si normalizzano QUI, prima di ogni scrittura, con la regola di
    # lib.sh.
    local -a ancore_norm=()
    local a norm rc
    for a in ${ancore[@]+"${ancore[@]}"}; do
        norm="$(lw_norm_ancora "$ROOT" "$a")"; rc=$?
        case "$rc" in
            0) ancore_norm+=("$norm") ;;
            2) fail 1 "ancora fuori dal project root (${ROOT}): ${a}" ;;
            *) fail 1 "ancora inesistente: ${a} — un path che non c'e' non e' un'ancora" ;;
        esac
    done
    # Join a mano e non con IFS + ${arr[*]}: un separatore di campo globale
    # riscriverebbe anche un path che contiene una virgola.
    local campo_ancore="" x
    for x in ${ancore_norm[@]+"${ancore_norm[@]}"}; do campo_ancore+="${campo_ancore:+, }${x}"; done

    local now="${LOOM_TRIAGE_NOW:-$(date +%s)}"
    local rec_id rec_data rec_file rec_rel
    rec_id="$(date -d "@${now}" '+%Y-%m-%d-%H%M' 2>/dev/null)" \
        || fail 1 "data non derivabile da LOOM_TRIAGE_NOW='${now}'"
    rec_id="${rec_id}-${slug}"
    rec_data="$(date -d "@${now}" '+%Y-%m-%d %H:%M')"
    rec_file="${TRIAGE_DIR}/${rec_id}.md"
    rec_rel="${TRIAGE_REL}/${rec_id}.md"

    [[ -e "$rec_file" ]] \
        && fail 2 "scenario gia' esistente: ${rec_rel} — uno scenario non si riscrive, scegli un altro slug"
    if ! mkdir -p "$TRIAGE_DIR" || ! {
        printf '# %s\n\n' "$segnalazione"
        printf -- '- **Uscita**: %s\n' "$uscita"
        printf -- '- **Chi**: %s\n' "$chi"
        # Solo con l'autore delega, subito dopo Chi: e' cio' che qualifica chi
        # ha deciso. Senza, il record e' identico a quello di prima del campo.
        [[ "$chi" == delega ]] && printf -- '- **Delega**: %s\n' "$delega"
        (( directive_flag )) && printf -- '- **Directive**: %s\n' "$directive"
        printf -- '- **Momento**: %s\n' "$momento"
        printf -- '- **Skill**: %s\n' "$skill"
        printf -- '- **Progetto**: %s\n' "$progetto"
        printf -- '- **Sessione**: %s\n' "$sessione"
        printf -- '- **Data**: %s\n' "$rec_data"
        if (( peso_flags )); then
            printf -- '- **Gravità**: %s\n' "$gravita"
            printf -- '- **Semplicità del rimedio**: %s\n' "$semplicita"
            printf -- '- **Bloccante**: %s\n' "$bloccante"
        fi
        # Solo quando c'e': senza, il record e' identico a quello di prima del
        # campo, e Ancore resta l'ultimo campo.
        (( appro_flag )) && printf -- '- **Approfondimento**: %s\n' "$approfondimento"
        [[ "$uscita" == ignora ]] && printf -- '- **Ancore**: %s\n' "$campo_ancore"
        true
    } > "$rec_file"; then
        # L'immutabilita' riguarda un record consegnato, non quello che questa
        # stessa invocazione non ha finito di scrivere.
        rm -f -- "$rec_file"
        fail 1 "scrittura fallita: ${rec_rel}"
    fi

    echo "-> scenario scritto: ${rec_rel}"

    # Da se', con pathspec e senza push: il chiamante tipico e' il modello in chat,
    # in una sessione detached — uno scenario non committato puo' ancora sparire.
    # Chi batcha passa --no-commit e committa il path stampato sopra.
    if (( no_commit )); then
        echo "   (--no-commit: il file resta da committare)"
        return 0
    fi
    local msg_seg="$segnalazione"
    [[ ${#msg_seg} -gt 60 ]] && msg_seg="${msg_seg:0:57}..."
    lw_git_add_n_commit "triage: ${uscita} — ${msg_seg}" "$rec_rel" >/dev/null
    case $? in
        0) echo "   committato: ${rec_rel}" ;;
        2) echo "   (nessuna modifica da committare)" ;;
        *) echo "[triage] WARNING: commit fallito, il file resta sul disco: ${rec_rel}" >&2 ;;
    esac
    return 0
}

# Le misure del custode sono conteggi per campo e per data. Una tabella a tab,
# una riga per chiave, sempre le stesse righe anche a zero: chi misura legge una
# cella con `awk -F'\t' '$1=="ignora.agente"{print $2}'` senza sapere in anticipo
# quali combinazioni esistono. Con --dal si aggiunge la colonna dei record da
# quella data in poi — il conteggio «dall'ultima iterazione».
#
# La riga `approfondimento` conta gli scenari dell'umano che portano il campo,
# cioe' le risposte in cui l'umano ha detto il proprio criterio.
#
# LE RIGHE `scarto.<chi>` CONTANO LO STORICO. L'uscita scarto non si scrive piu'
# (vedi l'header), ma gli scenari scritti prima con `Uscita: scarto` restano su
# disco, validi: tolta dalla lista dei valori ammessi, l'uscita li farebbe
# passare per malformati, e tolte le righe chi legge una cella per nome non le
# troverebbe piu'. Le parole dell'umano su quegli scarti stavano nel perché del
# record dello scarto, quindi non entrano nella riga `approfondimento`.
#
# L'autore delega ha righe sue — `delega`, le quattro `<uscita>.delega`,
# `approfondimento.delega` — e non entra in nessuna riga di prima: le parole
# di chi decide su delega non sono il criterio dell'umano, e chi legge una cella per nome deve
# trovarle col significato che avevano. Un record `delega` e' valido solo col
# campo Delega, e un campo Delega o Directive su un altro autore, o un Directive
# che non ha la forma di un id, lo rende
# malformato: e' la stessa regola con cui lo scenario si scrive. La riga
# `directive` conta gli scenari su delega decisi con una direttiva.
#
# Gravita', Semplicita' del rimedio e Bloccante non hanno righe: li legge chi
# decide un'uscita, non chi conta. Valgono pero' nel filtro di validita' con la
# regola della scrittura — tutti e tre o nessuno, ognuno nel suo vocabolario —,
# altrimenti un record scritto a mano con un valore fuori dominio passerebbe per
# buono.
#
# OGNI SCENARIO CADE IN UNA RIGA: un record valido entra in `scenari`, nella
# riga del suo autore e in quella della sua coppia, e se porta l'approfondimento
# anche nella riga d'approfondimento del suo autore. Un record che non avrebbe
# dove contare un suo campo e' malformato, e non sparisce in silenzio: con
# `Chi: agente` l'Approfondimento viola il contratto — lo scenario dell'agente
# nasce prima che una risposta esista — e nessuna riga lo conterebbe.
cmd_conta() {
    local dal="" sessione=""

    while [[ $# -gt 0 ]]; do
        case "$1" in
            --dal)      dal="${2:-}"; shift 2 ;;
            --sessione) sessione="${2:-}"; shift 2 ;;
            *) fail 1 "argomento ignoto: $1" ;;
        esac
    done
    if [[ -n "$dal" ]]; then
        [[ "$dal" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}(\ [0-9]{2}:[0-9]{2})?$ ]] \
            || fail 1 "--dal fuori formato: '${dal}' (atteso YYYY-MM-DD o 'YYYY-MM-DD HH:MM')"
    fi

    local -a records=()
    local f
    if [[ -d "$TRIAGE_DIR" ]]; then
        while IFS= read -r f; do records+=("$f"); done \
            < <(find "$TRIAGE_DIR" -maxdepth 1 -type f -name '*.md' | sort)
    fi

    # Il campo Data e' `YYYY-MM-DD HH:MM`: il confronto lessicografico con --dal
    # e' anche cronologico, e un --dal di soli giorni precede ogni ora di quel giorno.
    awk -v dal="$dal" -v sessione="$sessione" '
        function campo(riga,   v) { v = riga; sub(/^- \*\*[^*]+\*\*:[ \t]*/, "", v); return v }
        function chiudi() {
            if (!aperto) return
            aperto = 0
            if (sessione != "" && ses != sessione) return
            # Le chiavi sono chiuse qui E nella split di END: un valore nuovo
            # aggiunto solo alla split finirebbe fra i malformati.
            ok = (usc ~ /^(subito|task|scarto|ignora)$/ && chi ~ /^(umano|agente|delega)$/ &&
                  mom ~ /^(flusso|posteriori)$/ && dat ~ /^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}$/ &&
                  (chi == "delega") == del && !(chi != "delega" && dir) && !(chi == "agente" && app) &&
                  (!dir || drv ~ /^[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}-[a-z0-9]+(-[a-z0-9]+)*$/) &&
                  (hgra + hsem + hblo == 0 ||
                   (hgra + hsem + hblo == 3 && gra ~ /^(bassa|media|alta)$/ && sem ~ /^(bassa|media|alta)$/ &&
                    (blo == "no" || blo ~ /^sì, per [^ \t]/))))
            conta("tot", ok, usc, chi, mom, dat, app, dir)
            if (dal != "" && dat >= dal) conta("dal", ok, usc, chi, mom, dat, app, dir)
        }
        function conta(k, ok, usc, chi, mom, dat, app, dir) {
            if (!ok) { n[k, "malformati"]++; return }
            n[k, "scenari"]++; n[k, chi]++; n[k, usc "." chi]++; n[k, mom]++
            if (app && chi == "umano")  n[k, "approfondimento"]++
            if (app && chi == "delega") n[k, "approfondimento.delega"]++
            if (dir) n[k, "directive"]++
            if (primo[k] == "" || dat < primo[k]) primo[k] = dat
            if (dat > ultimo[k]) ultimo[k] = dat
        }
        FNR == 1 { chiudi(); aperto = 1; usc = chi = mom = dat = ses = gra = sem = blo = drv = ""; app = del = dir = hgra = hsem = hblo = 0 }
        /^- \*\*Uscita\*\*:/   { usc = campo($0) }
        /^- \*\*Chi\*\*:/      { chi = campo($0) }
        /^- \*\*Momento\*\*:/  { mom = campo($0) }
        /^- \*\*Data\*\*:/     { dat = campo($0) }
        /^- \*\*Sessione\*\*:/ { ses = campo($0) }
        /^- \*\*Approfondimento\*\*:/ { app = 1 }
        /^- \*\*Delega\*\*:/   { del = (campo($0) != "") }
        /^- \*\*Directive\*\*:/ { drv = campo($0); dir = 1 }
        /^- \*\*Gravità\*\*:/  { gra = campo($0); hgra = 1 }
        /^- \*\*Semplicità del rimedio\*\*:/ { sem = campo($0); hsem = 1 }
        /^- \*\*Bloccante\*\*:/ { blo = campo($0); hblo = 1 }
        END {
            chiudi()
            # Il numero di righe lo da split: una chiave aggiunta alla lista
            # entra nella tabella senza toccare il ciclo.
            nchiavi = split("scenari umano agente delega subito.umano subito.agente subito.delega task.umano task.agente task.delega scarto.umano scarto.agente scarto.delega ignora.umano ignora.agente ignora.delega flusso posteriori approfondimento approfondimento.delega directive malformati", chiavi, " ")
            printf "chiave\ttotale"; if (dal != "") printf "\tdal %s", dal; printf "\n"
            for (i = 1; i <= nchiavi; i++) {
                c = chiavi[i]
                printf "%s\t%d", c, n["tot", c]; if (dal != "") printf "\t%d", n["dal", c]; printf "\n"
            }
            printf "primo\t%s", (primo["tot"] == "" ? "-" : primo["tot"])
            if (dal != "") printf "\t%s", (primo["dal"] == "" ? "-" : primo["dal"]); printf "\n"
            printf "ultimo\t%s", (ultimo["tot"] == "" ? "-" : ultimo["tot"])
            if (dal != "") printf "\t%s", (ultimo["dal"] == "" ? "-" : ultimo["dal"]); printf "\n"
        }
    ' ${records[@]+"${records[@]}"} < /dev/null
    return 0
}

[[ $# -gt 0 ]] || fail 1 "sottocomando richiesto: scenario | conta"
SUB="$1"; shift
case "$SUB" in
    scenario) cmd_scenario "$@" ;;
    conta)    cmd_conta "$@" ;;
    *) fail 1 "sottocomando ignoto: ${SUB} (attesi: scenario, conta)" ;;
esac
