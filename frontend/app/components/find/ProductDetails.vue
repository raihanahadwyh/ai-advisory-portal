<script setup lang="ts">
import { useCatalogueText } from '~/locales/catalogue'
import type { Product } from '~/types/api'

const { t } = useLanguage()
const words = useCatalogueText()
const service = useService()
const { day } = useDates()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const product = ref<Product>()
// The browser keeps the keyboard inside an open dialog, closes it with Esc and returns focus to the button that opened it.
defineExpose({ open(chosen: Product) { product.value = chosen; nextTick(() => dialog.value!.showModal()) } })

const groups = computed(() => {
  const p = product.value
  if (!p) return []
  const missing = t('not.provided')
  const spoken = p.languages?.map((code) => (['BM', 'EN', 'ZH', 'TA'].includes(code) ? t(`lang.${code as 'BM' | 'EN' | 'ZH' | 'TA'}`) : code)).join(', ') ?? missing
  return [
    { name: t('facts.spec'), facts: [
      [t('facts.use'), words.use(p)], [t('facts.setting'), p.setting ? words.setting(p.setting) : missing],
      // Software carries nothing, has no battery and does not use lifts.
      ...(p.category === 'Software' ? [] : [
        [t('facts.payload'), p.payload_kg === null ? missing : p.payload_kg ? `${p.payload_kg} kg` : t('facts.payload.none')], [t('facts.runtime'), p.runtime_hours === null ? missing : t('facts.hours', { n: p.runtime_hours })], [t('facts.lift'), p.lift === null ? missing : t(p.lift ? 'yes' : 'no')],
      ]),
      [t('facts.languages'), spoken],
    ] },
    { name: t('facts.cost'), facts: [
      [t('find.price'), p.price], [t('facts.includes'), missing], [t('find.lead'), p.lead_time_weeks === null ? missing : t('find.weeks', { n: p.lead_time_weeks })], [t('facts.vendor'), missing],
      [t('facts.warranty'), missing], [t('facts.maintenance'), missing], [t('facts.updated'), missing], [t('facts.loaded'), service.value?.catalogue_loaded_on ? day(service.value.catalogue_loaded_on) : '…'],
    ] },
    { name: t('facts.safety'), facts: [[t('facts.certificate'), missing]] },
  ]
})
</script>

<template>
  <dialog ref="dialog" aria-labelledby="details-title" @click="$event.target === dialog && dialog!.close()">
    <div v-if="product">
      <header>
        <div class="title">
          <ProductPicture :category="product.category" />
          <div><h2 id="details-title">{{ product.name }}</h2><p class="muted">{{ words.category(product) }}, {{ product.id }}</p></div>
        </div>
        <form method="dialog"><button class="icon" :aria-label="t('close')"><AppIcon name="close" /></button></form>
      </header>
      <section>
        <h3>{{ t('facts.fit') }}</h3>
        <ul><li v-for="c in product.criteria" :key="c.label"><span>{{ c.label }}</span><FindCheckMark :result="c.result" :detail="c.detail" /></li></ul>
      </section>
      <section v-for="g in groups" :key="g.name">
        <h3>{{ g.name }}</h3>
        <dl><template v-for="[name, value] in g.facts" :key="name"><dt>{{ name }}</dt><dd :class="{ missing: value === t('not.provided') }">{{ value }}</dd></template></dl>
      </section>
      <div class="actions"><OfficerLink /></div>
    </div>
  </dialog>
</template>

<style scoped>
dialog { width: min(44rem, calc(100vw - 2rem)); }
dialog > div { display: grid; gap: var(--s5); }
header { margin: 0; }
.title { display: flex; align-items: center; gap: var(--s4); }
section { display: grid; gap: var(--s2); }
h3 { font-size: 1.05rem; }
dl, li { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 0 var(--s4); }
ul { padding: 0; list-style: none; }
dt, dd, li { padding: 8px 0; border-top: 1px solid var(--line); }
dt { color: var(--ink-2); }
.missing { color: var(--ink-3); }
</style>
