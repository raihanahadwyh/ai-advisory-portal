<template>
  <p class="loading muted" role="status"><span class="spinner" aria-hidden="true" /><slot /></p>
</template>

<style scoped>
.loading { display: flex; align-items: center; gap: var(--s3); padding: var(--s3) 0; }
.spinner { width: 18px; height: 18px; border: 2px solid var(--line); border-top-color: var(--accent); border-radius: 50%; animation: turn .9s linear infinite; }
@keyframes turn { to { transform: rotate(1turn); } }
</style>
