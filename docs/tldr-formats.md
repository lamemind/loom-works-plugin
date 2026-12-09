# Formule TLDR

Il TLDR occupa una di due sedi: la **riga 3** nei file di `reference/` e la **riga 4** nei file inbox di natura `nozioni`, dove la riga 3 contiene il marker `> **INBOX**:`. `build-index.sh` copia il TLDR nell'indice senza modificarlo e senza misurarne la lunghezza; un file di `reference/` senza riga 3 viene inserito nell'indice con il solo titolo.

```markdown
# Titolo                                   # reference/
                                           #
> **TLDR**: <ancora>                       # riga 3

# Titolo                                   # inbox, natura nozioni
                                           #
> **INBOX**: nozioni · indexed · …         # riga 3 — marker
> **TLDR**: <perimetro>                    # riga 4 — opzionale
```

**`inbox/` — perimetro.** Il TLDR di un file inbox risponde alla domanda «l'area che sto per toccare ha nozioni in un inbox?». Il TLDR è sintetico e in questa sede la cronaca è ammessa: il corpo del file deve sopravvivere alla task, e il TLDR traccia solo il confine del file. Il TLDR è opzionale: l'indicizzazione è determinata dal marker `indexed`, e un file `indexed` senza TLDR viene inserito nell'INDEX con il solo titolo.

- ✅ `cache prompt Anthropic per subagent · prefisso cachabile · misura dai transcript`
- ❌ `Nozioni emerse durante il lavoro sulla task.`

Il TLDR di un inbox viene scritto una sola volta, alla creazione del file (`inbox.sh new --tldr`), e **nessuno lo riscrive in seguito**, nemmeno i checkpoint che continuano ad aggiungere nozioni al file. Il TLDR resta valido perché descrive un **perimetro** e non un contenuto: il cerchio del lavoro della task, e non l'area di ciò che il file contiene in quel momento. Una riga che elencasse le voci presenti sarebbe vera solo nell'istante in cui viene scritta.
