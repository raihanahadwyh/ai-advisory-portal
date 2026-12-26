<script setup lang="ts">
const { user, logout } = useAuth()
</script>

<template>
  <div>
    <header v-if="user" class="bar">
      <NuxtLink to="/" class="brand">AI Advisory Portal</NuxtLink>
      <nav aria-label="Main">
        <NuxtLink to="/questions">Ask</NuxtLink>
        <NuxtLink to="/recommendations">Find a solution</NuxtLink>
        <template v-if="user.role === 'admin'">
          <NuxtLink to="/admin/documents">Documents</NuxtLink>
          <NuxtLink to="/admin/logs">Query log</NuxtLink>
        </template>
      </nav>
      <span class="who">{{ user.email }} <small>{{ user.role === 'admin' ? 'Admin' : 'Public user' }}</small></span>
      <button @click="logout">Sign out</button>
    </header>
    <main><slot /></main>
  </div>
</template>
