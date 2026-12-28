#!/usr/bin/env node
/**
 * Inspect a Marp-generated HTML deck in headless Chromium for:
 *  - Vertical and horizontal slide overflow (normalized to CSS layout pixels)
 *  - Clipped child elements (code blocks, tables, images)
 *  - Broken <img> elements (naturalWidth === 0)
 *
 * Usage: node check_overflow.mjs <deck.html>
 * Outputs JSON to stdout.
 */

import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import puppeteer from "puppeteer-core";

const htmlPath = process.argv[2];
if (!htmlPath) {
  console.error("Usage: node check_overflow.mjs <deck.html>");
  process.exit(2);
}

const absPath = path.resolve(htmlPath);
if (!fs.existsSync(absPath)) {
  console.error(`File not found: ${absPath}`);
  process.exit(2);
}

const executablePath =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  process.env.CHROME_PATH ||
  "/usr/bin/chromium";

const browser = await puppeteer.launch({
  executablePath,
  headless: true,
  args: [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--font-render-hinting=none",
  ],
});

try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 720, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(absPath).href, { waitUntil: "networkidle0" });
  await page.evaluate(async () => {
    await document.fonts.ready;
  });

  const report = await page.evaluate(() => {
    const sections = Array.from(document.querySelectorAll("section"));
    const results = [];

    for (let idx = 0; idx < sections.length; idx++) {
      const sec = sections[idx];
      const slideNum = idx + 1;

      const headingEl = sec.querySelector("h1, h2, h3");
      const heading = headingEl ? headingEl.textContent.trim().slice(0, 80) : "";

      const secRect = sec.getBoundingClientRect();
      const scaleX =
        sec.clientWidth > 0 && secRect.width > 0 ? secRect.width / sec.clientWidth : 1;
      const scaleY =
        sec.clientHeight > 0 && secRect.height > 0 ? secRect.height / sec.clientHeight : 1;
      const style = window.getComputedStyle(sec);
      const padBottom = parseFloat(style.paddingBottom) || 0;

      // Direct scroll overflow on <section> (already in CSS layout pixels)
      let overflowY = Math.max(0, Math.round(sec.scrollHeight - sec.clientHeight));
      let overflowX = Math.max(0, Math.round(sec.scrollWidth - sec.clientWidth));

      // Also check visible children overflowing the slide box or footer zone
      const clippedElements = [];
      const footerEl = sec.querySelector("footer");
      const footerTop = footerEl ? footerEl.getBoundingClientRect().top : secRect.bottom - 18 * scaleY;

      const children = sec.querySelectorAll(
        "h1, h2, h3, p, ul, ol, pre, table, blockquote, img, .callout, .diagram"
      );
      for (const el of children) {
        if (el.closest("header, footer")) continue;
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) continue;

        const bottomExcess = Math.round((r.bottom - secRect.bottom) / scaleY);
        const rightExcess = Math.round((r.right - secRect.right) / scaleX);
        const footerOverlap =
          footerEl && r.bottom > footerTop + 2 * scaleY && r.bottom <= secRect.bottom
            ? Math.round((r.bottom - footerTop) / scaleY)
            : 0;

        if (bottomExcess > 2) {
          overflowY = Math.max(overflowY, bottomExcess);
          clippedElements.push(`${el.tagName.toLowerCase()} (+${bottomExcess}px bottom)`);
        } else if (footerOverlap > 4 && padBottom > 0) {
          clippedElements.push(`${el.tagName.toLowerCase()} (overlaps footer by ${footerOverlap}px)`);
        }

        if (rightExcess > 2) {
          overflowX = Math.max(overflowX, rightExcess);
          clippedElements.push(`${el.tagName.toLowerCase()} (+${rightExcess}px right)`);
        }

        if (el.tagName === "PRE") {
          const preOverflowX = Math.round(el.scrollWidth - el.clientWidth);
          if (preOverflowX > 4) {
            overflowX = Math.max(overflowX, preOverflowX);
            clippedElements.push(`pre (+${preOverflowX}px horizontal code clip)`);
          }
        }
      }

      // Check broken images
      const brokenImages = [];
      for (const img of sec.querySelectorAll("img")) {
        if (!img.complete || img.naturalWidth === 0) {
          brokenImages.push(img.getAttribute("src") || "(empty src)");
        }
      }

      // Use textContent (not innerText, which returns "" on Marp Bespoke's visibility:hidden slides)
      const cloned = sec.cloneNode(true);
      for (const ignored of cloned.querySelectorAll("style, script, header, footer")) {
        ignored.remove();
      }
      const textLen = (cloned.textContent || "").trim().length;
      const hasVisual = sec.querySelector("img, svg") !== null;
      const isEmpty = textLen === 0 && !hasVisual;

      results.push({
        slide: slideNum,
        heading,
        overflow_y_px: overflowY > 2 ? overflowY : 0,
        overflow_x_px: overflowX > 2 ? overflowX : 0,
        clipped: Array.from(new Set(clippedElements)),
        broken_images: brokenImages,
        empty: isEmpty,
      });
    }

    return {
      slide_count: sections.length,
      slides: results,
    };
  });

  process.stdout.write(JSON.stringify(report, null, 2) + "\n");
} finally {
  await browser.close();
}
