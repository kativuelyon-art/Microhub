// Render the SVG to a PNG preview and a vector PDF using the pre-installed Chromium.
// The sheet is 460 x 683 mm: the 400 x 550 mm bag plus dimension lines and the Safpack info table.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const W = 460, H = 683, PX = 2;   // mm, preview px per mm
(async () => {
  const dir = __dirname;
  const raw = fs.readFileSync(path.join(dir, 'shasha_roller_meal_10kg.svg'), 'utf8');
  const svg = raw.replace(`width="${W}mm" height="${H}mm"`, `width="${W * PX}" height="${H * PX}"`);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: W * PX, height: H * PX }, deviceScaleFactor: 2 });
  await page.setContent(`<html><body style="margin:0">${svg}</body></html>`);
  await page.screenshot({ path: path.join(dir, 'shasha_roller_meal_10kg_preview.png') });
  await page.setContent(`<html><head><style>@page{size:${W}mm ${H}mm;margin:0}body{margin:0}</style></head><body>${raw}</body></html>`);
  await page.pdf({ path: path.join(dir, 'shasha_roller_meal_10kg.pdf'), width: `${W}mm`, height: `${H}mm`, printBackground: true });
  await browser.close();
  console.log('rendered');
})();
