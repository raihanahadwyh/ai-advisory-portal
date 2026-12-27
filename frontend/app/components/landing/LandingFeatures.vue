<script setup lang="ts">
// The examples are fixed text. The answer was checked against PDF page 8 of the cited guideline, and the product
// facts come from data/catalogue.csv. Update them if either source changes.
const cards = [
  { shape: 'delivery', match: 'Exact match', name: 'CarryBot M3', text: 'Medicine and specimen delivery in hospitals. Uses lifts.', price: 'RM80,000 to RM120,000' },
  { shape: 'delivery', match: 'Partial match', name: 'CarryBot L6', text: 'Uses lifts, but designed for heavy linen and supplies.', price: 'RM150,000 to RM220,000' },
  { shape: 'delivery', match: 'Partial match', name: 'TrayRunner S', text: 'Designed for food trays. Does not use lifts.', price: 'RM35,000 to RM50,000' },
] as const
const active = ref('')
</script>

<template>
  <div class="features">
    <section id="landscape" class="split" aria-labelledby="landscape-title" @pointerenter="active = 'documents'" @pointerleave="active = ''">
      <div class="words">
        <p class="label">AI policy and guidance</p>
        <h2 id="landscape-title">Understand <span class="serif">the landscape.</span></h2>
        <p>Explore Malaysia's AI and digital economy policies through authoritative documents, reliable sources and evidence-grounded answers.</p>
      </div>
      <ParticleFigure shape="documents" :count="4200" :turn="-0.6" :active="active === 'documents'" />
    </section>

    <section id="advisory" class="split flip" aria-labelledby="advisory-title">
      <div class="words">
        <p class="label">Intelligent advisory</p>
        <h2 id="advisory-title">Ask better questions. <span class="serif">Get grounded answers.</span></h2>
        <p>Interact with an AI advisory assistant that helps you explore complex topics, understand official guidance and trace answers back to their supporting sources.</p>
      </div>
      <figure class="talk">
        <figcaption class="label">Example conversation</figcaption>
        <p class="asked">What are the key responsible AI principles?</p>
        <div class="reply">
          <AssistantOrb :size="32" />
          <div>
            <p>Malaysia's proposed principles are fairness; reliability, safety and control; privacy and security; inclusiveness; transparency; accountability; and the pursuit of human benefit and happiness. <span class="cite">1</span></p>
            <p class="source"><span class="cite">1</span><span><strong>National Guidelines on AI Governance and Ethics</strong><br>PDF page 8</span></p>
          </div>
        </div>
      </figure>
    </section>

    <section id="technology" aria-labelledby="technology-title">
      <div class="words centre">
        <p class="label">Technology discovery</p>
        <h2 id="technology-title">Find technology that <span class="serif">fits your needs.</span></h2>
        <p>Describe your requirements and discover AI technologies evaluated against your needs, technical constraints and available product information.</p>
      </div>
      <figure class="preview">
        <figcaption>Example need: <strong>Our hospital needs a robot to deliver medicine across 3 floors.</strong></figcaption>
        <div v-for="(card, i) in cards" :key="card.name" class="card" @pointerenter="active = card.name" @pointerleave="active = ''">
          <ParticleFigure :shape="card.shape" :turn="-0.55 + i * 0.5" :active="active === card.name" />
          <p class="match" :class="{ partial: i > 0 }">{{ card.match }}</p>
          <h3>{{ card.name }}</h3>
          <p>{{ card.text }}</p>
          <p class="price">{{ card.price }}</p>
        </div>
      </figure>
    </section>

    <section id="about" aria-labelledby="about-title">
      <div class="words">
        <p class="label">About the portal</p>
        <h2 id="about-title">Built to be <span class="serif">checked.</span></h2>
      </div>
      <dl>
        <div><dt>Evidence first</dt><dd>If the documents don't cover your question, the portal says so instead of guessing.</dd></div>
        <div><dt>Rules choose the products</dt><dd>The AI reads your request and words the reasons. Fixed rules match and rank the 18 products in the catalogue.</dd></div>
        <div><dt>Access by role</dt><dd>Everyone signs in. Only administrators manage documents and read the query log.</dd></div>
        <div><dt>Personal details masked</dt><dd>Identity card numbers, email addresses and phone numbers are masked before a question is sent to the AI or saved.</dd></div>
      </dl>
    </section>

    <section class="last" aria-labelledby="last-title">
      <h2 id="last-title">Make your next AI decision <span class="serif">with confidence.</span></h2>
      <p>Explore trusted information and discover technology suited to your needs.</p>
      <NuxtLink to="/login" class="button primary">Get started <AppIcon name="arrow" /></NuxtLink>
    </section>
  </div>
</template>

<style scoped>
.features { max-width: calc(var(--width) + 2 * var(--s6)); margin: 0 auto; padding: 0 var(--s6); }
section { padding: clamp(4.5rem, 9vw, 7.5rem) 0; border-top: 1px solid var(--line); }
section:first-child { border-top: 0; }
.split { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: var(--s7) var(--s8); align-items: center; }
.flip { grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); }
.flip .words { order: 2; }
.words { display: grid; gap: var(--s5); }
.centre { justify-items: center; max-width: 46rem; margin: 0 auto var(--s7); text-align: center; }
h2 { font-size: clamp(2rem, 4.2vw, 3.3rem); font-weight: 450; line-height: 1.06; letter-spacing: -.04em; }
h2 .serif { font-size: 1.1em; letter-spacing: -.015em; color: var(--accent); }
.words > p:not(.label), .last p { max-width: 34rem; font-size: 1.05rem; color: var(--ink-2); }
.split > .figure { height: 420px; }
figure { margin: 0; }
.talk { display: grid; gap: var(--s5); padding: var(--s6); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-panel); }
.asked { justify-self: end; max-width: 88%; padding: 12px 18px; background: var(--hover); border-radius: 18px 18px 4px 18px; }
.reply { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--s4); }
.reply > div { display: grid; gap: var(--s4); }
.source { display: flex; gap: var(--s3); padding: var(--s3) var(--s4); font-size: .9rem; background: var(--page); border: 1px solid var(--line); border-radius: var(--radius-panel); }
.source strong { font-weight: 600; }
.cite { display: inline-grid; place-items: center; flex: none; width: 23px; height: 23px; font-size: .76rem; font-weight: 700; color: var(--accent); background: var(--hover); border-radius: 5px; }
.preview { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--s5); }
.preview figcaption { grid-column: 1 / -1; text-align: center; color: var(--ink-2); }
.preview strong { font-weight: 600; color: var(--ink); }
.card { display: grid; gap: var(--s2); align-content: start; padding: 0 var(--s5) var(--s5); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-panel); }
.card .figure { width: auto; height: 220px; margin: 0 calc(-1 * var(--s5)) var(--s4); background-color: var(--page); border-bottom: 1px solid var(--line); }
.card p { color: var(--ink-2); }
.card .match { font-size: var(--text-label); font-weight: 700; letter-spacing: .13em; text-transform: uppercase; color: var(--accent); }
.card .match.partial { color: var(--warn); }
.card h3 { font-size: 1.45rem; font-weight: 500; letter-spacing: -.03em; }
.card .price { margin-top: var(--s2); font-size: .92rem; font-weight: 600; color: var(--ink); }
dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); gap: var(--s6); margin-top: var(--s7); }
dt { padding-top: var(--s4); font-weight: 650; border-top: 1px solid var(--accent-2); }
dd { margin-top: var(--s2); color: var(--ink-2); }
.last { display: grid; justify-items: center; gap: var(--s5); text-align: center; }
.last h2 { max-width: 13em; }
.last .button { min-height: 50px; padding: 0 26px; }
@media (max-width: 58rem) { .split, .flip { grid-template-columns: minmax(0, 1fr); } .flip .words { order: 0; } .split > .figure { height: 320px; } .preview { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 40rem) { .features { padding: 0 var(--s4); } .talk { padding: var(--s4); } .reply { grid-template-columns: minmax(0, 1fr); } }
</style>
