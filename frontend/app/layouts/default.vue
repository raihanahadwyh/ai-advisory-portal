<script setup lang="ts">
const { user, logout } = useAuth()
</script>

<template>
  <div>
    <header v-if="user" class="bar">
      <NuxtLink to="/" class="brand">AI Advisory Portal</NuxtLink>
      <nav aria-label="Main">
        <NuxtLink v-if="user.role === 'admin'" to="/admin/documents">Documents</NuxtLink>
      </nav>
      <span class="who">{{ user.email }} <small>{{ user.role === 'admin' ? 'Admin' : 'Public user' }}</small></span>
      <button @click="logout">Sign out</button>
    </header>
    <main><slot /></main>
  </div>
</template>
