import { chromium } from 'playwright';

const queries = [
  'PPT图表篇 自由的晶体',
  '合集 PPT图表篇 自由的晶体',
  '【PPT图表篇】 1.开篇 自由的晶体',
  '商业顾问的PPT 图表篇 自由的晶体'
];

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36' });
for (const q of queries) {
  const url = 'https://search.bilibili.com/all?keyword=' + encodeURIComponent(q);
  console.log('\nQUERY:', q);
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(5000);
    console.log('title:', await page.title());
    const items = await page.evaluate(() => Array.from(document.querySelectorAll('a[href]')).slice(0, 80).map(a => ({ text: (a.innerText || a.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 120), href: a.href })).filter(x => x.text || /video|space|playlist|list|medialist/.test(x.href)));
    for (const it of items.slice(0, 30)) console.log('-', it.text, '=>', it.href);
  } catch (e) {
    console.log('ERR', e.message);
  }
}
await browser.close();
