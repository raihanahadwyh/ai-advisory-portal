<template>
  <p class="loading" role="status"><span class="dots" aria-hidden="true"><i /><i /><i /></span><span><slot /></span></p>
</template>

<style scoped>
.loading { display: flex; align-items: center; gap: var(--s3); padding: var(--s3) 0; color: var(--ink-2); }
.dots { display: flex; gap: 5px; }
i { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); animation: pulse 1.2s ease-in-out infinite; }
i:nth-child(2) { animation-delay: .15s; }
i:nth-child(3) { animation-delay: .3s; }
@keyframes pulse { 0%, 100% { opacity: .25; } 50% { opacity: 1; } }
</style>
