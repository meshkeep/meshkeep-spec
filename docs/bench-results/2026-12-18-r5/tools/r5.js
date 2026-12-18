// One pass of the depot page flow in headless Chromium on radio1, origin http://192.168.4.1.
// usage: node r5.js <invite file> <out dir>
// claim, unlock (after a page reload), add channel, check reissued invite and QR, remove channel.
const { chromium } = require("playwright-core");
const fs = require("fs");
const jsQR = require("jsqr");
const { PNG } = require("pngjs");
const [inviteFile, out] = process.argv.slice(2);
const PW = "bench-r5-test-pw";
const ts = () => new Date().toISOString().slice(11, 23);
const log = (...a) => console.log(ts(), ...a);
(async () => {
  const browser = await chromium.launch({ executablePath: "/usr/bin/chromium" });
  const page = await browser.newPage({ viewport: { width: 420, height: 900 } });
  page.on("console", (m) => log("console", m.type(), m.text()));
  page.on("pageerror", (e) => log("pageerror", e.message));
  page.on("websocket", (ws) => { log("websocket open", ws.url()); ws.on("close", () => log("websocket closed")); });
  const shot = async (n) => page.screenshot({ path: `${out}/${n}.png`, fullPage: true });
  const load = async () => {
    await page.goto("http://192.168.4.1/", { waitUntil: "load" });
    await page.waitForFunction(() => document.getElementById("conn").textContent !== "Connecting", null, { timeout: 15000 });
    log("conn:", await page.textContent("#conn"));
  };
  const doLock = async (tag) => {
    await page.waitForTimeout(500);
    const lockVisible = await page.isVisible("#lock");
    log("lock visible", lockVisible, "title:", lockVisible ? await page.textContent("#lock-title") : "");
    if (lockVisible) {
      const claim = (await page.textContent("#lock-title")).startsWith("Claim");
      await page.fill("#pw", PW);
      if (claim) await page.fill("#pw2", PW);
      await page.click("#lock-go");
      await page.waitForFunction(() => document.getElementById("lock").hidden, null, { timeout: 20000 }).catch(() => {});
      log("lock msg:", await page.textContent("#lock-msg"), "lock hidden:", await page.isHidden("#lock"));
      await shot("2-" + tag + "-" + (claim ? "claim" : "unlock"));
    }
  };
  await load();
  await shot("1-loaded");
  await page.click('button[data-view="provisioning"]');
  await doLock("prov");
  const invite = fs.readFileSync(inviteFile, "utf8").trim().split("\n")[0];
  await page.fill("#invite", invite);
  await page.click("#add-go");
  await page.waitForSelector("#reissue:not([hidden])", { timeout: 30000 }).catch(() => {});
  log("add msg:", await page.textContent("#add-msg"));
  if (await page.isVisible("#reissue")) {
    log("reissue text:", await page.textContent("#reissue-text"));
    const text = await page.inputValue("#reissue-invite");
    fs.writeFileSync(`${out}/reissued-invite.txt`, text + "\n");
    log("reissued invite:", text);
    const el = await page.$("#qr");
    const png = PNG.sync.read(await el.screenshot({ path: `${out}/qr.png` }));
    const q = jsQR(new Uint8ClampedArray(png.data), png.width, png.height);
    log("qr decodes:", q ? q.data : null, "equal:", q ? q.data === text : false);
  } else log("reissue NOT shown");
  await shot("3-added");
  // reload and unlock, as a returning user
  await load();
  await page.click('button[data-view="channels"]');
  await doLock("channels");
  await page.waitForTimeout(1500);
  log("channels:", (await page.textContent("#ch-rows")).replace(/\s+/g, " "));
  await shot("4-channels");
  await page.locator("#ch-rows button", { hasText: "Remove" }).first().click();
  await page.locator("#ch-rows button", { hasText: "Confirm remove" }).first().click();
  await page.waitForTimeout(3000);
  log("ch msg:", await page.textContent("#ch-msg"));
  await page.click('button[data-view="depot"]');
  await page.waitForTimeout(1000);
  log("depot channels:", await page.textContent("#d-channels"));
  log("channels after:", (await page.textContent("#ch-rows")).replace(/\s+/g, " "));
  await shot("5-removed");
  await browser.close();
})().catch((e) => { console.error(ts(), "error", e); process.exit(1); });
