import { chromium } from "playwright";

const htmlPath = "/Users/fangyuan/Documents/New project/outputs/20260423_region_market_bubble_quadrant/region_market_bubble_quadrant.html";
const pngPath = "/Users/fangyuan/Documents/New project/outputs/20260423_region_market_bubble_quadrant/region_market_bubble_quadrant.png";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 820 }, deviceScaleFactor: 2 });

await page.goto(`file://${htmlPath}`, { waitUntil: "networkidle", timeout: 60000 });
await page.waitForFunction(() => window.__chartReady === true, { timeout: 60000 });
await page.locator("#chart").screenshot({ path: pngPath });

await browser.close();
console.log(pngPath);
