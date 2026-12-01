// Renders each diagram SVG to a one-page vector PDF and a 2x PNG with the project's Playwright.
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(new URL("../../frontend/package.json", import.meta.url))("playwright");

const browser = await chromium.launch();
try {
  for (const name of ["architecture", "loop"]) {
    const svg = await readFile(new URL(`${name}.svg`, import.meta.url), "utf8");
    const [width, height] = svg.match(/viewBox="0 0 (\d+) (\d+)"/).slice(1).map(Number);
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
    await page.setContent(`<style>html,body{margin:0}svg{display:block}</style>${svg}`);
    await page.evaluate(() => document.fonts.ready);
    const path = (extension) => fileURLToPath(new URL(`${name}.${extension}`, import.meta.url));
    await page.screenshot({ path: path("png") });
    await page.pdf({ path: path("pdf"), width: `${width}px`, height: `${height}px`, printBackground: true });
    await page.close();
    console.log("wrote", name);
  }
} finally {
  await browser.close();
}
