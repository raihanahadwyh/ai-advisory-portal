<script setup lang="ts">
const { user } = useAuth()
</script>

<template>
  <h1>Welcome</h1>
  <p><NuxtLink to="/questions">Ask a question</NuxtLink> about the official AI and digital economy documents.</p>
  <template v-if="user?.role === 'admin'">
    <p><NuxtLink to="/admin/documents">Manage documents</NuxtLink></p>
    <p><NuxtLink to="/admin/logs">View the query log</NuxtLink></p>
  </template>
  <p class="notice">Product recommendations are not built yet.</p>
</template>
