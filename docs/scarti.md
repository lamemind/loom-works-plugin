# Registro degli scarti — interroga prima di risollevare

Lo **scarto motivato** di una segnalazione è una decisione e viene conservato nel registro degli scarti: `{docs_root}/scarti/`, un record immutabile per file. Uno scarto non è un doc né un task file: nessun altro canale lo carica nel contesto e il registro non ha un indice, quindi va interrogato.

**Interroga prima di risollevare.** Prima di riportare le segnalazioni a fine analisi o a fine implementazione, cerca nel registro i path che toccano e le parole che le nominano:

```bash
{PLUGIN_ROOT}/scripts/task/scarti.sh cerca <path|keyword|Tnn>
```

Exit `0` indica che esiste già un record: la segnalazione è stata scartata con un motivo, quindi **taci** invece di ridecidere. Exit `2` indica che non esiste alcun record: riporta la segnalazione. Un avviso su stderr segnala che il progetto conserva ancora scarti in `adr/`, cartella esclusa dalla ricerca: `scarti.sh migra` li sposta.

**Registra lo scarto.** Quando una segnalazione viene scartata, da te o dall'utente, registrala subito: uno scarto non registrato non è uno scarto ma un rinvio, e al giro successivo la stessa segnalazione si ripresenta e va decisa di nuovo:

```bash
{PLUGIN_ROOT}/scripts/task/scarti.sh scarta --slug <slug> --chi umano|agente|delega \
  --segnalazione "<cosa>" --ancora <path> --perche "<perché>" [--delega "<parole>"]
```

`--chi` non ha un valore di default: vale `umano` se la decisione è dell'utente, `agente` se è tua e `delega` se la prendi in base a una delega dell'utente; in quel caso `--delega` riporta alla lettera le parole dell'utente. Il comando esegue il commit da solo; `--no-commit` serve a chi esegue i commit in batch. Un record non va riscritto: uno scarto superato viene marcato con un nuovo record che lo cita in `--supera`.

`adr.sh`, nella stessa cartella, è il nome di prima del comando e inoltra le chiamate a `scarti.sh`: dove compaiono, «registro ADR» e `adr.sh cerca` indicano questo registro.

Campi, supersessione e sede sono descritti in `{PLUGIN_ROOT}/docs/scarti-format.md`.
