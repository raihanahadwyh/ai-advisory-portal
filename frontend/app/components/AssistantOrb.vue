<script setup lang="ts">
/** The assistant's identity: a white core in soft lavender light. It breathes a little faster while working. */
withDefaults(defineProps<{ size?: number; busy?: boolean }>(), { size: 34 })
</script>

<template>
  <span class="orb" :class="{ busy }" :style="{ width: `${size}px`, height: `${size}px` }" aria-hidden="true"><i /><i /></span>
</template>

<style scoped>
.orb { position: relative; flex: none; display: block; border-radius: 50%; background: radial-gradient(circle at 42% 38%, #fff 0 9%, #ddd3f8 20%, rgb(145 128 197 / .55) 44%, rgb(145 128 197 / .1) 66%, transparent 72%); animation: breathe 5s ease-in-out infinite; }
i { position: absolute; inset: 4%; border: 1px solid rgb(195 177 242 / .5); border-radius: 50%; transform: rotate(24deg) scaleY(.36); }
i + i { border-color: rgb(245 243 248 / .3); transform: rotate(-38deg) scaleY(.36); }
.busy { animation-duration: 1.7s; }
@keyframes breathe { 50% { filter: brightness(1.22); box-shadow: 0 0 22px var(--glow); } }
</style>
