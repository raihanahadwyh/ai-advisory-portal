import type { User } from '~/types/api'

/** Kept while moving between pages, and forgotten on sign-in and sign-out. */
const CONVERSATIONS = ['questions', 'solutions']

/** Only a path inside this portal, never an address from outside. */
export const nextPage = (next: unknown) => (/^\/[a-z]/.test(String(next ?? '')) ? String(next) : '/overview')

export function useAuth() {
  // undefined: not checked yet. null: signed out.
  const user = useState<User | null | undefined>('user', () => undefined)

  // Emptied rather than removed, because the page that shows a conversation may still be on screen.
  const conversations = CONVERSATIONS.map((key) => useState<unknown[]>(key, () => []))
  const forget = () => conversations.forEach((c, i) => {
    c.value = []
    remember(CONVERSATIONS[i]!, []) // also when no chat page is open
  })

  async function check() {
    if (user.value === undefined) {
      user.value = await $fetch<User>('/api/auth/me').catch((error) => {
        if (error.statusCode === 401) return null
        throw error
      })
    }
    return user.value
  }

  async function login(email: string, password: string) {
    forget() // someone else may have used this browser before
    user.value = await $fetch<User>('/api/auth/login', { method: 'POST', body: { email, password } })
  }

  async function agree() {
    user.value = await $fetch<User>('/api/auth/consent', { method: 'POST', body: { version: user.value!.notice } })
  }

  async function logout() {
    await $fetch('/api/auth/logout', { method: 'POST' })
    user.value = null
    forget()
    await navigateTo('/')
  }

  return { user, check, login, agree, logout }
}
