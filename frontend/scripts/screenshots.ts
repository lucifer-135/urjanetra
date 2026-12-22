/**
 * Captures the submission screenshots (DESIGN.md section 12) from a running demo.
 *
 *   npm run screenshots -- [demo URL] [output folder]
 *
 * The demo's state is shared by everyone who opens it, so the script resets it before and after.
 * Screenshots 9, 14 and 16 need Live mode, because 9 and 14 show a real reply; they are taken
 * last, before the final reset.
 *
 * The "Simulated data" notice scrolls with the page, so a screen whose subject is below the fold
 * is taken in a taller window instead of scrolled (`showAll`).
 */
import { chromium, expect, type Browser, type Locator, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";

type Role = "owner" | "supervisor" | "operator";
type Shot = {
  file: string;
  day: number;
  // Plant time; the demo's own landing time (day 66) is 10:30.
  time: string;
  path: string;
  role: Role;
  mobile?: boolean;
  // The element that must be fully in the image.
  showAll?: (page: Page) => Locator;
  prepare?: (page: Page) => Promise<void>;
};

const DESKTOP = { width: 1920, height: 1080 };
const MOBILE = { width: 390, height: 844 };
// Room for the demo dock (and on phones the tab bar) fixed at the bottom of the window.
const DESKTOP_BOTTOM_PX = 88;
const MOBILE_BOTTOM_PX = 120;
const MAX_FIT_PASSES = 4;
// A free Render service can take about a minute to wake up.
const WAKE_TIMEOUT_MS = 120_000;

const baseUrl = (process.argv[2] ?? "https://urjanetra.onrender.com").replace(/\/$/, "");
const outDir = process.argv[3] ?? join("..", "docs", "submission", "screenshots");

const storyShots: Shot[] = [
  { file: "01-overview-day66.png", day: 66, time: "10:30", path: "/overview", role: "supervisor" },
  // The holding-time target (recommendation 2) waits for approval until 10:30 on day 29.
  {
    file: "02-approvals-day29.png",
    day: 29,
    time: "09:00",
    path: "/approvals?id=2",
    role: "supervisor",
  },
  // Day 32's plan is made at 18:00 on day 31.
  {
    file: "03-melting-plan-day31.png",
    day: 31,
    time: "19:00",
    path: "/melting-plan",
    role: "supervisor",
    showAll: (page) => page.getByRole("table", { name: "Limits and smallest margins" }),
  },
  // The furnaces dwarf the compressor, so they are switched off to show the air step at 14:20.
  {
    file: "04-energy-day38.png",
    day: 38,
    time: "18:00",
    path: "/energy",
    role: "supervisor",
    prepare: async (page) => {
      await page
        .getByRole("group", { name: "Load groups shown" })
        .getByRole("button", { name: "Furnaces" })
        .click();
      await settle(page);
    },
  },
  { file: "05-furnace-day36.png", day: 36, time: "18:00", path: "/furnace", role: "supervisor" },
  {
    file: "06-machines-day66.png",
    day: 66,
    time: "10:30",
    path: "/machines",
    role: "supervisor",
    showAll: (page) => page.getByRole("article", { name: /Sand mixer/ }).getByLabel("Health score"),
  },
  { file: "07-savings-day90.png", day: 90, time: "18:00", path: "/savings", role: "owner" },
  {
    file: "08-savings-day112.png",
    day: 112,
    time: "23:45",
    path: "/savings",
    role: "owner",
    showAll: (page) =>
      page.getByRole("heading", { name: "How accurate is the baseline?" }).locator(".."),
  },
  {
    file: "10-alerts-english-day29.png",
    day: 29,
    time: "09:00",
    path: "/alerts",
    role: "supervisor",
  },
  // The supervisor rejects the unusual-load recommendation (35) at 09:00 on day 56.
  {
    file: "11-approvals-decided-day56.png",
    day: 56,
    time: "12:00",
    path: "/approvals?id=35",
    role: "supervisor",
  },
  {
    file: "12-demo-dock-day1.png",
    day: 1,
    time: "18:00",
    path: "/overview",
    role: "supervisor",
    prepare: async (page) => {
      await page.getByRole("button", { name: "Chapters" }).click();
      await expect(page.getByRole("list", { name: "Chapters" })).toBeVisible();
    },
  },
  {
    file: "13-mobile-overview-day66.png",
    day: 66,
    time: "10:30",
    path: "/overview",
    role: "owner",
    mobile: true,
  },
  { file: "15-home-day66.png", day: 66, time: "10:30", path: "/", role: "supervisor" },
  // The APFC panel fails at 09:30 on day 88; the power factor panel sits below the charts.
  {
    file: "17-energy-power-factor-day88.png",
    day: 88,
    time: "18:00",
    path: "/energy",
    role: "supervisor",
    showAll: (page) => page.getByRole("region", { name: "Power factor and maximum demand" }),
  },
  { file: "18-upgrades-day112.png", day: 112, time: "23:45", path: "/upgrades", role: "owner" },
  {
    file: "19-carbon-report-day112.png",
    day: 112,
    time: "23:45",
    path: "/reports/carbon",
    role: "owner",
  },
  {
    file: "20-loan-pack-day112.png",
    day: 112,
    time: "23:45",
    path: "/reports/adeetie",
    role: "owner",
  },
];

// The operator's sand-plant alert arrives at 06:10 on day 49 and is answered with "1 Done".
const replyShot: Shot = {
  file: "09-alerts-hindi-day49.png",
  day: 49,
  time: "06:30",
  path: "/alerts",
  role: "operator",
  showAll: (page) => page.locator("figure").first(),
};
// The same moment before the reply: the operator's open task, in Hindi, with its buttons.
const tasksShot: Shot = {
  ...replyShot,
  file: "16-alerts-operator-tasks-day49.png",
  showAll: (page) => page.getByRole("region", { name: "Your tasks" }),
};
const mobileReplyShot: Shot = {
  ...replyShot,
  file: "14-mobile-alerts-hindi-day49.png",
  mobile: true,
};

async function post(page: Page, path: string, data: object): Promise<void> {
  const response = await page.request.post(`${baseUrl}${path}`, {
    data,
    timeout: WAKE_TIMEOUT_MS,
  });
  if (!response.ok()) {
    throw new Error(`POST ${path} failed with ${response.status()}: ${await response.text()}`);
  }
}

async function open(browser: Browser, shot: Shot): Promise<Page> {
  // Less motion, so a count-up or a chart drawing in is never caught halfway.
  const page = await browser.newPage({
    viewport: shot.mobile ? MOBILE : DESKTOP,
    reducedMotion: "reduce",
  });
  await page.goto(`${baseUrl}${shot.path}`, { timeout: WAKE_TIMEOUT_MS });
  // The role is a switch in the page, not part of the address.
  await page.getByLabel("Viewing as").selectOption(shot.role);
  await settle(page);
  if (shot.showAll !== undefined) await fitWindow(page, shot.showAll(page), shot.mobile === true);
  return page;
}

async function fitWindow(page: Page, subject: Locator, mobile: boolean): Promise<void> {
  const viewport = mobile ? MOBILE : DESKTOP;
  let height = viewport.height;
  // The alert preview grows with the window up to its full size, so one resize may not be enough.
  for (let pass = 0; pass < MAX_FIT_PASSES; pass += 1) {
    const box = await subject.boundingBox();
    if (box === null) throw new Error(`${subject} is not on the page.`);
    const bottom = box.y + box.height + (mobile ? MOBILE_BOTTOM_PX : DESKTOP_BOTTOM_PX);
    if (bottom <= height) return;
    height = Math.ceil(bottom);
    await page.setViewportSize({ ...viewport, height });
    await settle(page);
  }
}

async function settle(page: Page): Promise<void> {
  await page.waitForLoadState("networkidle");
  await expect(page.locator('[aria-busy="true"]')).toHaveCount(0, { timeout: 60_000 });
  // Charts and the day strip animate in for about a second.
  await page.waitForTimeout(1500);
}

async function capture(page: Page, shot: Shot): Promise<void> {
  await expect(page.getByText("Simulated data.").first()).toBeInViewport();
  await page.screenshot({ path: join(outDir, shot.file) });
  console.log(`Saved ${shot.file}`);
  await page.close();
}

async function main(): Promise<void> {
  await mkdir(outDir, { recursive: true });
  const browser = await chromium.launch();
  const control = await browser.newPage();
  try {
    await post(control, "/api/sim/reset", {});
    for (const shot of storyShots) {
      await post(control, "/api/sim/seek", { day: shot.day, time: shot.time });
      const page = await open(browser, shot);
      await shot.prepare?.(page);
      await capture(page, shot);
    }

    await post(control, "/api/sim/seek", { day: replyShot.day, time: replyShot.time });
    await post(control, "/api/sim/mode", { mode: "live" });
    await capture(await open(browser, tasksShot), tasksShot);
    const replying = await open(browser, replyShot);
    // The task list and the conversation both offer "1 Done"; either sends the same reply.
    await replying
      .getByRole("region", { name: "Your tasks" })
      .getByRole("button", { name: "1 Done" })
      .click();
    await expect(replying.getByRole("button", { name: "1 Done" })).toHaveCount(0, {
      timeout: 60_000,
    });
    // A fresh page shows the answered conversation without the confirmation toast.
    await replying.close();
    await capture(await open(browser, replyShot), replyShot);
    await capture(await open(browser, mobileReplyShot), mobileReplyShot);
  } finally {
    await post(control, "/api/sim/reset", {});
    await browser.close();
  }
}

await main();
