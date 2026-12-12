import { parseTasksTable } from './stretch-ids'
import type { TaskTable } from './stretch-ids'

/** Le letture che servono al lettore: nel modulo le fa `$.fs`, nei test un finto filesystem. */
export type Files = {
  exists: (path: string) => Promise<boolean>
  stat: (path: string) => Promise<{ kind: string; mtimeMs: number }>
  read: (path: string) => Promise<string>
}

/**
 * Restituisce la tabella Tasks Overview del progetto che contiene `sessionRoot`, o undefined
 * quando il progetto non ha `.claude/loom-works.json` o la lista delle task, o la lettura fallisce.
 */
export type TaskTableReader = (files: Files, sessionRoot: string) => Promise<TaskTable | undefined>

const CONFIG = '.claude/loom-works.json'
/** La cascata di `_lw_tasks_list_of` in `scripts/utils/lib-projects.sh`: la prima lista che esiste. */
const TASKS_LISTS = ['tasks/0-tasks.md', 'docs/tasks.md']

type Kept<T> = { mtimeMs: number; value: T }

/**
 * Un lettore con la sua memoria. La radice del progetto è la prima cartella che contiene
 * `.claude/loom-works.json` risalendo da `sessionRoot`, come in `lw_find_project_root`.
 * La lista viene riletta solo quando cambia il suo mtime, perché il render di
 * una risposta chiama il lettore a ogni disegno.
 */
export function taskTableReader(): TaskTableReader {
  const projects = new Map<string, string | null>()
  const tables = new Map<string, Kept<TaskTable>>()

  async function projectOf(files: Files, sessionRoot: string): Promise<string | null> {
    const known = projects.get(sessionRoot)
    if (known !== undefined) return known
    let found: string | null = null
    for (let dir = sessionRoot; ; dir = parentOf(dir)) {
      if ((await mtimeOf(files, joinPath(dir, CONFIG))) !== undefined) {
        found = dir
        break
      }
      if (parentOf(dir) === dir) break
    }
    projects.set(sessionRoot, found)
    return found
  }

  return async (files, sessionRoot) => {
    try {
      const project = await projectOf(files, sessionRoot)
      if (project === null) return undefined
      for (const list of TASKS_LISTS) {
        const table = await readKept(files, tables, joinPath(project, list), parseTasksTable)
        if (table !== undefined) return table
      }
      return undefined
    } catch {
      return undefined
    }
  }
}

// `exists` prima di `stat`: un `stat` su un file assente scrive una riga di errore nel log
// di debug di Claude Code, e la risalita ne produrrebbe una per cartella in ogni progetto senza loom-works.
async function mtimeOf(files: Files, path: string): Promise<number | undefined> {
  if (!(await files.exists(path).catch(() => false))) return undefined
  const found = await files.stat(path).catch(() => undefined)
  return found?.kind === 'file' ? found.mtimeMs : undefined
}

async function readKept<T>(files: Files, kept: Map<string, Kept<T>>, path: string, parse: (text: string) => T): Promise<T | undefined> {
  const mtimeMs = await mtimeOf(files, path)
  if (mtimeMs === undefined) {
    kept.delete(path)
    return undefined
  }
  const was = kept.get(path)
  if (was !== undefined && was.mtimeMs === mtimeMs) return was.value
  const value = parse(await files.read(path))
  kept.set(path, { mtimeMs, value })
  return value
}

/** La cartella sopra `dir`, o `dir` stessa sulla radice: `/` su Linux e macOS, `C:\` su Windows. */
export function parentOf(dir: string): string {
  const trimmed = dir.replace(/[\\/]+$/, '')
  const cut = Math.max(trimmed.lastIndexOf('/'), trimmed.lastIndexOf('\\'))
  if (cut < 0) return dir
  const up = trimmed.slice(0, cut)
  if (up === '') return '/'
  return /^[A-Za-z]:$/.test(up) ? `${up}${trimmed.charAt(cut)}` : up
}

export function joinPath(dir: string, rel: string): string {
  return /^([\\/]|[A-Za-z]:[\\/])/.test(rel) ? rel : `${dir.replace(/[\\/]+$/, '')}/${rel}`
}
