<script setup lang="ts">
import type { Needs, Recommendation, Requirement } from '~/types/api'

const props = defineProps<{ reply: Recommendation; busy: boolean }>()
const emit = defineEmits<{ change: [needs: Needs] }>()
const { t } = useLanguage()
const editor = useTemplateRef('editor')
const lift = computed(() => props.reply.requirements.find((r) => r.state === 'assumed'))
const checked = computed(() => props.reply.requirements.filter((r) => r.state !== 'assumed'))

const FIELD: Record<string, keyof Needs> = { setting: 'setting', payload: 'min_payload_kg', runtime: 'min_runtime_hours', lift: 'lift_required', budget: 'max_budget_rm', lead_time: 'max_lead_time_weeks' }
/** The last purpose cannot be removed, because nothing would be left to match. */
const removable = (r: Requirement) => r.key !== 'purpose' || props.reply.requirements.filter((x) => x.key === 'purpose').length > 1

function remove(r: Requirement) {
  const needs = JSON.parse(JSON.stringify(props.reply.needs)) as Needs
  if (r.key === 'purpose') needs.tags = needs.tags.filter((tag) => !r.tags.includes(tag))
  else if (r.key === 'languages') needs.languages = []
  else if (r.key === 'unsupported') needs.unsupported = needs.unsupported.filter((u) => u !== r.label)
  else Object.assign(needs, { [FIELD[r.key]!]: null })
  needs.preferences = needs.preferences.filter((p) => p !== r.key)
  emit('change', needs)
}
const answerLift = (needed: boolean) => emit('change', { ...props.reply.needs!, assumed: [], lift_required: needed || null })
</script>

<template>
  <section class="panel" aria-labelledby="understood-title">
    <header>
      <h2 id="understood-title">{{ t('find.understood') }}</h2>
      <button class="compact no-print" :disabled="busy" @click="editor!.open(reply.needs!)"><AppIcon name="edit" :size="17" />{{ t('find.edit') }}</button>
    </header>
    <p class="request"><span class="hint">{{ t('find.request') }}:</span> {{ reply.request }}</p>
    <ul :lang="reply.language">
      <li v-for="r in checked" :key="r.label">
        <span>{{ r.label }}<span v-if="r.state === 'preferred'" class="hint"> ({{ t('find.wish') }})</span></span>
        <button v-if="removable(r)" class="no-print" :disabled="busy" :aria-label="t('find.remove', { label: r.label })" @click="remove(r)"><AppIcon name="close" :size="16" /></button>
      </li>
    </ul>
    <div v-if="lift" class="notice warn assumption">
      <p><strong>{{ t('find.assumed', { basis: lift.basis ?? '' }) }}</strong> {{ t('find.assumed.note') }}</p>
      <div class="actions no-print">
        <button class="compact" :disabled="busy" @click="answerLift(true)">{{ t('find.assumed.yes') }}</button>
        <button class="compact" :disabled="busy" @click="answerLift(false)">{{ t('find.assumed.no') }}</button>
      </div>
    </div>
    <FindRequirementEditor ref="editor" @apply="emit('change', $event)" />
  </section>
</template>

<style scoped>
.panel { display: grid; gap: var(--s3); }
header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--s2) var(--s4); }
h2 { font-size: 1.15rem; }
.request { white-space: pre-line; overflow-wrap: anywhere; }
ul { display: flex; flex-wrap: wrap; gap: var(--s2); padding: 0; list-style: none; }
li { display: inline-flex; align-items: center; min-height: 36px; padding-left: 12px; font-size: .95rem; font-weight: 600; background: var(--sunken); border: 1px solid var(--line-control); border-radius: var(--radius-control); }
li > span { padding: 5px 12px 5px 0; }
li button { width: 34px; min-height: 34px; padding: 0; background: none; border: 0; border-left: 1px solid var(--line-control); border-radius: 0; }
</style>
