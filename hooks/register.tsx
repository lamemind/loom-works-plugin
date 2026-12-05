import type { Register, RenderInput, SessionMessage } from 'claude-code'

import { holdsStretch, shownForm, stretchIds } from './stretch-ids'
import { taskTableReader } from './task-table'

// cc-stretch disegna la marcatura `{{breve|lunga}}` solo se il suo hook sta sotto
// questo nella catena di ui.render: sopra, o assente, la marcatura arriverebbe allo
// schermo grezza. L'ordine fra due plugin della stessa tier non è documentato, quindi
// il modulo lo legge da next.trace e riscrive solo dopo aver visto cc-stretch sotto di sé.
const STRETCH_PLUGIN = 'cc-stretch'
const MAY_HOLD_ID = /T\d/

export const register: Register = on => {
  const tasksOf = taskTableReader()
  const originalOf = originalReplies()
  let isStretchBeneath: boolean | undefined

  // Una traccia vuota non dice niente: capita anche dopo un next riuscito.
  const learn = (trace: readonly { plugin: string }[]): boolean | undefined => {
    if (trace.some(link => link.plugin === STRETCH_PLUGIN)) isStretchBeneath = true
    else if (trace.some(link => link.plugin === 'engine')) isStretchBeneath = false
    return isStretchBeneath
  }

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    const passOn = async () => {
      const drawn = await next(e)
      learn(next.trace)
      return drawn
    }
    if (e.props.isSummary === true || isStretchBeneath === false || !drawsLinks(e) || !MAY_HOLD_ID.test(e.props.text)) return passOn()

    const root = await $.session.root().catch(() => undefined)
    const tasks = root === undefined ? undefined : await tasksOf({ exists: path => $.fs.exists(path), stat: path => $.fs.stat(path), read: path => $.fs.read(path) }, root)
    if (tasks === undefined) return passOn()
    // Un testo senza stretch può essere una risposta di Claude con stretch suoi che il
    // filtro di streaming di cc-stretch ha ridotto alle forme brevi. cc-stretch la
    // ricompone solo se il testo che riceve non ha stretch: uno stretch aggiunto qui
    // lascerebbe quelli di Claude disegnati come testo semplice.
    const base = holdsStretch(e.props.text) ? e.props.text : ((await originalOf(e.props.text, () => $.session.messages())) ?? e.props.text)
    const text = stretchIds(base, tasks)
    if (text === base) return passOn()

    if (isStretchBeneath === undefined) {
      const plain = await next(e)
      if (learn(next.trace) !== true) return plain
    }
    const drawn = await next({ ...e, props: { ...e.props, text } })
    return learn(next.trace) === false ? passOn() : drawn
  })
}

/**
 * Il testo originale di una risposta mostrata dal filtro di streaming di cc-stretch, letto
 * dai messaggi della sessione e confrontato senza spazi, perché il filtro toglie le righe
 * che contenevano solo forme lunghe. Ogni testo mostrato costa al più una lettura dei messaggi.
 */
function originalReplies(): (shown: string, sessionMessages: () => Promise<unknown>) => Promise<string | undefined> {
  const originals = new Map<string, string | null>()
  const keyOf = (text: string) => text.replace(/\s+/g, '')
  return async (shown, sessionMessages) => {
    const key = keyOf(shown)
    if (!originals.has(key)) {
      const messages = await sessionMessages().catch(() => [])
      for (const message of Array.isArray(messages) ? (messages as SessionMessage[]) : []) {
        if (message.role === 'assistant' && holdsStretch(message.text)) originals.set(keyOf(shownForm(message.text)), message.text)
      }
      if (!originals.has(key)) originals.set(key, null)
    }
    return originals.get(key) ?? undefined
  }
}

// Gli stessi posti dove cc-stretch disegna uno stretch chiuso come link: altrove lo
// disegna aperto, e ogni ID comparirebbe già esteso con titolo e glifi.
function drawsLinks(e: Pick<RenderInput, 'surface' | 'viewport'>): boolean {
  return e.surface === 'desktop' || (e.surface === 'terminal' && e.viewport?.isFullscreen === true)
}
