// This decides which page to show. Permissions are enforced by the backend.
export default defineNuxtRouteMiddleware(async (to) => {
  if (to.path === '/') return // the public landing page; it needs no account and makes no API call
  const user = await useAuth().check()
  if (!user) return to.path === '/login' ? undefined : navigateTo('/login')
  if (to.path === '/login') return navigateTo('/overview')
  if (to.path.startsWith('/admin') && user.role !== 'admin') return navigateTo('/overview')
})
