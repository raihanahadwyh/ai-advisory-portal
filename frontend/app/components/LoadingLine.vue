<template>
  <p class="loading muted" role="status"><span class="dots" aria-hidden="true"><i /><i /><i /><i /><i /></span><slot /></p>
</template>

<style scoped>
/* A few particles drifting into line */
.loading { display: flex; align-items: center; gap: var(--s4); padding: var(--s3) 0; }
.dots { display: flex; gap: 6px; }
i { width: 5px; height: 5px; border-radius: 50%; background: var(--ink); animation: drift 1.5s ease-in-out infinite; }
i:nth-child(2) { animation-delay: .12s; }
i:nth-child(3) { background: var(--accent); animation-delay: .24s; }
i:nth-child(4) { animation-delay: .36s; }
i:nth-child(5) { animation-delay: .48s; }
@keyframes drift { 0%, 100% { opacity: .25; transform: translateY(5px); } 50% { opacity: 1; transform: translateY(-4px); } }
</style>
