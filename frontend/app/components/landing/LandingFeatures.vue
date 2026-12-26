<!-- The examples are fixed text. The answer was checked against PDF page 8 of the cited guideline,
     and the product facts come from data/catalogue.csv. Update them if either source changes. -->
<template>
  <div class="features">
    <section id="documents" aria-labelledby="documents-title">
      <div class="words">
        <h2 id="documents-title">Every statement leads back to a page</h2>
        <p>Answers are drawn only from the official documents loaded in the portal. Each statement names the document and page behind it, and you can open the passage to check.</p>
        <p>If the documents don't cover your question, you're told so.</p>
      </div>
      <figure>
        <figcaption>Example answer</figcaption>
        <p class="asked">What are the seven principles for responsible AI?</p>
        <p>Malaysia's proposed principles are fairness; reliability, safety and control; privacy and security; inclusiveness; transparency; accountability; and the pursuit of human benefit and happiness. <span class="cite">1</span></p>
        <p class="source"><span class="cite">1</span> <span><strong>National Guidelines on AI Governance and Ethics</strong><br>PDF page 8</span></p>
      </figure>
    </section>

    <section id="solutions" class="flip" aria-labelledby="solutions-title">
      <div class="words">
        <h2 id="solutions-title">See what fits, and what doesn't</h2>
        <p>Describe the task in your own words. The portal compares it with a catalogue of 18 robots, kiosks and software products, and shows up to three.</p>
        <p>A fixed set of rules ranks the products, so the AI can't favour one. Partial matches say which requirements they miss.</p>
      </div>
      <figure>
        <figcaption>Example need</figcaption>
        <p class="asked">Our hospital needs a robot to deliver medicine across 3 floors</p>
        <table>
          <thead><tr><th scope="col">Product</th><th scope="col">Uses lifts</th><th scope="col">Price (RM)</th><th scope="col">Match</th></tr></thead>
          <tbody>
            <tr><td>CarryBot M3</td><td>Yes</td><td>80k–120k</td><td class="exact">Exact</td></tr>
            <tr><td>CarryBot L6</td><td>Yes</td><td>150k–220k</td><td>Partial: designed for linen and supplies</td></tr>
            <tr><td>TrayRunner S</td><td>No</td><td>35k–50k</td><td>Partial: designed for food trays, no lift use</td></tr>
          </tbody>
        </table>
      </figure>
    </section>

    <section id="safeguards" class="safeguards" aria-labelledby="safeguards-title">
      <h2 id="safeguards-title">Built for public service use</h2>
      <dl>
        <div><dt>Access by role</dt><dd>Everyone signs in. Only administrators can manage documents and read the query log.</dd></div>
        <div><dt>A record of every request</dt><dd>The log keeps the user, time, question, answer and sources.</dd></div>
        <div><dt>Limits on what it answers</dt><dd>Off-topic, unsafe and personal data requests are politely declined.</dd></div>
        <div><dt>Personal details masked</dt><dd>Identity card numbers, email addresses and phone numbers are masked before a question is saved.</dd></div>
      </dl>
    </section>
  </div>
</template>

<style scoped>
.features { max-width: var(--width); margin: 0 auto; padding: 0 var(--s5); }
section { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); gap: var(--s6) var(--s8); align-items: center; padding: clamp(3rem, 6.5vw, 5.25rem) 0; }
.flip .words { order: 2; }
.flip { grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); }
h2 { font-size: clamp(1.6rem, 3vw, 2.3rem); letter-spacing: -.02em; }
.words { display: grid; gap: var(--s4); }
.words p, dd { color: var(--ink-2); }
figure { display: grid; gap: var(--s4); margin: 0; padding: var(--s6); background: var(--night-2); border: 1px solid var(--line); border-radius: var(--radius-panel); }
figcaption { font-size: var(--text-small); color: var(--ink-2); }
.asked { font-size: 1.15rem; font-weight: 650; line-height: 1.35; }
.source { display: flex; gap: var(--s3); padding-top: var(--s4); font-size: .95rem; border-top: 1px solid var(--line); }
.cite { display: inline-grid; place-items: center; flex: none; width: 24px; height: 24px; font-size: .8rem; font-weight: 700; color: var(--night); background: var(--night-accent); border-radius: 4px; }
th, td { padding: var(--s3) var(--s4) var(--s3) 0; font-size: .95rem; border-color: var(--line); }
td:not(:last-child) { white-space: nowrap; }
th { color: var(--ink-2); background: none; }
.exact { font-weight: 650; color: var(--night-accent); }
.safeguards { grid-template-columns: 1fr; border-top: 1px solid var(--line); }
dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 26rem), 1fr)); gap: var(--s6) var(--s8); }
dt { font-size: 1.1rem; font-weight: 650; }
@media (max-width: 56rem) { section, .flip { grid-template-columns: minmax(0, 1fr); } .flip .words { order: 0; } }
@media (max-width: 40rem) {
  .features { padding: 0 var(--s4); }
  figure { padding: var(--s4); }
  thead { position: absolute; clip-path: inset(50%); }
  tr { display: grid; grid-template-columns: 1fr auto; gap: 0 var(--s4); padding: var(--s3) 0; border-bottom: 1px solid var(--line); }
  td { padding: 2px 0; border: 0; }
  td:first-child { font-weight: 650; }
  td:nth-child(2) { order: 1; }
  td:nth-child(2)::before { content: 'Uses lifts: '; }
  td:nth-child(4) { grid-column: 1 / -1; order: 2; }
}
</style>
