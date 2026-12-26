<script setup lang="ts">
const { user } = useAuth()
</script>

<template>
  <h1>Welcome</h1>
  <p v-if="user?.role === 'admin'">
    <NuxtLink to="/admin/documents">Manage documents</NuxtLink>
  </p>
  <p class="notice">Document questions and product recommendations are not built yet.</p>
</template>
