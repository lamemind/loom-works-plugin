// La marcatura `{{breve|lunga}}` è quella che il plugin cc-stretch disegna come link
// apribile sul posto. Il tokenizzatore sotto segue le regole del parser di cc-stretch
// (`hooks/parse.ts`): span di codice e fence sono testo opaco anche su più righe, `{{`
// apre uno stretch ovunque tranne in una forma breve, il primo `|` chiude la forma
// breve, `}}` chiude lo stretch corrente. Se le due letture divergono, un ID riscritto
// in una zona che cc-stretch considera codice compare come marcatura grezza.

export type TaskRow = { title: string; pri: string; prog: string }
export type TaskTable = ReadonlyMap<string, TaskRow>

const TASK_ID = /^T\d+$/
const ID_AT = /T\d+/y
const BLOCKS_BEFORE = /[\p{L}\p{N}·/{-]/u
const BLOCKS_AFTER = /[\p{L}\p{N}-]/u
const INERT_LINE = /^[ \t]*[|#]/

/** Le righe della tabella Tasks Overview di un tasks.md, per id: da `## Tasks Overview` al titolo `## ` successivo. */
export function parseTasksTable(markdown: string): TaskTable {
  const rows = new Map<string, TaskRow>()
  let isInOverview = false
  for (const line of markdown.split(/\r?\n/)) {
    if (line.startsWith('## ')) {
      isInOverview = line.startsWith('## Tasks Overview')
      continue
    }
    if (!isInOverview || !line.trimStart().startsWith('|')) continue
    const cells = line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|')
    const [id = '', pri = '', prog = ''] = cells.slice(0, 3).map(cell => cell.trim())
    if (!TASK_ID.test(id) || rows.has(id)) continue
    rows.set(id, { pri, prog, title: cells.slice(3).join('|').trim() })
  }

  return rows
}

/**
 * Il testo con ogni ID di task presente in `tasks` riscritto come `{{T264|T264, «titolo» (Pri Prog)}}`.
 * Restano intatti gli ID in span e blocchi di codice, in righe di tabella e titoli, nelle forme
 * brevi di uno stretch, e quelli attaccati a un'altra parola (`T264-slug.md`, `factory·T41`).
 */
export function stretchIds(text: string, tasks: TaskTable): string {
  if (tasks.size === 0) return text
  let out = ''
  // Uno per stretch aperto: true finché la sua forma breve non è chiusa da `|`.
  const frames: boolean[] = []
  let isLineInert = false
  let i = 0
  while (i < text.length) {
    const isInShort = frames.at(-1) === true
    if (i === 0 || text[i - 1] === '\n') {
      isLineInert = INERT_LINE.test(lineFrom(text, i))
      const stop = fenceEnd(text, i, frames.at(-1) === false)
      if (stop !== undefined) {
        out += text.slice(i, stop)
        i = stop
        isLineInert = false
        continue
      }
    }

    if (text[i] === '`') {
      const stop = codeSpanEnd(text, i)
      out += text.slice(i, stop)
      i = stop
      continue
    }
    if (text.startsWith('{{', i) && !isInShort) {
      frames.push(true)
      out += '{{'
      i += 2
      continue
    }
    if (isInShort && text[i] === '|') {
      frames[frames.length - 1] = false
      out += '|'
      i += 1
      continue
    }
    if (frames.length > 0 && text.startsWith('}}', i)) {
      frames.pop()
      out += '}}'
      i += 2
      continue
    }

    const id = isInShort || isLineInert ? undefined : idAt(text, i)
    const task = id === undefined ? undefined : tasks.get(id)
    if (id !== undefined && task !== undefined) {
      out += `{{${id}|${longForm(id, task)}}}`
      i += id.length
      continue
    }
    out += text[i]
    i += 1
  }

  return out
}

/** Se il testo contiene uno stretch, anche non chiuso, fuori da span e blocchi di codice. */
export function holdsStretch(text: string): boolean {
  for (let i = 0; i < text.length; ) {
    const stop = i === 0 || text[i - 1] === '\n' ? fenceEnd(text, i, false) : undefined
    if (stop !== undefined) i = stop
    else if (text[i] === '`') i = codeSpanEnd(text, i)
    else if (text.startsWith('{{', i)) return true
    else i += 1
  }

  return false
}

/**
 * Il testo di una risposta come lo mostra il filtro di streaming di cc-stretch
 * (`hideLongForms`): ogni stretch ridotto alla forma breve, e via le righe che
 * contenevano solo testo di una forma lunga.
 */
export function shownForm(raw: string): string {
  const open: { isLong: boolean }[] = []
  let fence: string | undefined
  let span: string | undefined
  return raw
    .split('\n')
    .flatMap(line => {
      const opening = fence === undefined && span === undefined ? /^[ \t]*(`{3,}|~{3,})/.exec(line)?.[1] : undefined
      let start = 0
      if (fence !== undefined || opening !== undefined) {
        const isShown = open.length === 0 || (open.length === 1 && open[0]?.isLong === false)
        const close = fence === undefined ? undefined : fenceCloseOn(line, fence, open.at(-1)?.isLong === true)
        if (fence === undefined) fence = opening
        else if (close !== undefined) fence = undefined
        if (close === undefined || close === line.length) return isShown ? [line] : []
        start = close
      }
      let out = ''
      for (let i = start; i < line.length; i++) {
        const top = open.at(-1)
        const isShown = open.length === 0 || (open.length === 1 && top?.isLong === false)
        if (span !== undefined || line[i] === '`') {
          const run = span ?? /^`+/.exec(line.slice(i))?.[0] ?? '`'
          const end = line.indexOf(run, span === undefined ? i + run.length : i)
          const stop = end === -1 ? line.length : end + run.length
          span = end === -1 ? run : undefined
          if (isShown) out += line.slice(i, stop)
          i = stop - 1
        } else if (line.startsWith('{{', i) && top?.isLong !== false) {
          open.push({ isLong: false })
          i++
        } else if (top?.isLong === false && line[i] === '|') {
          top.isLong = true
        } else if (top !== undefined && line.startsWith('}}', i)) {
          open.pop()
          i++
        } else if (isShown) {
          out += line[i]
        }
      }
      return out.trim() === '' && line.trim() !== '' ? [] : [out]
    })
    .join('\n')
}

function idAt(text: string, i: number): string | undefined {
  if (text[i] !== 'T' || (i > 0 && BLOCKS_BEFORE.test(text[i - 1] ?? ''))) return undefined
  ID_AT.lastIndex = i
  const id = ID_AT.exec(text)?.[0]
  if (id === undefined || BLOCKS_AFTER.test(text[i + id.length] ?? '')) return undefined
  return id
}

function longForm(id: string, task: TaskRow): string {
  const glyphs = [task.pri, task.prog].filter(glyph => glyph !== '').join(' ')
  return `${id}, «${inertTitle(task.title)}»${glyphs === '' ? '' : ` (${glyphs})`}`
}

/**
 * Il titolo reso inerte per il parser di cc-stretch. Un `{{` aprirebbe uno stretch e un `}}`
 * chiuderebbe quello dell'ID; uno span di codice lasciato aperto, frequente in un titolo
 * troncato a 64 caratteri, correrebbe fino alla fine della risposta e si mangerebbe il `}}`.
 */
function inertTitle(title: string): string {
  const braces = title.replace(/\{{2,}/g, '{').replace(/\}{2,}/g, '}')
  return hasOpenCodeSpan(braces) ? braces.replaceAll('`', '') : braces
}

function hasOpenCodeSpan(text: string): boolean {
  for (let at = text.indexOf('`'); at !== -1; ) {
    const run = /^`+/.exec(text.slice(at))?.[0] ?? '`'
    const end = text.indexOf(run, at + run.length)
    if (end === -1) return true
    at = text.indexOf('`', end + run.length)
  }

  return false
}

/**
 * Dove finisce lo span di codice che apre in `at`: dopo la prima sequenza di altrettanti
 * backtick, o alla fine del testo quando non si chiude, come in cc-stretch.
 */
function codeSpanEnd(text: string, at: number): number {
  const run = /^`+/.exec(text.slice(at))?.[0] ?? '`'
  const end = text.indexOf(run, at + run.length)
  return end === -1 ? text.length : end + run.length
}

function lineFrom(text: string, start: number): string {
  const end = text.indexOf('\n', start)
  return text.slice(start, end === -1 ? text.length : end)
}

/** Dove finisce un blocco di codice che apre in `start`, o undefined se lì non apre nessun fence. */
function fenceEnd(text: string, start: number, isInLong: boolean): number | undefined {
  const opening = /^[ \t]*(`{3,}|~{3,})/.exec(lineFrom(text, start))?.[1]
  if (opening === undefined) return undefined
  for (let at = text.indexOf('\n', start) + 1; at > 0 && at < text.length; at = text.indexOf('\n', at) + 1) {
    const line = lineFrom(text, at)
    const close = fenceCloseOn(line, opening, isInLong)
    if (close === line.length) return Math.min(at + line.length + 1, text.length)
    if (close !== undefined) return at + close
  }

  return text.length
}

function closesFence(line: string, fence: string): boolean {
  const trimmed = line.trim()
  return trimmed.startsWith(fence) && trimmed === fence.charAt(0).repeat(trimmed.length)
}

/** Dentro una forma lunga una riga di chiusura seguita solo da `}}` chiude il fence dove cominciano le graffe. */
function fenceCloseOn(line: string, fence: string, isInLong: boolean): number | undefined {
  if (closesFence(line, fence)) return line.length
  if (!isInLong) return undefined
  const braces = line.indexOf('}}')
  if (braces === -1 || !/^(?:\}\}[ \t]*)+$/.test(line.slice(braces))) return undefined
  return closesFence(line.slice(0, braces), fence) ? braces : undefined
}
