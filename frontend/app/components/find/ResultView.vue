<script setup lang="ts">
import { useCatalogueText } from '~/locales/catalogue'
import type { Needs, Recommendation } from '~/types/api'

const props = defineProps<{ reply: Recommendation; busy: boolean }>()
const emit = defineEmits<{ change: [needs: Needs]; print: [] }>()
const { t } = useLanguage()
const { moment } = useDates()
const words = useCatalogueText()
const details = useTemplateRef('details')
const labels = computed(() => props.reply.products[0]?.criteria.map((c) => c.label) ?? [])
const review = useTemplateRef('review')
const comparison = useTemplateRef<HTMLElement>('comparison')
const comparing = ref(false)
const weeks = (n: number | null) => (n === null ? t('not.provided') : t('find.weeks', { n }))
async function compare() {
  comparing.value = !comparing.value
  await nextTick()
  comparison.value?.scrollIntoView({ block: 'nearest' })
}
</script>

<template>
  <div class="result">
    <p v-if="reply.saved_at" class="notice warn">{{ t('saved.need', { date: moment(reply.saved_at) }) }}</p>
    <p v-if="reply.lead">{{ reply.lead }} {{ t('find.three') }}</p>
    <FindRequirementReview ref="review" :reply="reply" :busy="busy" @change="emit('change', $event)" />
    <!-- Shown only when something is not met. The reasons come from the checks that ran. -->
    <section v-if="reply.message" class="notice warn" aria-labelledby="why-title">
      <h2 id="why-title">{{ reply.message }}</h2>
      <ul v-if="reply.explanation.length"><li v-for="e in reply.explanation" :key="e.text">{{ e.text }}</li></ul>
      <div v-if="reply.relaxed" class="actions no-print">
        <button class="compact" :disabled="busy" @click="emit('change', reply.relaxed)">{{ t('find.relax', { list: reply.relaxed_without.join('; ') }) }}</button>
      </div>
    </section>

    <section class="top" aria-labelledby="top-title">
      <h2 id="top-title">{{ t('find.top') }}</h2>
      <!-- The server decides the order, the labels, the counts and the gaps. AI only words the reason. -->
      <ol>
        <li v-for="(p, i) in reply.products" :key="p.id" class="panel" :class="i ? 'other' : 'best'">
          <ProductPicture v-if="!i" :category="p.category" />
          <div class="summary">
            <StatusBadge :tone="matchTone[p.match]">{{ t(`find.${p.match}`) }}</StatusBadge>
            <h3>{{ i + 1 }}. {{ p.name }}</h3>
            <p class="muted">{{ words.category(p.category) }}. {{ words.use(p) }}.</p>
            <p><strong>{{ p.count }}.</strong> {{ p.reason }}</p>
            <p><strong>{{ t('find.gap') }}:</strong> {{ p.gap ?? t('find.gap.none') }}.</p>
          </div>
          <dl><div><dt>{{ t('find.price') }}</dt><dd>{{ p.price }}</dd></div><div><dt>{{ t('find.lead') }}</dt><dd>{{ weeks(p.lead_time_weeks) }}</dd></div></dl>
          <section v-if="!i" class="checks" :aria-label="t('find.why')">
            <h4>{{ t('find.why') }}</h4>
            <ul><li v-for="c in p.criteria" :key="c.label"><span>{{ c.label }}<span v-if="c.preferred" class="hint"> ({{ t('find.wish') }})</span></span><FindCheckMark :result="c.result" :detail="c.detail" /></li></ul>
          </section>
          <button class="compact no-print" :aria-label="t('find.details.of', { name: p.name })" @click="details!.open(p)">{{ t('find.details') }}</button>
        </li>
      </ol>
    </section>

    <p class="muted note">{{ t('find.note') }} <NuxtLink to="/how-we-match">{{ t('footer.match') }}</NuxtLink></p>

    <div class="actions no-print">
      <button class="compact" :disabled="busy" @click="review!.edit()"><AppIcon name="edit" :size="17" />{{ t('find.edit') }}</button>
      <button class="compact" :aria-expanded="comparing" @click="compare">{{ t('find.compare') }}</button>
      <button class="compact" @click="emit('print')"><AppIcon name="print" :size="17" />{{ t('find.print') }}</button>
      <OfficerLink />
    </div>
    <div v-if="comparing" ref="comparison" class="table wide no-print" tabindex="0" role="region" :aria-label="t('find.compare')">
      <table>
        <thead><tr><th scope="col">{{ t('find.criterion') }}</th><th v-for="p in reply.products" :key="p.id" scope="col">{{ p.name }}</th></tr></thead>
        <tbody>
          <tr v-for="(label, i) in labels" :key="label"><th scope="row">{{ label }}</th><td v-for="p in reply.products" :key="p.id"><FindCheckMark :result="p.criteria[i]!.result" :detail="p.criteria[i]!.detail" /></td></tr>
          <tr><th scope="row">{{ t('find.price') }}</th><td v-for="p in reply.products" :key="p.id">{{ p.price }}</td></tr>
          <tr><th scope="row">{{ t('find.lead') }}</th><td v-for="p in reply.products" :key="p.id">{{ weeks(p.lead_time_weeks) }}</td></tr>
        </tbody>
      </table>
    </div>

    <ResultFeedback :reference="reply.reference" />
    <FindProductDetails ref="details" />
  </div>
</template>

<style scoped>
.result, .top { display: grid; gap: var(--s5); }
.result { animation: arrive var(--calm); }
.top { gap: var(--s3); }
h2 { font-size: 1.2rem; }
.notice ul { padding-left: 1.2rem; }
ol { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--s4); padding: 0; list-style: none; }
ol > li { display: grid; align-content: start; gap: var(--s4) var(--s5); }
.best { grid-column: 1 / -1; grid-template-columns: auto minmax(0, 1fr) minmax(12rem, auto); border-color: color-mix(in srgb, var(--accent) 45%, transparent); }
.other { grid-template-rows: 1fr; }
.summary { display: grid; align-content: start; gap: var(--s2); }
h3 { font-size: 1.2rem; }
.best h3 { font-size: 1.6rem; letter-spacing: -.02em; }
dl { display: grid; align-content: start; gap: var(--s3); }
.other dl { grid-template-columns: repeat(2, minmax(0, 1fr)); }
dt { font-size: .95rem; color: var(--ink-2); }
dd { font-weight: 700; }
.best dd { font-size: 1.12rem; }
.checks { grid-column: 1 / -1; display: grid; gap: var(--s1); }
h4 { font-size: 1.02rem; }
.checks ul { padding: 0; list-style: none; }
.checks li { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.3fr); gap: var(--s4); padding: 9px 0; border-top: 1px solid var(--line); }
ol > li > button { grid-column: 1 / -1; justify-self: start; }
.note { max-width: 75ch; }
.table { min-width: 0; scroll-margin: 5.5rem 0 9rem; }
table { min-width: 42rem; }
thead th { font-size: 1rem; color: var(--ink); }
tbody th { width: 24%; font-weight: 600; }
@media (max-width: 52rem) { ol { grid-template-columns: minmax(0, 1fr); } .best { grid-template-columns: auto minmax(0, 1fr); } .best dl { grid-column: 1 / -1; grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr)); } }
@media (max-width: 34rem) { .best { grid-template-columns: minmax(0, 1fr); } .checks li { grid-template-columns: minmax(0, 1fr); gap: 2px; } }
</style>
