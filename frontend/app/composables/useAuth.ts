import type { User } from '~/types/api'

export function useAuth() {
  // undefined: not checked yet. null: signed out.
  const user = useState<User | null | undefined>('user', () => undefined)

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
    user.value = await $fetch<User>('/api/auth/login', { method: 'POST', body: { email, password } })
  }

  async function logout() {
    await $fetch('/api/auth/logout', { method: 'POST' })
    user.value = null
    await navigateTo('/login')
  }

  return { user, check, login, logout }
}
