<script setup lang="ts">
import { shapeFor } from '~/particles/shapes'
import type { Product } from '~/types/api'

const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const product = ref<Product>()
defineExpose({ open(chosen: Product) { product.value = chosen; dialog.value!.showModal() } })
</script>

<template>
  <dialog ref="dialog" aria-labelledby="details-title" @click="$event.target === dialog && dialog!.close()">
    <template v-if="product">
      <header>
        <div>
          <p class="label">{{ product.category }}, {{ product.id }}</p>
          <h2 id="details-title">{{ product.name }}</h2>
        </div>
        <form method="dialog"><button class="compact" aria-label="Close details"><AppIcon name="close" :size="16" /></button></form>
      </header>
      <ParticleFigure :shape="shapeFor(product.category)" :count="2400" />
      <dl>
        <template v-for="fact in productFacts(product)" :key="fact.name"><dt>{{ fact.name }}</dt><dd>{{ fact.value }}</dd></template>
      </dl>
      <p class="hint">Facts from the product catalogue. The picture shows the type of product, not the product itself. A site and safety assessment by qualified people is still needed.</p>
    </template>
  </dialog>
</template>

<style scoped>
dialog { width: min(38rem, calc(100vw - 2rem)); }
header { display: flex; justify-content: space-between; align-items: start; gap: var(--s4); }
h2 { margin-top: var(--s1); font-size: 1.8rem; font-weight: 500; letter-spacing: -.03em; }
header button { width: 36px; min-height: 36px; padding: 0; }
.figure { height: 230px; margin: var(--s4) 0; }
dl { display: grid; grid-template-columns: minmax(7rem, auto) 1fr; margin-bottom: var(--s4); }
dt, dd { padding: 10px 0; border-top: 1px solid var(--line); }
dt { padding-right: var(--s5); color: var(--ink-3); }
</style>
