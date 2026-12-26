// This decides which page to show. Permissions are enforced by the backend.
export default defineNuxtRouteMiddleware(async (to) => {
  const user = await useAuth().check()
  if (!user) return to.path === '/login' ? undefined : navigateTo('/login')
  if (to.path === '/login') return navigateTo('/')
  if (to.path.startsWith('/admin') && user.role !== 'admin') return navigateTo('/')
})
