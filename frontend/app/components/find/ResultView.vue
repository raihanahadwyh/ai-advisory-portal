<script setup lang="ts">
import { useCatalogueText } from '~/locales/catalogue'
import type { Needs, Recommendation } from '~/types/api'

const props = defineProps<{ reply: Recommendation; busy: boolean }>()
const emit = defineEmits<{ change: [needs: Needs]; again: [] }>()
const { t } = useLanguage()
const words = useCatalogueText()
const service = useService()
const { day } = useDates()
const details = useTemplateRef('details')
const best = computed(() => props.reply.products[0])
const others = computed(() => props.reply.products.slice(1))
const labels = computed(() => best.value?.criteria.map((c) => c.label) ?? [])
const print = () => window.print()
</script>

<template>
  <div class="result" :lang="reply.language">
    <!-- No match, or no complete match: the reasons come from the checks that ran. -->
    <section v-if="reply.explanation.length" class="notice warn" aria-labelledby="why-title">
      <h2 id="why-title">{{ reply.message }}</h2>
      <ul><li v-for="e in reply.explanation" :key="e.text">{{ e.text }}</li></ul>
      <div class="actions no-print">
        <button v-if="reply.relaxed" class="compact" :disabled="busy" @click="emit('change', reply.relaxed)">{{ t('find.relax') }}</button>
      </div>
    </section>

    <template v-if="best">
      <p class="notice warn safety">{{ t('find.safety') }}</p>

      <article class="panel best">
        <ProductPicture :category="best.category" />
        <div class="summary">
          <StatusBadge :tone="matchTone[best.match]">{{ t(best.match === 'exact' ? 'find.best' : 'find.closest') }}, {{ t(`find.${best.match as 'exact'}`).toLowerCase() }}</StatusBadge>
          <h2>{{ best.name }}</h2>
          <p class="muted">{{ words.category(best.category) }}. {{ words.use(best) }}.</p>
          <p><strong>{{ best.headline }}</strong></p>
          <p>{{ best.reason }}</p>
        </div>
        <dl><div><dt>{{ t('find.price') }}</dt><dd>{{ best.price }}</dd></div><div><dt>{{ t('find.lead') }}</dt><dd>{{ t('find.weeks', { n: best.lead_time_weeks }) }}</dd></div></dl>
        <!-- With several products, the table below shows the same checks for all of them. -->
        <section v-if="!others.length" class="checks" :aria-label="t('find.why')">
          <h3>{{ t('find.why') }}</h3>
          <ul><li v-for="c in best.criteria" :key="c.label"><span>{{ c.label }}<span v-if="c.preferred" class="hint"> ({{ t('find.wish') }})</span></span><FindCheckMark :result="c.result" :detail="c.detail" /></li></ul>
        </section>
        <button class="no-print" :aria-label="t('find.details.of', { name: best.name })" @click="details!.open(best)">{{ t('find.details') }}</button>
      </article>

      <section v-if="others.length" class="compare">
        <h2>{{ t('find.compare') }}</h2>
        <div class="table wide" tabindex="0" role="region" :aria-label="t('find.compare')">
          <table>
            <thead><tr><th scope="col">{{ t('find.criterion') }}</th><th v-for="p in reply.products" :key="p.id" scope="col">{{ p.name }}</th></tr></thead>
            <tbody>
              <tr><th scope="row">{{ t('find.match') }}</th><td v-for="p in reply.products" :key="p.id"><StatusBadge :tone="matchTone[p.match]">{{ t(`find.${p.match as 'exact'}`) }}</StatusBadge><p v-if="p !== best" class="gap">{{ p.headline }}</p></td></tr>
              <tr v-for="(label, i) in labels" :key="label"><th scope="row">{{ label }}</th><td v-for="p in reply.products" :key="p.id"><FindCheckMark :result="p.criteria[i]!.result" :detail="p.criteria[i]!.detail" /></td></tr>
              <tr><th scope="row">{{ t('facts.use') }}</th><td v-for="p in reply.products" :key="p.id">{{ words.use(p) }}</td></tr>
              <tr><th scope="row">{{ t('find.price') }}</th><td v-for="p in reply.products" :key="p.id">{{ p.price }}</td></tr>
              <tr><th scope="row">{{ t('find.lead') }}</th><td v-for="p in reply.products" :key="p.id">{{ t('find.weeks', { n: p.lead_time_weeks }) }}</td></tr>
              <tr class="no-print"><td /><td v-for="p in reply.products" :key="p.id"><button class="compact" :aria-label="t('find.details.of', { name: p.name })" @click="details!.open(p)">{{ t('find.details') }}</button></td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <div class="notes">
      <section v-if="reply.not_checked.length">
        <h2>{{ t('find.unchecked') }}</h2>
        <p>{{ t('find.unchecked.text') }}</p>
        <ul><li v-for="item in reply.not_checked" :key="item">{{ item }}</li></ul>
      </section>
      <section v-if="reply.considered.length">
        <h2>{{ t('find.considered') }}</h2>
        <p v-if="best">{{ t('find.count.fewer') }}</p>
        <ul><li v-for="c in reply.considered" :key="c.id"><strong>{{ c.name }}</strong> ({{ words.category(c.category) }}): {{ c.reason }}</li></ul>
      </section>
    </div>

    <p class="muted">{{ t('ai.notice.find') }} <template v-if="service">{{ t('find.neutral', { date: day(service.catalogue_loaded_on) }) }}</template> <NuxtLink to="/how-we-match">{{ t('footer.match') }}</NuxtLink></p>
    <div class="actions no-print">
      <button v-if="best" @click="print"><AppIcon name="print" :size="18" />{{ t('find.print') }}</button>
      <OfficerLink />
      <button @click="emit('again')">{{ t('find.again') }}</button>
    </div>
    <ResultFeedback :reference="reply.reference" />
    <FindProductDetails ref="details" />
  </div>
</template>

<style scoped>
.result { display: grid; gap: var(--s5); }
.result h2 { font-size: 1.2rem; }
.notice ul { padding-left: 1.2rem; }
.notice .actions:empty { display: none; }
.safety { font-weight: 600; }
.best { display: grid; grid-template-columns: auto minmax(0, 1fr) minmax(12rem, auto); gap: var(--s4) var(--s5); border: 2px solid var(--accent); }
.summary { display: grid; gap: var(--s2); }
.best h2 { font-size: 1.6rem; letter-spacing: -.02em; }
.best dl { display: grid; align-content: start; gap: var(--s3); }
.best dt { font-size: .95rem; color: var(--ink-2); }
.best dd { font-size: 1.12rem; font-weight: 700; }
.checks { grid-column: 1 / -1; display: grid; gap: var(--s1); }
h3 { font-size: 1.02rem; }
.checks ul { padding: 0; list-style: none; }
.checks li { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.3fr); gap: var(--s4); padding: 9px 0; border-top: 1px solid var(--line); }
.best > button { grid-column: 1 / -1; justify-self: start; }
.compare { display: grid; gap: var(--s3); }
table { min-width: 42rem; }
thead th { font-size: 1rem; color: var(--ink); }
tbody th { width: 24%; font-weight: 600; }
.gap { margin-top: var(--s2); font-size: .95rem; }
.notes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); gap: var(--s5) var(--s6); }
.notes section { display: grid; gap: var(--s2); align-content: start; }
.notes h2 { font-size: 1.05rem; }
.notes ul { padding-left: 1.2rem; }
@media (max-width: 52rem) { .best { grid-template-columns: auto minmax(0, 1fr); } .best dl { grid-column: 1 / -1; grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr)); } }
@media (max-width: 34rem) { .best { grid-template-columns: minmax(0, 1fr); } .checks li { grid-template-columns: minmax(0, 1fr); gap: 2px; } }
</style>
