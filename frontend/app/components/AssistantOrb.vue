<script setup lang="ts">
/** The assistant's picture: a light, not a face, because it is not a person. It moves only while it works. */
defineProps<{ busy?: boolean }>()
</script>

<template>
  <span class="orb" :class="{ busy }" aria-hidden="true"><i /><i /></span>
</template>

<style scoped>
.orb { position: relative; flex: none; display: block; width: 34px; height: 34px; border-radius: 50%; background: radial-gradient(circle at 42% 38%, #fff 0 9%, #d6caf6 22%, rgb(126 106 190 / .75) 48%, rgb(126 106 190 / .16) 68%, transparent 73%); }
i { position: absolute; inset: 4%; border: 1px solid var(--particle-accent); border-radius: 50%; opacity: .7; transform: rotate(24deg) scaleY(.36); }
i + i { opacity: .4; transform: rotate(-38deg) scaleY(.36); }
.busy { animation: breathe 1.8s ease-in-out infinite; }
@keyframes breathe { 50% { transform: scale(1.09); box-shadow: 0 0 18px var(--glow); } }
</style>
