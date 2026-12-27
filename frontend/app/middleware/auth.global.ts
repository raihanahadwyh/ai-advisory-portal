// This decides which page to show. Permissions are enforced by the backend.
const PUBLIC = ['/', '/recommendations', '/privacy', '/accessibility', '/how-we-match', '/contact']

export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return
  const auth = useAuth()
  if (PUBLIC.includes(to.path)) {
    // Open to everyone. A failed check only means that the page is shown as to a visitor.
    if (to.path !== '/') await auth.check().catch(() => null)
    return
  }
  const user = await auth.check()
  if (!user) return to.path === '/login' ? undefined : navigateTo({ path: '/login', query: { next: to.path } })
  if (to.path === '/login') return navigateTo('/overview')
  if (to.path === '/documents' && user.role === 'public') return navigateTo('/overview')
  if (to.path.startsWith('/admin') && user.role !== 'admin') return navigateTo('/overview')
})
