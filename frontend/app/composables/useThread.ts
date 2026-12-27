import type { Ref } from 'vue'
import type { Turn } from './useRequests'

/**
 * Scrolling in a conversation. A new message moves up, and a new answer is shown from its start.
 * Somebody who has scrolled away to read something else is left where they are.
 */
export function useThread(turns: Ref<Turn<object, unknown>[]>) {
  const last = computed(() => turns.value.at(-1))
  const show = (name: string) => nextTick(() => document.getElementById(name)?.scrollIntoView({ block: 'start' }))

  watch(() => last.value?.id, (id, before) => {
    if (id !== undefined && id > (before ?? 0)) show(`turn-${id}`)
  })
  // Before the page changes, so that the waiting message is still there to look for.
  watch(() => Boolean(last.value?.reply ?? last.value?.failure), (done) => {
    const waiting = document.getElementById(`reply-${last.value?.id}`)?.getBoundingClientRect()
    if (done && waiting && waiting.bottom > 0 && waiting.top < window.innerHeight) show(`reply-${last.value!.id}`)
  }, { flush: 'pre' })
  onMounted(() => last.value && show(`turn-${last.value.id}`)) // back from another page
}
