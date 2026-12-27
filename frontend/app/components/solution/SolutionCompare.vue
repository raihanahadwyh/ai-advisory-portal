<script setup lang="ts">
import type { Product } from '~/types/api'

/** Sets the results side by side, or lists only where they differ. Uses catalogue facts and the engine's own findings. */
const props = defineProps<{ products: { product: Product; partial: boolean }[]; only: 'all' | 'differences' }>()

const rows = computed(() => {
  const facts = props.products.map(({ product, partial }) => [
    { name: 'Match', value: partial ? 'Partial' : 'Exact' },
    ...productFacts(product),
    { name: 'Does not meet', value: product.unmet.join('; ') || 'Nothing you stated' },
  ])
  return facts[0]!.map(({ name }, i) => ({ name, values: facts.map((f) => f[i]!.value) }))
})
const same = (row: { values: string[] }) => new Set(row.values).size === 1
const differing = computed(() => rows.value.filter((row) => !same(row)))
const shared = computed(() => rows.value.filter(same))
</script>

<template>
  <div v-if="only === 'all'" class="table wide" tabindex="0" role="region" aria-label="Comparison of the solutions">
    <table>
      <thead><tr><td /><th v-for="{ product } in products" :key="product.id" scope="col">{{ product.name }}</th></tr></thead>
      <tbody>
        <tr v-for="row in rows" :key="row.name"><th scope="row">{{ row.name }}</th><td v-for="(value, i) in row.values" :key="i">{{ value }}</td></tr>
      </tbody>
    </table>
  </div>
  <div v-else class="differences">
    <section v-for="row in differing" :key="row.name">
      <h3>{{ row.name }}</h3>
      <dl><template v-for="(value, i) in row.values" :key="i"><dt>{{ products[i]!.product.name }}</dt><dd>{{ value }}</dd></template></dl>
    </section>
    <p v-if="shared.length" class="muted">The same for all: {{ shared.map((row) => `${row.name.toLowerCase()} (${row.values[0]})`).join(', ') }}.</p>
  </div>
  <p class="hint">Made from the product catalogue and your stated requirements, without AI.</p>
</template>

<style scoped>
table { min-width: 40rem; }
thead th { font-size: .95rem; letter-spacing: -.01em; text-transform: none; color: var(--ink); }
tbody th { width: 9rem; font-size: .88rem; font-weight: 500; color: var(--ink-3); }
td { font-size: .92rem; }
.differences { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 19rem), 1fr)); gap: var(--s5) var(--s6); }
h3 { margin-bottom: var(--s2); padding-bottom: var(--s2); font-size: .95rem; border-bottom: 1px solid var(--line); }
dl { display: grid; grid-template-columns: auto 1fr; gap: 6px var(--s4); font-size: .9rem; }
dt { color: var(--ink-3); }
.differences > p { grid-column: 1 / -1; }
</style>
