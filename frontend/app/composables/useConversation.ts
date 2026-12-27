export interface Turn<Sent, Reply> {
  id: number
  text: string // as the person typed it
  sent: Sent
  reply?: Reply
  error?: string
}

/**
 * The turns of one conversation, and the call that answers them. Shared by both AI pages, which differ in address and reply.
 * It stays while the person moves between pages; useAuth forgets it when somebody signs in or out.
 */
export function useConversation<Sent extends object, Reply>(key: 'questions' | 'solutions', address: string) {
  const turns = useState<Turn<Sent, Reply>[]>(key, () => [])
  const busy = computed(() => turns.value.some((t) => !t.reply && !t.error))

  async function run(id: number) {
    const find = () => turns.value.find((t) => t.id === id) // gone if the conversation was cleared meanwhile
    const turn = find()
    if (!turn) return
    turn.error = undefined
    nextTick(() => document.getElementById(`turn-${id}`)?.scrollIntoView({ block: 'start' }))
    try {
      const reply = await $fetch<Reply>(address, { method: 'POST', body: turn.sent }) as Reply
      const now = find()
      if (now) now.reply = reply as typeof now.reply
    } catch (e) {
      const now = find()
      if (now) now.error = errorMessage(e)
    }
  }
  function send(text: string, sent: Sent) {
    if (busy.value) return
    const id = (turns.value.at(-1)?.id ?? 0) + 1
    turns.value.push({ id, text, sent } as (typeof turns.value)[number])
    run(id)
  }
  const restart = () => { turns.value = [] }

  return { turns, busy, send, retry: run, restart }
}
