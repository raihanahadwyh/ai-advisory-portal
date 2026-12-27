import type { Failure } from './errorMessage'

const SLOW = 10_000
const LIMIT = 60_000

export interface Turn<Sent, Reply> {
  id: number
  text: string // as the person typed it
  sent: Sent
  reply?: Reply
  failure?: Failure
}

/** Leaving the page cancels a waiting request. That is not a failure of the service. */
let leaving = false
if (import.meta.client) {
  window.addEventListener('beforeunload', () => {
    leaving = true
    setTimeout(() => (leaving = false), 1000) // a download also gets here, but the page stays
  })
}

const store = (key: string) => `portal_chat_${key}`

function remembered<Sent, Reply>(key: string): Turn<Sent, Reply>[] {
  try {
    const kept = JSON.parse(sessionStorage.getItem(store(key)) ?? '[]') as Turn<Sent, Reply>[]
    return kept.map((t) => (t.reply || t.failure ? t : { ...t, failure: { code: 'interrupted' } }))
  } catch {
    return [] // storage is blocked, or its content is not ours
  }
}
/** An empty list also removes what was kept. */
export function remember(key: string, turns: unknown[]) {
  try {
    if (turns.length) sessionStorage.setItem(store(key), JSON.stringify(turns))
    else sessionStorage.removeItem(store(key))
  } catch { /* the chat still works, but does not survive a refresh */ }
}

/**
 * The requests on one page, newest last. Shared by both AI pages, which differ in address and reply.
 * They stay while the person moves between pages or refreshes, in this browser tab only. A refresh never sends
 * anything: a request without its answer is marked, and the person decides. useAuth forgets everything when
 * somebody signs in or out.
 */
export function useRequests<Sent extends object, Reply>(key: 'questions' | 'solutions', address: string) {
  const turns = useState<Turn<Sent, Reply>[]>(key, () => [])
  // Not as the initial value: useAuth may have created the empty list already.
  if (!turns.value.length) turns.value = remembered<Sent, Reply>(key) as typeof turns.value
  watch(turns, (now) => remember(key, now), { deep: true, immediate: true })
  const busy = computed(() => turns.value.some((t) => !t.reply && !t.failure))
  const slow = ref(false)
  let control: AbortController | undefined

  async function run(id: number) {
    const find = () => turns.value.find((t) => t.id === id) // gone if the list was cleared meanwhile
    const turn = find()
    if (!turn) return
    turn.failure = undefined
    slow.value = false
    const mine = (control = new AbortController())
    let late = false
    const slowTimer = setTimeout(() => (slow.value = true), SLOW)
    const limit = setTimeout(() => { late = true; mine.abort() }, LIMIT)
    try {
      const reply = await $fetch<Reply>(address, { method: 'POST', body: turn.sent, signal: mine.signal, retry: false }) as Reply
      const now = find()
      if (now) now.reply = reply as typeof now.reply
    } catch (e) {
      const now = find()
      if (now) now.failure = leaving ? { code: 'interrupted' } : late ? { code: 'timeout' } : mine.signal.aborted ? { code: 'stopped' } : failureOf(e)
    } finally {
      clearTimeout(slowTimer)
      clearTimeout(limit)
      slow.value = false
    }
  }
  function send(text: string, sent: Sent) {
    if (busy.value) return
    const id = (turns.value.at(-1)?.id ?? 0) + 1
    turns.value.push({ id, text, sent } as (typeof turns.value)[number])
    run(id)
  }
  const stop = () => control?.abort()
  const clear = () => { stop(); turns.value = [] }

  return { turns, busy, slow, send, stop, retry: run, clear }
}
