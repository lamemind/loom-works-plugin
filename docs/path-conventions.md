# Convenzioni di path nei sorgenti del plugin

La convenzione vale per `skills/`, `templates/` e i file di `docs/`, cioè per i sorgenti che un modello legge. **Non** vale per `scripts/`, che contiene bash vero: lì una variabile è una variabile.

## La base è la root del progetto

Un path scritto in un sorgente del plugin è **project-root-relative**, e la sua base non è mai la posizione del file che lo contiene: un `SKILL.md` viene letto dentro una sessione il cui `cwd` è la root del progetto, non la cartella della skill.

Di conseguenza il path di una risorsa **interna al plugin** non viene mai scritto in forma relativa, ma sempre come `${CLAUDE_PLUGIN_ROOT}/...`. Un path `docs/task-management.md` senza base esiste in due contesti e indica due posizioni diverse (la `docs/` del plugin e la docs-root di default di un progetto), quindi la sua risoluzione non fallisce: su ogni progetto che non ha personalizzato la docs-root, il path viene risolto in silenzio nella posizione sbagliata.

Nei testi che i sorgenti fanno scrivere in un progetto, come un task file, la base di un path è indicata dalla grafia. Il prefisso `🏠/` davanti a un path indica la project root, e solo quella, anche quando il path risale sopra la root: un file di un progetto fratello si scrive `🏠/../<fratello>/…`. Un path `./…` o `../…` senza marcatore ha invece come base la cartella del file che lo cita, come un link markdown, quindi un `../<fratello>/…` scritto con la root come base risulta rotto anche quando il file esiste. Nei sorgenti del plugin la base è già la root, quindi il marcatore non serve per leggerli.

## Due placeholder

- `{project_root}` — la root del progetto, dove occorre nominarla in modo esplicito.
- `{docs_root}` — la cartella doc del progetto (`docs` di default, `runtime` su loom-works). Il valore viene letto con `"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"`; è un fatto del singolo progetto, e non va presunto né riportato da un'altra sessione.

## `${...}` interpola, `{...}` è un buco da riempire

La forma `${...}` va usata **solo** dove il valore arriva già sostituito:

- `${CLAUDE_PLUGIN_ROOT}` — viene interpolato nei body delle skill;
- `${taskId}`, `${TASK_ID}`, `${N}` — appartengono alla narrazione interna della skill: sono valori già noti alla skill, ricevuti nell'invocazione o calcolati nel passo precedente.

La forma `{...}` va usata dove il valore è un **fatto di progetto** che qualcun altro deve risolvere: nella prosa, nei template d'esempio e nei blocchi di prompt destinati a un subagent.

**Il criterio di scelta non è estetico.** Una forma che sembra shell, scritta in un punto dove nessuno la interpola, **mente sulla propria natura**: chi la legge crede che sia già risolta, e nessun errore lo smentisce.

`${DOCS_ROOT}` è il caso storico: era l'erede testuale di `${user_config.doc_folder_name}`, che l'harness interpolava davvero. Quando la docs-root è stata spostata in `.claude/loom-works.json`, il nome è cambiato e la forma è rimasta. Sotto la stessa grafia il meccanismo si è invertito, dall'interpolazione eseguita dall'harness alla sostituzione eseguita dal modello, e la grafia è sopravvissuta al proprio referente senza che niente si rompesse.

## Nessuno strumento presidia questo perimetro

Nessuno script verifica i path dei sorgenti del plugin, e uno script che li verificasse non distinguerebbe un riferimento da un esempio didattico. I file `SKILL.md` contengono per loro natura path che **devono** restare inesistenti: righe di invocazione d'esempio, anti-esempi dentro la frase che li vieta e placeholder non interpolati. Questo perimetro va controllato con la lettura, e non può diventare un gate a zero.
