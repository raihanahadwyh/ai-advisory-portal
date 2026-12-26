<script setup lang="ts">
import type { Product, Recommendation } from '~/types/api'

const props = defineProps<{ product: Product; partial?: boolean; language: Recommendation['language'] }>()
const malay = computed(() => props.language === 'ms')
</script>

<template>
  <article class="product" :class="{ partial }">
    <h3>{{ product.name }}</h3>
    <small>{{ product.category }}, {{ product.id }}</small>
    <p>{{ product.reason }}</p>
    <template v-if="product.unmet.length">
      <strong>{{ malay ? 'Tidak memenuhi' : 'Does not meet' }}</strong>
      <ul class="gaps"><li v-for="gap in product.unmet" :key="gap">{{ gap }}</li></ul>
    </template>
    <template v-if="product.unmet_preferences.length">
      <strong>{{ malay ? 'Pilihan yang tidak dipenuhi' : 'Preferences not met' }}</strong>
      <ul class="gaps"><li v-for="gap in product.unmet_preferences" :key="gap">{{ gap }}</li></ul>
    </template>
    <dl>
      <dt>{{ malay ? 'Harga' : 'Price' }}</dt><dd>{{ product.price }}</dd>
      <dt>{{ malay ? 'Tempoh penghantaran' : 'Lead time' }}</dt>
      <dd>{{ product.lead_time_weeks }} {{ malay ? 'minggu' : 'weeks' }}</dd>
    </dl>
  </article>
</template>
