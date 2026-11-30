// End-to-end smoke test against the deployed site (real LLM).
//   node scripts/smoke-live.mjs https://complianceiq-fln3.onrender.com [outDir]
import { chromium } from '@playwright/test';

const [base, out = '.'] = process.argv.slice(2);
if (!base) throw new Error('usage: smoke-live.mjs <siteUrl> [outDir]');
const t0 = Date.now();
const log = (m) => console.log(`${((Date.now() - t0) / 1000).toFixed(1).padStart(6)}s  ${m}`);
const errors = [];
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 200)));
page.on('pageerror', (e) => errors.push(e.message));

// 1. landing + demo (static, instant)
await page.goto(base);
await page.getByRole('heading', { name: /Prove compliance/ }).waitFor();
log('landing OK');
await page.goto(`${base}/analysis/demo`);
await page.getByRole('tab', { name: 'Gap matrix' }).waitFor({ timeout: 30000 });
const rows = await page.locator('tbody tr button').count();
await page.locator('tbody tr button').first().click();
await page.getByRole('dialog').waitFor();
log(`demo OK: ${rows} matrix rows, evidence drawer opens`);
await page.keyboard.press('Escape');

// 2. live analysis of one GDPR article through the UI
await page.goto(`${base}/analyze`);
await page.getByRole('heading', { name: /1 · Regulation sections/ }).waitFor({ timeout: 150000 });
// clear the preset's section selection (one pass in the page; policies stay selected)
await page.evaluate(() => {
	for (const label of document.querySelectorAll('label')) {
		const cb = label.querySelector('input[type=checkbox]');
		if (cb?.checked && /^(Article|Section) \d+/.test(label.textContent?.trim() ?? '')) cb.click();
	}
});
await page.getByLabel(/Article 33 — Notification of a personal data breach/).check();
const start = page.getByRole('button', { name: /Analyze 1 section/ });
await start.waitFor();
await page.waitForFunction(() => {
	const b = [...document.querySelectorAll('button')].find((x) => /Analyze 1 section/.test(x.textContent ?? ''));
	return b && !b.disabled;
}, null, { timeout: 120000 });
await start.click();
log('live analysis started');
await page.waitForURL(/\/analysis\/[a-f0-9]{12}$/, { timeout: 420000 });
await page.getByRole('tab', { name: 'Gap matrix' }).waitFor({ timeout: 30000 });
const live = await page.locator('tbody tr button').count();
const header = await page.locator('header .chip.font-mono').first().innerText();
log(`live analysis done: ${live} obligations · ${header}`);
await page.screenshot({ path: `${out}/live-ciq.png` });
await browser.close();
log(errors.length ? `console errors:\n  ${errors.join('\n  ')}` : 'no console errors');
process.exit(errors.length ? 1 : 0);
