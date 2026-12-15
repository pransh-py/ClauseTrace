const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { readFileSync } = require('node:fs');
const { join, resolve } = require('node:path');
const { pathToFileURL } = require('node:url');

async function verify(folder) {
  const load = key => JSON.parse(readFileSync(join(folder, 'public', key + '.json'), 'utf8'));
  const summary = load('summary');
  const ctx = load('context');
  const dense = summary.comparisons['graph-minus-dense'];
  const hybrid = summary.comparisons['graph-minus-hybrid'];
  const counts = {
    all: summary.reference_rows,
    wins: dense.wins, losses: dense.losses,
    graphWins: hybrid.wins, hybrid: hybrid.losses,
    gained: ctx.evidence_gained, lost: ctx.evidence_lost, edges: ctx.graph_augmented,
  };
  const browser = await chromium.launch({ channel: process.env.CT_BROWSER || 'chrome' });
  try {
    for (const width of [1440, 390, 320]) {
      const page = await browser.newPage({ viewport: {width, height: 900} });
      const errors = [];
      page.on('pageerror', err => errors.push(err.message));
      page.on('request', req => { if (!req.url().startsWith('file:')) errors.push('Unexpected network request'); });
      await page.goto(pathToFileURL(join(folder, 'inspect-local.html')).href);
      for (const [filter, count] of Object.entries(counts)) {
        await page.selectOption('#filter', filter);
        assert.equal(await page.locator('#which option').count(), count, filter);
        if (count > 1) {
          await page.click('#next');
          assert.match(await page.locator('#key').textContent(), /2 of /);
          await page.click('#prev');
        }
        if (count > 0) {
          const change = page.locator('#detail > details').nth(1);
          await change.locator('summary').click();
          if (['gained','lost'].includes(filter)) {
            assert.match(await change.innerText(), /Gold evidence/);
          }
          assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), filter+' overflow at '+width);
          assert.equal(await page.locator('article').count(),3);
        }
      }
      assert.deepEqual(errors, []);
      console.log(summary.split, width, 'all eight filter counts match the ledger');
      await page.close();
    }
  } finally {
    await browser.close();
  }
}

verify(resolve(process.argv[2])).catch(error => { console.error(error); process.exitCode = 1; });
