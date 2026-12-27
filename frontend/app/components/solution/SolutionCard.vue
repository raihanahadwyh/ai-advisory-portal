<script setup lang="ts">
import { shapeFor } from '~/particles/shapes'
import type { Product, Recommendation } from '~/types/api'

const props = defineProps<{ product: Product; position: number; partial: boolean; language: Recommendation['language'] }>()
defineEmits<{ details: [] }>()
const malay = computed(() => props.language === 'ms')
const active = ref(false)
</script>

<template>
  <article class="card" :class="{ first: position === 1 }" @pointerenter="active = true" @pointerleave="active = false">
    <div class="visual">
      <span class="position" aria-hidden="true">{{ String(position).padStart(2, '0') }}</span>
      <ParticleFigure :shape="shapeFor(product.category)" :active="active" />
    </div>
    <header>
      <p class="match" :class="{ partial }">{{ partial ? (malay ? 'Padanan separa' : 'Partial match') : malay ? 'Padanan tepat' : 'Exact match' }}</p>
      <h3>{{ product.name }}</h3>
      <p class="hint">{{ product.category }}, {{ product.id }}</p>
    </header>
    <p class="muted" lang="en">{{ product.use_case }}.</p>
    <div class="part">
      <h4>{{ malay ? 'Mengapa ia sesuai' : partial ? 'How it could help' : 'Why it matches' }}</h4>
      <p>{{ product.reason }}</p>
      <ul v-if="product.met.length" class="met"><li v-for="line in product.met" :key="line">{{ line }}</li></ul>
    </div>
    <div class="part">
      <h4>{{ malay ? 'Perkara penting' : 'Important considerations' }}</h4>
      <template v-if="product.unmet.length">
        <p class="gap">{{ malay ? 'Tidak memenuhi:' : 'Does not meet:' }}</p>
        <ul class="gaps"><li v-for="gap in product.unmet" :key="gap">{{ gap }}</li></ul>
      </template>
      <template v-if="product.unmet_preferences.length">
        <p class="gap">{{ malay ? 'Pilihan yang tidak dipenuhi:' : 'Preferences not met:' }}</p>
        <ul class="gaps"><li v-for="gap in product.unmet_preferences" :key="gap">{{ gap }}</li></ul>
      </template>
      <p v-if="!product.unmet.length && !product.unmet_preferences.length" class="muted">{{ malay ? 'Semua keperluan yang dinyatakan dipenuhi mengikut katalog.' : 'Every requirement you stated is met, according to the catalogue.' }}</p>
    </div>
    <dl>
      <dt>{{ malay ? 'Harga' : 'Price' }}</dt><dd>{{ product.price }}</dd>
      <dt>{{ malay ? 'Tempoh penghantaran' : 'Lead time' }}</dt><dd>{{ product.lead_time_weeks }} {{ malay ? 'minggu' : 'weeks' }}</dd>
    </dl>
    <button :aria-label="`${malay ? 'Lihat butiran' : 'View product details'}: ${product.name}`" @click="$emit('details')">{{ malay ? 'Lihat butiran' : 'View product details' }} <AppIcon name="arrow" :size="16" /></button>
  </article>
</template>

<style scoped>
.card { display: grid; grid-template-rows: subgrid; row-gap: var(--s4); padding: 0 var(--s5) var(--s5); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-panel); transition: border-color var(--calm), transform var(--calm), box-shadow var(--calm); animation: arrive .45s cubic-bezier(.2, .7, .2, 1) backwards; }
.card:hover { border-color: var(--line-control); transform: translateY(-3px); box-shadow: 0 18px 44px rgb(0 0 0 / .4); }
.first { border-color: rgb(195 177 242 / .5); }
.visual { position: relative; margin: 0 calc(-1 * var(--s5)); background: var(--page); border-bottom: 1px solid var(--line); border-radius: var(--radius-panel) var(--radius-panel) 0 0; }
.position { position: absolute; z-index: 1; top: var(--s4); left: var(--s5); font-size: .85rem; font-weight: 600; color: var(--ink-2); font-variant-numeric: tabular-nums; }
header { display: grid; gap: 6px; align-content: start; }
.match { font-size: var(--text-label); font-weight: 700; letter-spacing: .13em; text-transform: uppercase; color: var(--accent); }
.match.partial { color: var(--warn); }
h3 { font-size: 1.5rem; font-weight: 500; letter-spacing: -.03em; }
h4 { margin: 0 0 6px; font-size: .88rem; font-weight: 650; }
.part { font-size: .92rem; }
ul { padding-left: 1.1rem; }
.met { margin-top: var(--s2); }
.met li::marker { content: '✓  '; color: var(--accent); }
.gap { color: var(--warn); }
.gaps li::marker { color: var(--warn); }
.gaps + .gap { margin-top: var(--s2); }
dl { display: grid; grid-template-columns: auto 1fr; gap: 6px var(--s4); padding-top: var(--s4); font-size: .9rem; border-top: 1px solid var(--line); }
dt { color: var(--ink-3); }
dd { text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }
button { width: 100%; }
</style>
