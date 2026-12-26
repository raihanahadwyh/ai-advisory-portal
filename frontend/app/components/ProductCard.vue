<script setup lang="ts">
import type { Product, Recommendation } from '~/types/api'

const props = defineProps<{ product: Product; partial?: boolean; language: Recommendation['language'] }>()
const malay = computed(() => props.language === 'ms')
</script>

<template>
  <article class="panel product">
    <header>
      <StatusBadge :tone="partial ? 'warn' : 'good'">{{
        partial ? (malay ? 'Padanan separa' : 'Partial match') : malay ? 'Memenuhi semua keperluan' : 'Meets every requirement'
      }}</StatusBadge>
      <h3>{{ product.name }}</h3>
      <p class="muted small">{{ product.category }}, {{ product.id }}</p>
    </header>
    <p>{{ product.reason }}</p>
    <div class="gaps">
      <template v-if="product.unmet.length">
        <strong>{{ malay ? 'Tidak memenuhi' : 'Does not meet' }}</strong>
        <ul><li v-for="gap in product.unmet" :key="gap">{{ gap }}</li></ul>
      </template>
      <template v-if="product.unmet_preferences.length">
        <strong>{{ malay ? 'Pilihan yang tidak dipenuhi' : 'Preferences not met' }}</strong>
        <ul><li v-for="gap in product.unmet_preferences" :key="gap">{{ gap }}</li></ul>
      </template>
    </div>
    <dl>
      <dt>{{ malay ? 'Harga' : 'Price' }}</dt><dd>{{ product.price }}</dd>
      <dt>{{ malay ? 'Tempoh penghantaran' : 'Lead time' }}</dt>
      <dd>{{ product.lead_time_weeks }} {{ malay ? 'minggu' : 'weeks' }}</dd>
    </dl>
  </article>
</template>

<style scoped>
.product { display: grid; grid-template-rows: subgrid; row-gap: var(--s4); }
header { display: grid; gap: var(--s1); }
h3 { margin-top: var(--s2); font-size: 1.25rem; }
.gaps { font-size: .95rem; }
.gaps strong { color: var(--warn); }
.gaps ul { margin: var(--s1) 0 var(--s3); padding-left: 1.15rem; }
dl { display: grid; grid-template-columns: auto 1fr; gap: var(--s1) var(--s4); padding-top: var(--s4); border-top: 1px solid var(--line); font-size: .95rem; }
dt { color: var(--ink-2); }
dd { text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }
</style>
