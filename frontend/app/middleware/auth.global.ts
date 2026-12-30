// This decides which page to show. Permissions are enforced by the backend.
const OPEN = ['/', '/privacy', '/accessibility', '/how-we-match', '/contact']

export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return
  const auth = useAuth()
  if (OPEN.includes(to.path)) {
    // Open to everyone. A failed check only means that the page shows "Log in".
    if (to.path !== '/') await auth.check().catch(() => null)
    return
  }
  const user = await auth.check()
  if (!user) return to.path === '/login' ? undefined : navigateTo({ path: '/login', query: { next: to.path } })
  if (to.path === '/login') return navigateTo('/overview')
  if (to.path === '/consent') return user.notice ? undefined : navigateTo('/overview')
  if (user.notice) return navigateTo({ path: '/consent', query: { next: to.path } })
  const adminOnly = ['/documents', '/catalogue'].includes(to.path) || to.path.startsWith('/admin')
  if (adminOnly && user.role !== 'admin') return navigateTo('/overview')
})
