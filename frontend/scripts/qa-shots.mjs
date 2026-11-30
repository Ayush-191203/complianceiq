// Visual QA screenshots (3D forced on via SwiftShader). node scripts/qa-shots.mjs <baseUrl> <outDir> [desktop|all]
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';

const [base = 'http://localhost:4174', out = './qa', which = 'all'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({
	args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
});
const errors = [];
const configs = [
	['dark', 1440, 900, 'd'],
	['light', 1440, 900, 'l'],
	['dark', 390, 844, 'm']
].filter((c) => which === 'all' || (which === 'desktop' && c[1] > 600));
const waitCanvas = (p) =>
	p
		.waitForFunction(() => [...document.querySelectorAll('canvas')].some((c) => c.classList.contains('opacity-100')), null, { timeout: 45000 })
		.catch(() => {});

for (const [theme, w, h, tag] of configs) {
	const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme });
	await ctx.addInitScript((t) => {
		localStorage.setItem('theme', t);
		localStorage.setItem('force3d', '1');
	}, theme);
	const p = await ctx.newPage();
	p.on('pageerror', (e) => errors.push(e.message));
	p.on('console', (m) => m.type() === 'error' && errors.push(m.text()));

	await p.goto(`${base}/`);
	await p.waitForLoadState('load');
	await p.mouse.move(w * 0.75, h * 0.4);
	await waitCanvas(p);
	await p.waitForTimeout(2500);
	await p.screenshot({ path: `${out}/home-${tag}.png` });
	await p.screenshot({ path: `${out}/home-full-${tag}.png`, fullPage: true });

	await p.goto(`${base}/analysis/demo`);
	await p.getByRole('tab', { name: 'Gap matrix' }).waitFor();
	await p.waitForTimeout(800);
	await p.screenshot({ path: `${out}/matrix-${tag}.png` });
	await p.locator('tbody tr button').first().click();
	await p.waitForTimeout(700);
	await p.screenshot({ path: `${out}/drawer-${tag}.png` });
	await p.keyboard.press('Escape');
	await p.getByRole('tab', { name: 'Obligation graph' }).click();
	await p.mouse.move(w * 0.4, h * 0.6);
	await waitCanvas(p);
	await p.waitForTimeout(2000);
	await p.screenshot({ path: `${out}/graph-${tag}.png` });
	await p.getByRole('tab', { name: 'Remediation' }).click();
	await p.waitForTimeout(500);
	await p.screenshot({ path: `${out}/checklist-${tag}.png` });

	await p.goto(`${base}/analyze`);
	await p.getByRole('heading', { name: /1 · Regulation sections/ }).waitFor({ timeout: 30000 }).catch(() => {});
	await p.waitForTimeout(600);
	await p.screenshot({ path: `${out}/analyze-${tag}.png`, fullPage: tag !== 'm' });
	await ctx.close();
	console.log('done', tag);
}
console.log(errors.length ? errors.slice(0, 6) : 'no page errors');
await browser.close();
