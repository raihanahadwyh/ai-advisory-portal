<script setup lang="ts">
export type IconName =
  | 'home' | 'question' | 'solution' | 'documents' | 'catalogue' | 'log' | 'arrow' | 'send' | 'close' | 'menu' | 'sun' | 'moon' | 'stop' | 'upload' | 'external'
  | 'check' | 'cross' | 'unknown' | 'edit' | 'print'
  | 'eye' | 'eye-off'
  | 'delivery' | 'reception' | 'kiosk' | 'security' | 'inspection' | 'cleaning' | 'software' | 'telepresence' | 'drone' | 'education'
withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 20 })
const paths: Record<IconName, string> = {
  'eye': 'M2.5 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12zM12 9.200a2.800 2.800 0 1 0 0 5.600 2.800 2.800 0 0 0 0-5.600',
  'eye-off': 'M9.900 5.800A9 9 0 0 1 12 5.500c6 0 9.500 6.500 9.500 6.500a17 17 0 0 1-3 3.700M6.300 7.400A16 16 0 0 0 2.500 12S6 18.500 12 18.500a9 9 0 0 0 4.400-1.200M10 10.100a2.800 2.800 0 0 0 3.900 3.900M4 4l16 16',
  home: 'M4 11 12 4l8 7M6 9.5V20h12V9.5M10 20v-6h4v6',
  question: 'M4 5h16v11H11l-5 4v-4H4zM8.5 9h7M8.5 12h4.5',
  solution: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13M15.5 15.5 20 20M8 10.5l2 2 3.5-4',
  documents: 'M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5',
  catalogue: 'M4 7.500 12 3l8 4.500v9L12 21l-8-4.500zM4 7.500l8 4.500 8-4.500M12 12v9',
  log: 'M4 6h2M4 12h2M4 18h2M9 6h11M9 12h11M9 18h11',
  arrow: 'M4 12h15M13 6l6 6-6 6',
  send: 'M12 20V5M6 11l6-6 6 6',
  close: 'M6 6l12 12M18 6 6 18',
  menu: 'M4 7h16M4 12h16M4 17h16',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6 19 19M5 19l1.4-1.4M17.6 6.4 19 5',
  moon: 'M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z',
  stop: 'M7 7h10v10H7z',
  upload: 'M12 16V5M7 10l5-5 5 5M4 19h16',
  external: 'M14 4h6v6M20 4l-9 9M18 14v6H4V6h6',
  check: 'M4 12.5 9.5 18 20 6.5',
  cross: 'M6 6l12 12M18 6 6 18',
  unknown: 'M8.5 9a3.5 3.5 0 1 1 5 3.2c-1 .5-1.5 1.2-1.5 2.3M12 18.5v.1',
  edit: 'M4 20h4L19 9l-4-4L4 16zM13 7l4 4',
  print: 'M7 9V4h10v5M7 17H4V9h16v8h-3M7 14h10v6H7z',
  // Product types. Plain equipment, so the catalogue does not look like a robot shop.
  delivery: 'M3 7h11v9H3zM14 10h4l3 3v3h-7M7 16.5a1.8 1.8 0 1 0 0 3.6 1.8 1.8 0 0 0 0-3.6M17 16.5a1.8 1.8 0 1 0 0 3.6 1.8 1.8 0 0 0 0-3.6',
  reception: 'M4 20v-7h16v7M3 13h18M12 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6M8 13c.4-2 2-3 4-3s3.600 1 4 3',
  kiosk: 'M7 3h10v12H7zM12 15v5M8 20h8M10 7h4M10 10h4',
  security: 'M12 3l7 3v5c0 4.500-3 8-7 10-4-2-7-5.500-7-10V6zM9 12l2 2 4-4',
  inspection: 'M4 18a8 8 0 1 1 16 0M12 18l4-6M4 18h16',
  cleaning: 'M14 3l-3 9M8 12h7l2 8H5zM9 16v4M13 16v4',
  software: 'M3 5h18v12H3zM9 21h6M12 17v4M8 9l-2 2 2 2M16 9l2 2-2 2',
  telepresence: 'M4 4h16v10H4zM12 14v4M8 20h8M12 7a1.600 1.600 0 1 0 0 3.200 1.600 1.600 0 0 0 0-3.200',
  drone: 'M9 10h6v4H9zM9 10 6 7M15 10l3-3M9 14l-3 3M15 14l3 3M3 7h6M15 7h6M3 17h6M15 17h6',
  education: 'M2 9l10-5 10 5-10 5zM6 11.500V16c2 2 10 2 12 0v-4.500M22 9v6',
}
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name]" /></svg>
</template>
