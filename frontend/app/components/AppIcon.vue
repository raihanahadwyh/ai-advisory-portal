<script setup lang="ts">
export type IconName = 'home' | 'question' | 'solution' | 'documents' | 'log' | 'arrow' | 'send' | 'close' | 'menu'
withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 18 })
const paths: Record<IconName, string> = {
  home: 'M4 11 12 4l8 7M6 9.5V20h12V9.5M10 20v-6h4v6',
  question: 'M4 5h16v11H11l-5 4v-4H4zM8.5 9h7M8.5 12h4.5',
  solution: 'M12 3v3M7 6h10v8H7zM10 10h.01M14 10h.01M5 21v-2a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v2',
  documents: 'M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5',
  log: 'M4 6h2M4 12h2M4 18h2M9 6h11M9 12h11M9 18h11',
  arrow: 'M4 12h15M13 6l6 6-6 6',
  send: 'M12 20V5M6 11l6-6 6 6',
  close: 'M6 6l12 12M18 6 6 18',
  menu: 'M4 8h16M4 16h16',
}
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name]" /></svg>
</template>
