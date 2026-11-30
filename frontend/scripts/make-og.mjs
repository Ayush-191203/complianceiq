// Render the 1280x640 social preview image: node scripts/make-og.mjs
import { chromium } from '@playwright/test';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const here = dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1280, height: 640 } });
await p.goto(pathToFileURL(resolve(here, 'og.html')).href);
await p.waitForTimeout(500);
await p.screenshot({ path: resolve(here, '../static/og.png') });
await b.close();
console.log('static/og.png');
