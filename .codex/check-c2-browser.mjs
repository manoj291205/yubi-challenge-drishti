import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";

const browserPath = process.argv[2] ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const appUrl = process.argv[3] ?? "http://127.0.0.1:5199";
const axeSource = await readFile(new URL("../src/web/node_modules/axe-core/axe.min.js", import.meta.url), "utf8");
const profile = await mkdtemp(join(tmpdir(), "drishti-browser-"));
const browser = spawn(browserPath, ["--headless", "--disable-gpu", "--remote-debugging-port=0",
  `--user-data-dir=${profile}`, "about:blank"], { windowsHide: true, stdio: "ignore" });

async function waitFor(check, description) {
  for (let attempt = 0; attempt < 120; attempt++) {
    const value = await check();
    if (value) return value;
    await delay(75);
  }
  throw new Error(`Timed out waiting for ${description}`);
}

let connection;
try {
  const port = await waitFor(async () => {
    try { return (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split("\n")[0]; }
    catch (error) { if (error.code !== "ENOENT") throw error; }
  }, "Chrome debugging port");
  const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  connection = new WebSocket(pages.find((page) => page.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    connection.addEventListener("open", resolve, { once: true });
    connection.addEventListener("error", reject, { once: true });
  });
  let sequence = 0;
  function send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      function receive(event) {
        const reply = JSON.parse(event.data);
        if (reply.id !== id) return;
        connection.removeEventListener("message", receive);
        if (reply.error) reject(new Error(reply.error.message));
        else resolve(reply.result);
      }
      connection.addEventListener("message", receive);
      connection.send(JSON.stringify({ id, method, params }));
    });
  }
  async function evaluate(expression) {
    const execution = await send("Runtime.evaluate", { expression, returnByValue: true });
    if (execution.exceptionDetails) throw new Error(execution.exceptionDetails.exception.description);
    return execution.result.value;
  }
  async function visible(copy) {
    return waitFor(() => evaluate(`document.body?.innerText.toLowerCase().includes(${JSON.stringify(copy.toLowerCase())})`), copy);
  }
  async function press(key, code, windowsVirtualKeyCode, modifiers = 0) {
    for (const type of ["keyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key, code, windowsVirtualKeyCode, modifiers });
  }
  async function click(copy) {
    assert.equal(await evaluate(`(() => {
      const control = [...document.querySelectorAll("button")].find((button) => button.innerText.trim() === ${JSON.stringify(copy)});
      if (!control) return false;
      control.click();
      return true;
    })()`), true, copy);
  }
  async function capture(name, readme = false, panel) {
    const directory = new URL("./screenshots/", import.meta.url);
    await mkdir(directory, { recursive: true });
    const viewports = readme ? [[1366, 768]] : [[1366, 768], [1920, 1080]];
    for (const [width, height] of viewports) {
      await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
      await evaluate("document.activeElement?.blur()");
      if (panel) await evaluate(`document.querySelector(${JSON.stringify(panel)}).scrollIntoView({ block: "center" })`);
      else if (!/^c[78]-tour-/.test(name)) await evaluate("window.scrollTo(0, 0)");
      await delay(200);
      const screenshot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
      const filename = readme ? `${name}.png` : `${name}-${width}x${height}.png`;
      await writeFile(new URL(filename, directory), Buffer.from(screenshot.data, "base64"));
    }
  }

  await send("Page.enable");
  await send("Page.addScriptToEvaluateOnNewDocument", { source: axeSource });
  async function auditAccessibility(page) {
    const audit = await send("Runtime.evaluate", {
      expression: "axe.run().then(run => run.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(({ target }) => target) })))",
      awaitPromise: true, returnByValue: true,
    });
    if (audit.exceptionDetails) throw new Error(audit.exceptionDetails.exception.description);
    assert.deepEqual(audit.result.value, [], page);
  }
  async function auditReplayFrameRate() {
    const timing = await send("Runtime.evaluate", {
      awaitPromise: true, returnByValue: true,
      expression: `new Promise(resolve => {
        const started = performance.now();
        let frames = 0;
        function collect(now) {
          frames++;
          if (now - started < 1000) requestAnimationFrame(collect);
          else resolve(frames * 1000 / (now - started));
        }
        requestAnimationFrame(collect);
      })`,
    });
    const fps = timing.result.value;
    process.stdout.write(`Crisis playback RAF: ${fps.toFixed(1)} fps\n`);
    assert.ok(fps >= 55, "Crisis playback should sustain approximately 60 fps");
  }
  async function captureReadmeCrisis() {
    await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
    await send("Page.navigate", { url: `${appUrl}/crisis` });
    await visible("Replay mode");
    await visible("Within 2 pp of");
    await click("Jump to shock");
    await auditReplayFrameRate();
    await evaluate("document.querySelector('[aria-label=\"Replay position\"]').focus()");
    await press("End", "End", 35);
    await waitFor(() => evaluate("document.querySelector('button[aria-label=Play]') !== null"), "replay paused");
    assert.equal(await evaluate(`(() => {
      const [tracker, fixed] = Array.from(document.querySelectorAll(".range-width-values .series-title"), label => label.getBoundingClientRect());
      return Boolean(tracker?.width && fixed?.width && tracker.right <= fixed.left);
    })()`), true, "range-width labels are separated");
    await auditAccessibility("README Crisis");
    await capture("crisis", true);
  }
  const milestone = process.env.DRISHTI_QA ?? "C2";
  if (milestone === "C12" || milestone === "C13") {
    await send("Page.navigate", { url: appUrl });
    await visible("Traded today");
    if (milestone === "C13") {
      await visible("Synthetic data calibrated to published Indian market numbers.");
      await visible("rolling coverage floor");
      await visible("Trades for the tracker quantile to reach the post-shock level.");
    } else await visible("Fixed range:");
    assert.equal(await evaluate('Boolean(document.querySelector(\'[aria-label="Drishti home"] svg.lucide-eye\'))'), true);
    for (const [width, height] of [[320, 768], [390, 844], [768, 1024], [1100, 768], [1366, 768], [1920, 1080]]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
      const ordered = await evaluate(`(() => {
        const sections = [...document.querySelectorAll(".home-grid > section")];
        return sections.length === 4 && sections.every((section, index) =>
          index === 0 || sections[index - 1].getBoundingClientRect().bottom <= section.getBoundingClientRect().top);
      })()`);
      assert.equal(ordered, true, `Home visual order at ${width}×${height}`);
    }
    await auditAccessibility("Home sections");
    await capture("home");
    await capture("home", true);

    const market = await send("Runtime.evaluate", {
      expression: "fetch('/v1/market/overview').then(response => response.json())",
      awaitPromise: true, returnByValue: true,
    });
    assert.ok(market.result.value?.meta, "live market overview for state captures");
    await send("Network.enable");
    await send("Network.setCacheDisabled", { cacheDisabled: true });
    await send("Fetch.enable", { patterns: [{ urlPattern: "*/v1/market/overview*" }] });
    async function pauseMarketNavigation() {
      const paused = new Promise((resolve) => {
        function receive(event) {
          const reply = JSON.parse(event.data);
          if (reply.method !== "Fetch.requestPaused") return;
          connection.removeEventListener("message", receive);
          resolve(reply.params.requestId);
        }
        connection.addEventListener("message", receive);
      });
      await send("Page.navigate", { url: appUrl });
      const requestId = await Promise.race([paused, delay(9000).then(() => null)]);
      assert.ok(requestId, "market overview request paused");
      return requestId;
    }
    function respondToMarket(requestId, responseCode, body) {
      return send("Fetch.fulfillRequest", {
        requestId, responseCode, responseHeaders: [{ name: "Content-Type", value: "application/json" }],
        body: Buffer.from(JSON.stringify(body)).toString("base64"),
      });
    }
    const pending = await pauseMarketNavigation();
    await visible("Loading market today");
    await capture("home-state-loading", false, ".market-card");
    await respondToMarket(pending, 500, { code: "market_unavailable", message: "Market overview could not be loaded." });
    await visible("market_unavailable · Market overview could not be loaded.");
    await capture("home-state-error", false, ".market-card");
    const empty = await pauseMarketNavigation();
    await respondToMarket(empty, 200, { ...market.result.value, spread_heatmap: [] });
    await visible("No spreads for this date");
    await capture("home-state-empty", false, ".market-card");
    await send("Fetch.disable");
    process.stdout.write(`${milestone} Home visual order, logo and nine screenshots verified\n`);
  }
  if (milestone === "C2") {
    await send("Page.navigate", { url: `${appUrl}/bond/INE9Q1A07NN2` });
    await visible("Fair price today");
    await visible("Priced like BB");
    await press("/", "Slash", 191);
    await visible("Find a bond by ISIN");
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('dialog').open"), "search dismissal");
    assert.equal(await evaluate("document.activeElement.classList.contains('top-search')"), true, "search focus returns to its trigger");
    await press("k", "KeyK", 75, 2);
    await visible("Find a bond by ISIN");
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('dialog').open"), "second search dismissal");
    await click("Guided demo");
    await visible("Guided demo · 1 of 9");
    assert.equal(await evaluate("new URL(location.href).searchParams.get('tour')"), "1");
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('.guided-popover')"), "tour dismissal");
    for (const [button, copy, verdict] of [
      ["Rich example", "38 bp rich", "rich"],
      ["Inside example", "inside the 90% interval", "inside"],
      ["Cheap example", "45 bp cheap", "cheap"],
    ]) {
      await click(button);
      await visible(copy);
      assert.equal(await evaluate(`Boolean(document.querySelector(".bond-price .range-lens__quote--${verdict}"))`), true);
      if (verdict === "rich") {
        await auditAccessibility("Bond valuation");
        await capture("bond-rich");
      }
    }
    await send("Page.navigate", { url: `${appUrl}/bond/INE9Z3Z07001` });
    await visible("No interval: not enough comparable trades.");
    await visible("Priced like: n/a");
    await visible("No band");
    await click("Price");
    await evaluate("document.querySelector('[aria-label=\"Quoted price\"]').focus()");
    await send("Input.insertText", { text: "96.25" });
    await click("Check");
    await visible("Not enough comparable trades to judge this quote.");
    assert.equal(await evaluate('Boolean(document.querySelector(".range-lens__quote"))'), false);
    await auditAccessibility("Insufficient evidence");
    await capture("insufficient");
    await send("Page.navigate", { url: `${appUrl}/bond/INE9P2E07OB3` });
    await visible("Northgrid Power Corporation");
    assert.equal(await evaluate('Boolean(document.querySelector(".priced-like"))'), false);
    await send("Page.navigate", { url: `${appUrl}/bond/INE000X00000` });
    await visible("No sample valuation for INE000X00000");
    await send("Page.navigate", { url: `${appUrl}/` });
    await visible("Traded today");
    await auditAccessibility("Home");
    await capture("home");
    process.stdout.write("C2 browser checks passed\n");
  }
  if (milestone === "C3") {
    await send("Page.navigate", { url: `${appUrl}/calibration` });
    await visible("We promised");
    await evaluate(`(() => {
      const slider = document.querySelector('input[type=range]');
      slider.focus();
    })()`);
    await press("ArrowRight", "ArrowRight", 39);
    await visible("Apply in Live config");
    await auditAccessibility("Calibration Lab preview");
    await capture("calibration-preview");

    await send("Page.navigate", { url: `${appUrl}/batch` });
    await visible("Value a portfolio of bonds");
    await auditAccessibility("Batch empty");
    await capture("batch-empty");
    await evaluate("document.querySelector('textarea').focus()");
    await send("Input.insertText", { text: "isin,face\nINE9Q1A07NN2,2500000\nSHORT,1\nINE9Z3Z07001,0" });
    await visible("2 rows need a quick fix");
    await auditAccessibility("Batch invalid rows");
    await capture("batch-bad-rows");
    await click("Load sample portfolio");
    await visible("Value 12 bonds");
    await click("Value 12 bonds");
    await visible("Your portfolio is worth");
    await auditAccessibility("Batch results");
    await capture("batch-results");
    process.stdout.write("C3 browser checks passed\n");
  }
  if (milestone === "C4") {
    await send("Page.navigate", { url: `${appUrl}/crisis` });
    await visible("Before the shock, coverage tracks the target");
    await auditAccessibility("Crisis Replay");
    await capture("crisis-before");
    await click("Jump to shock");
    await visible("Fixed-range coverage drops");
    await auditReplayFrameRate();
    await press(" ", "Space", 32);
    await capture("crisis-shock");
    await evaluate("document.querySelector('input[type=range]').focus()");
    await press("End", "End", 35);
    await visible("Drishti returned to within 2 pp of target on");
    await visible("110 trades");
    await capture("crisis-recovered");
    await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
    await send("Page.navigate", { url: `${appUrl}/crisis` });
    await visible("Drishti returns to the promised coverage");
    assert.equal(await evaluate("document.querySelector('button[aria-label=Play]') === null"), true);
    process.stdout.write("C4 browser checks passed\n");
  }
  if (milestone === "C5") {
    await send("Page.navigate", { url: `${appUrl}/bond/INE9Q1A07NN2` });
    await visible("Fair price today");
    await evaluate("document.querySelector('.on-dark').focus()");
    await click("Live config");
    await waitFor(() => evaluate("document.querySelector('dialog').open"), "config dialog open");
    await visible("Change a setting. Watch the page update.");
    await click("95% coverage");
    await visible("95.1%");
    await auditAccessibility("Live config preview");
    await capture("config-panel");
    await evaluate("[...document.querySelectorAll('summary')].find(node => node.textContent.includes('Needs full rerun')).click()");
    await visible("Run this in a terminal");
    assert.equal(await evaluate("document.getElementById('scenarios.ilfs.nbfc_mult').disabled"), true);
    await auditAccessibility("Live config locked settings");
    await capture("config-panel-locked-rerun");
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('dialog').open"), "config dismissal");
    await waitFor(() => evaluate("document.activeElement.classList.contains('on-dark')"), "focus restored to Live config");
    await click("Live config");
    await visible("Judge presets");
    await click("95% coverage");
    await waitFor(() => evaluate("[...document.querySelectorAll('button')].some(node => node.innerText === 'Apply to all pages' && !node.disabled)"), "applicable preview");
    await click("Apply to all pages");
    await visible("Applied in 74.9 ms");
    await visible("b81d44c0e7a2");
    await visible("No sample valuation");
    await capture("config-panel-applied");
    await click("Live config");
    await visible("95.0%");
    await visible("Roll back latest change");
    await click("Roll back latest change");
    await visible("Rolled back to 3f9c1a7be204");
    await visible("Fair price today");
    process.stdout.write("C5 browser checks passed\n");
  }
  if (milestone === "states") {
    await send("Network.enable");
    await send("Network.setCacheDisabled", { cacheDisabled: true });
    const scenarios = [
      { page: "home", path: "/", file: "market_overview", loading: "loading market today",
        empty: "No spreads for this date", emptyValue: (frozen) => ({ ...frozen, spread_heatmap: [] }) },
      { page: "bond", path: "/bond/INE9Q1A07NN2", file: "valuation_stale_bbb_nbfc", loading: "loading fair price today",
        emptyPath: "/bond/INE000X00000", empty: "No sample valuation for INE000X00000" },
      { page: "calibration", path: "/calibration", file: "calibration_summary", loading: "loading promised vs actual",
        empty: "No calibration results", emptyValue: (frozen) => ({ ...frozen, overall: { ...frozen.overall, n: 0 } }) },
      { page: "crisis", path: "/crisis", file: "crisis_replay", loading: "loading share of recent trades inside the range",
        empty: "No replay data", emptyValue: (frozen) => ({ ...frozen, series: [] }) },
      { page: "batch", path: "/batch", file: "batch_response", loading: "loading valuation results",
        empty: "Value a portfolio of bonds" },
    ];
    function pausedRequest() {
      return new Promise((resolve) => {
        function receive(event) {
          const reply = JSON.parse(event.data);
          if (reply.method !== "Fetch.requestPaused") return;
          connection.removeEventListener("message", receive);
          resolve(reply.params.requestId);
        }
        connection.addEventListener("message", receive);
      });
    }
    function fulfill(requestId, module) {
      return send("Fetch.fulfillRequest", {
        requestId,
        responseCode: 200,
        responseHeaders: [{ name: "Content-Type", value: "application/javascript" }],
        body: Buffer.from(module).toString("base64"),
      });
    }
    async function seeStatus(copy) {
      await waitFor(() => evaluate(`[...document.querySelectorAll('[role=status]')].some(node =>
        node.textContent.toLowerCase().includes(${JSON.stringify(copy)}))`), copy);
    }
    for (const scenario of scenarios) {
      const { page, path, file, loading, empty, emptyPath, emptyValue } = scenario;
      await send("Fetch.enable", { patterns: [{ urlPattern: `*${file}.json*` }] });
      const paused = pausedRequest();
      await send("Page.navigate", { url: `${appUrl}${path}` });
      if (page === "batch") {
        await visible("Value a portfolio of bonds");
        await click("Load sample portfolio");
        await visible("Value 12 bonds");
        await click("Value 12 bonds");
      }
      const requestId = await Promise.race([paused, delay(9000).then(() => null)]);
      assert.ok(requestId, `Paused fixture request: ${file}`);
      await seeStatus(loading);
      await capture(`${page}-state-loading`);
      await fulfill(requestId, 'throw new Error("Recorded response could not be loaded.");');
      await visible("fixture_error · Recorded response could not be loaded.");
      await capture(`${page}-state-error`);
      if (emptyValue) {
        const request = pausedRequest();
        await send("Page.navigate", { url: `${appUrl}${path}` });
        const frozen = JSON.parse(await readFile(new URL(`../contracts/fixtures/${file}.json`, import.meta.url), "utf8"));
        const id = await Promise.race([request, delay(9000).then(() => null)]);
        assert.ok(id, `Paused fixture request for empty state: ${file}`);
        await fulfill(id, `export default ${JSON.stringify(emptyValue(frozen))};`);
      } else {
        await send("Fetch.disable");
        await send("Page.navigate", { url: `${appUrl}${emptyPath ?? path}` });
      }
      await visible(empty);
      await capture(`${page}-state-empty`);
      await send("Fetch.disable");
    }
    process.stdout.write("Panel state captures passed\n");
  }
  if (milestone === "C6") {
    await send("Page.navigate", { url: appUrl });
    await visible("Traded today");
    await visible("API live");
    await auditAccessibility("Live Home");
    await capture("live-home");
    await evaluate("document.querySelector('.heat-cell--widest').click()");
    await waitFor(() => evaluate("Boolean(document.querySelector('.market-bonds li a'))"), "live heatmap bond search");
    const liveBond = await evaluate("document.querySelector('.market-bonds li a').href");
    await send("Page.navigate", { url: liveBond });
    await waitFor(() => evaluate("Boolean(document.querySelector('.quote-mode button'))"), "live bond valuation");
    await click("Price");
    await evaluate("document.querySelector('[aria-label=\"Quoted price\"]').focus()");
    await send("Input.insertText", { text: "100" });
    await click("Check");
    await waitFor(() => evaluate("Boolean(document.querySelector('.quote-card [role=status]'))"), "live quote verdict");
    await auditAccessibility("Live Bond");
    await capture("live-bond");
    await click("Live config");
    await visible("Current promise");
    await click("95% coverage");
    await visible("This bond’s range");
    await capture("live-bond-config");
    await click("Lower lot size");
    await visible("YUBI__eligibility__min_lot_cr=2.5");
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('dialog').open"), "live cold config dismissal");

    await send("Page.navigate", { url: `${appUrl}/calibration` });
    await visible("We promised");
    await click("Live config");
    await visible("Current promise");
    await click("95% coverage");
    await waitFor(() => evaluate("[...document.querySelectorAll('button')].some(node => node.innerText === 'Apply to all pages' && !node.disabled)"), "live config preview");
    await auditAccessibility("Live config");
    await capture("live-config");
    await click("Apply to all pages");
    await visible("Applied in");
    await visible("We promised 95.0%");
    await click("Live config");
    await visible("Roll back latest change");
    await click("Roll back latest change");
    await visible("Rolled back to");
    await visible("We promised 90.0%");
    await auditAccessibility("Live Calibration");
    await capture("live-calibration");

    await send("Page.navigate", { url: `${appUrl}/crisis` });
    await visible("Replay mode");
    await click("Jump to shock");
    await visible("The shock hits");
    await press(" ", "Space", 32);
    await auditAccessibility("Live Crisis");
    await capture("live-crisis");

    await send("Page.navigate", { url: `${appUrl}/batch` });
    await visible("Value a portfolio of bonds");
    await click("Load sample portfolio");
    await waitFor(() => evaluate("[...document.querySelectorAll('button')].some(node => node.innerText === 'Value 12 bonds' && !node.disabled)"), "live batch ready to submit");
    await click("Value 12 bonds");
    await visible("Your portfolio is worth");
    await waitFor(() => evaluate("Boolean(document.querySelector('.batch-table tbody th')?.textContent.startsWith('ISS'))"), "live batch issuer metadata");
    await auditAccessibility("Live Batch");
    await capture("live-batch");
    process.stdout.write("C6 live browser checks passed\n");
  }
  if (milestone === "C10") {
    await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
    await send("Page.navigate", { url: appUrl });
    await visible("Traded today");
    await visible("Fixed range:");
    await visible("API live");
    await auditAccessibility("README Home");
    await capture("home", true);

    await send("Page.navigate", { url: `${appUrl}/bond?tour=3` });
    await visible("Guided demo · 3 of 9");
    await visible("Check a rich quote");
    await click("Check a rich quote");
    await visible("bp rich");
    assert.match(await evaluate("document.querySelector('.quote-result--rich code').innerText"), /^\d+ bp$/);
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('.guided-popover')"), "tour dismissed");
    await auditAccessibility("README Bond");
    await capture("bond", true);

    await send("Page.navigate", { url: `${appUrl}/calibration` });
    await visible("We promised");
    await visible("Point error (MAE)");
    await auditAccessibility("README Calibration");
    await capture("calibration", true);
    await click("Live config");
    await visible("Current promise");
    await click("95% coverage");
    await waitFor(() => evaluate("[...document.querySelectorAll('button')].some(node => node.innerText === 'Apply to all pages' && !node.disabled)"), "live config preview");
    await auditAccessibility("README Live config");
    await capture("live-config", true);

    await captureReadmeCrisis();

    await send("Page.navigate", { url: `${appUrl}/batch` });
    await visible("Value a portfolio of bonds");
    await click("Load sample portfolio");
    await visible("Value 12 bonds");
    await click("Value 12 bonds");
    await visible("Your portfolio is worth");
    await waitFor(() => evaluate("Boolean(document.querySelector('.batch-isin'))"), "portfolio issuer data");
    await auditAccessibility("README Batch");
    await capture("batch", true);
    process.stdout.write("C10 README screenshots passed\n");
  }
  if (milestone === "C11" || milestone === "C13") {
    await captureReadmeCrisis();
    if (milestone === "C13") {
      await visible("rolling coverage floor");
      await visible("trades to reach the post-shock level.");
    }
    process.stdout.write(`${milestone} README Crisis screenshot passed\n`);
  }
  if (milestone === "C14") {
    await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
    await send("Page.navigate", { url: `${appUrl}/?tour=5` });
    await visible("Guided demo · 5 of 9");
    assert.equal(await evaluate("location.pathname"), "/calibration");
    await send("Page.reload");
    await waitFor(() => evaluate(`document.querySelector('dialog.drawer[open] [aria-pressed="true"]')?.innerText === "95% coverage"`),
      "restored preset after reload");
    await waitFor(() => evaluate(`[...document.querySelectorAll('dialog button')].some(button => button.innerText === "Apply to all pages" && !button.disabled)`),
      "95% preview is ready");
    await auditAccessibility("restored fifth tour step");
    await capture("c14-tour-step5-restored", true);

    await click("Apply to all pages");
    await visible("Applied in");
    try {
      await send("Page.navigate", { url: `${appUrl}/crisis` });
      await visible("Within 2 pp of 95.0% after");
      const result = await send("Runtime.evaluate", {
        expression: "fetch('/v1/crisis/replay').then(response => response.json())",
        awaitPromise: true, returnByValue: true,
      });
      const replay = result.result.value;
      const floor = replay.target - 0.02;
      const dip = replay.series.findIndex(point => point.date >= replay.shock_date && point.tracker_coverage !== null && point.tracker_coverage < floor);
      const recovery = replay.series.findIndex((point, index) => index > dip && point.tracker_coverage !== null && point.tracker_coverage >= floor);
      assert.ok(dip >= 0 && recovery > dip);
      const expectedDate = new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" })
        .format(new Date(`${replay.series[recovery].date}T00:00:00Z`));
      await evaluate(`(() => {
        const slider = document.querySelector('[aria-label="Replay position"]');
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(slider, ${recovery});
        slider.dispatchEvent(new Event("input", { bubbles: true }));
      })()`);
      await visible(`Drishti returned to within 2 pp of target on ${expectedDate}.`);
      assert.equal(await evaluate("document.querySelector('.crisis-heading').innerText.includes('below')"), false);
      await capture("c14-crisis-within-floor", true);
      await evaluate("document.querySelector('[aria-label=\"Replay position\"]').focus()");
      await press("End", "End", 35);
      await visible("below the 93.0% recovery threshold");
      await visible(`Drishti returned to within 2 pp of target on ${expectedDate}.`);
      await auditAccessibility("Crisis below the threshold");
      await capture("c14-crisis-below-floor", true);
    } finally {
      await click("Live config");
      await visible("Roll back latest change");
      await click("Roll back latest change");
      await visible("rolled back from");
    }
    assert.match(await evaluate(`document.querySelector('.statusbar [role="group"]').getAttribute("aria-label")`),
      /^Config \S+ \(rolled back from \S+\)$/);
    await auditAccessibility("rollback status");
    await capture("c14-status-rollback", true);
    process.stdout.write("C14 restored tour, dated Crisis recovery and rollback status verified in Chromium\n");
  }
  if (milestone === "C15" || milestone === "C16") {
    const prefix = milestone.toLowerCase();
    await send("Page.navigate", { url: `${appUrl}/bond/INE900AE0704?tour=3` });
    await visible("Check a rich quote");
    await click("Check a rich quote");
    await visible("bp rich");
    await press("Escape", "Escape", 27);
    await waitFor(() => evaluate("!document.querySelector('.guided-popover')"), "quote tour dismissed");
    await waitFor(() => evaluate(`document.querySelectorAll(".bond-price .range-lens__quote--rich").length === 1
      && document.querySelectorAll(".fan-lens .range-lens__opening").length > 1
      && Boolean(document.querySelector(".history-lens-date select"))`), "hero, fan and trade lenses");
    assert.equal(await evaluate("document.querySelectorAll('.range-lens__quote').length"), 1);
    await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
    assert.equal(await evaluate("getComputedStyle(document.querySelector('.range-lens__opening')).animationName"), "none");
    await send("Emulation.setEmulatedMedia", { features: [] });
    await auditAccessibility("Bond RangeLens");
    await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
    await evaluate("window.scrollTo(0, 0)");
    await waitFor(() => evaluate(`(() => {
      const rows = [...document.querySelectorAll(".fan-lens")];
      return rows.length === 4 && rows[3].getBoundingClientRect().bottom <= document.querySelector(".statusbar").getBoundingClientRect().top;
    })()`), "four horizon lenses fit above the status bar at 1366×768");
    await capture(`${prefix}-bond`);
    await evaluate(`(() => {
      const select = document.querySelector(".history-lens-date select");
      select.value = "2019-05-13";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    })()`);
    await waitFor(() => evaluate(`document.querySelector('svg[aria-label^="Historical spread interval on 13 May 2019"]')
      ?.getAttribute("aria-label").endsWith("1 caught, 0 missed")`), "only the eligible print enters the matched lens");
    await visible("Hollow diamonds on the timeline are ineligible prints and are excluded from coverage.");
    await capture(`${prefix}-bond-history`, false, ".bond-detail-row");

    if (milestone === "C15") {
      await click("Live config");
      await visible("Current promise");
      await click("95% coverage");
      await visible("This bond’s range");
      await waitFor(() => evaluate("document.querySelectorAll('.config-range-lenses .range-lens__opening').length === 2"), "config comparison");
      await auditAccessibility("Bond range comparison");
      await capture("c15-bond-config");
    }

    await send("Page.navigate", { url: `${appUrl}/batch` });
    await visible("Value a portfolio of bonds");
    await click("Load sample portfolio");
    await visible("Value 12 bonds");
    await click("Value 12 bonds");
    await visible("Your portfolio is worth");
    await waitFor(() => evaluate("Boolean(document.querySelector('.batch-isin'))"), "valued portfolio issuer");
    assert.equal(await evaluate("document.querySelectorAll('.batch-table .range-lens--inline').length"), 12);
    await auditAccessibility("Batch RangeLens");
    assert.match(await evaluate(`document.querySelector('svg[aria-label^="Portfolio value range"]').getAttribute("aria-label")`), /Cr to ₹.* Cr/);
    await capture(`${prefix}-batch`);
  }
  if (milestone === "C16") {
    process.stdout.write("C16 eligible history, desktop fan fit and Batch crore range verified in Chromium\n");
  }
  if (milestone === "C15") {

    await send("Page.navigate", { url: `${appUrl}/crisis` });
    await visible("Within 2 pp of");
    const replayLenses = () => evaluate(`[...document.querySelectorAll(".crisis-side .range-lens__opening")].map(path => path.getAttribute("d"))`);
    const before = await replayLenses();
    assert.equal(before.length, 2);
    await click("Jump to shock");
    await auditReplayFrameRate();
    const shockReplay = await send("Runtime.evaluate", {
      expression: "fetch('/v1/crisis/replay').then(response => response.json())", awaitPromise: true, returnByValue: true,
    });
    const { series, shock_date: shockDate } = shockReplay.result.value;
    const shock = series.findIndex((frame) => frame.date >= shockDate);
    const peak = series.slice(shock, shock + 40).reduce((index, frame, offset) =>
      frame.tracker_width_bp > series[index].tracker_width_bp ? shock + offset : index, shock);
    await evaluate(`(() => {
      const slider = document.querySelector('[aria-label="Replay position"]');
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(slider, ${peak});
      slider.dispatchEvent(new Event("input", { bubbles: true }));
    })()`);
    await waitFor(async () => JSON.stringify(await replayLenses()) !== JSON.stringify(before), "crisis widths change at the shock");
    await capture("c15-crisis-shock");
    await evaluate("document.querySelector('[aria-label=\"Replay position\"]').focus()");
    await press("End", "End", 35);
    await waitFor(async () => JSON.stringify(await replayLenses()) !== JSON.stringify(before), "crisis widths follow the scrubber");
    await visible("Drishti returned to within 2 pp");
    await auditAccessibility("Crisis RangeLens");
    await capture("c15-crisis");
    process.stdout.write("C15 RangeLens screenshots, live quote, history, preview, Batch and Crisis verified\n");
  }
  if (milestone === "C9") {
    await send("Page.navigate", { url: `${appUrl}/crisis?tour=7` });
    await visible("Guided demo · 7 of 9");
    const config = await send("Runtime.evaluate", {
      expression: "fetch('/v1/config').then(response => response.json()).then(config => config.fields.find(field => field.key === 'crisis.recovery_tol').value)",
      awaitPromise: true, returnByValue: true,
    });
    const tolerance = config.result.value;
    assert.equal(typeof tolerance, "number", "live recovery tolerance");
    const points = (tolerance * 100).toLocaleString("en-IN", { maximumFractionDigits: 4 });
    await visible(`Recovery means rolling coverage gets back to within ${points} percentage point`);
    await waitFor(() => evaluate("Boolean(document.querySelector('button[aria-label=Pause]'))"), "live crisis playback");
    await auditReplayFrameRate();
    await click("Next");
    await visible("Guided demo · 8 of 9");
    await visible(`Within ${points} pp of`);
    await auditAccessibility("Crisis recovery and guided demo");
    await capture("c9-crisis-recovery");
    process.stdout.write(`C9 live recovery tolerance verified (${points} pp)\n`);
  }
  if (milestone === "C7" || milestone === "C8") {
    const prefix = milestone.toLowerCase();
    await send("Page.navigate", { url: appUrl });
    await visible("Traded today");
    await visible("Fixed range:");
    await auditAccessibility("Live Home proof tiles");
    await capture(`${prefix}-home`);
    await click("Start the tour");
    await visible("Guided demo · 1 of 9");
    const tourUrl = await evaluate("location.href");
    await send("Page.navigate", { url: tourUrl });
    async function step(number) {
      await visible(`Guided demo · ${number} of 9`);
      await waitFor(() => evaluate("Boolean(document.querySelector('.guided-ring'))"), `tour highlight ${number}`);
      assert.equal(await evaluate("new URL(location.href).searchParams.get('tour')"), String(number));
      await delay(250);
      await auditAccessibility(`Guided demo step ${number}`);
    }
    await step(1);
    await capture(`${prefix}-tour-bond`);
    await click("Next");
    await step(2);
    await click("Next");
    await step(3);
    await click("Check a rich quote");
    await visible("bp rich");
    assert.equal(await evaluate("Boolean(document.querySelector('.bond-price .range-lens__quote--rich'))"), true);
    if (milestone === "C8") await capture("c8-tour-rich");
    await click("Next");
    await step(4);
    await click("Next");
    await step(5);
    await waitFor(() => evaluate("[...document.querySelectorAll('button')].some(node => node.innerText === 'Apply to all pages' && !node.disabled)"), "tour 95% preview");
    await capture(`${prefix}-tour-config`);
    await click("Apply to all pages");
    await step(6);
    await visible("We promised 95.0%");
    await capture(`${prefix}-tour-calibration`);
    await click("Next");
    await step(7);
    await visible("Recovery means rolling coverage gets back to within 2 percentage points of the target.");
    await waitFor(() => evaluate("Boolean(document.querySelector('button[aria-label=Pause]'))"), "live crisis playback");
    await auditReplayFrameRate();
    await click("Next");
    await step(8);
    await waitFor(() => evaluate(`(() => {
      const recovery = document.querySelector('[data-tour="recovery"]');
      const scrubber = document.querySelector('[aria-label="Replay position"]');
      return recovery?.innerText.includes("Predicted") && !recovery.innerText.includes("counting") &&
        scrubber?.value === scrubber?.max;
    })()`), "completed observed and predicted recovery");
    await capture(`${prefix}-tour-recovery`);
    await click("Next");
    await step(9);
    await visible("Your portfolio is worth");
    await capture(`${prefix}-tour-batch`);
    await click("Finish");
    await visible("Tour finished.");
    await click("Undo the 95% change");
    await visible("Restored the previous configuration");
    await visible("This batch result is stale");
    assert.equal(await evaluate("[...document.querySelectorAll('.batch-table thead th')].some(th => th.innerText === '95% interval')"), false);
    if (milestone === "C8") await capture("c8-batch-stale");
    await click("Revalue holdings");
    await visible("Your portfolio is worth");
    await waitFor(() => evaluate("[...document.querySelectorAll('.batch-table thead th')].some(th => th.innerText === '90% interval')"), "revalued holdings at the restored interval");
    assert.equal(await evaluate("new URL(location.href).searchParams.has('tour')"), false);
    if (milestone === "C8") {
      await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
      await send("Page.navigate", { url: `${appUrl}/bond` });
      await waitFor(() => evaluate("Boolean(document.querySelector('.price-hero'))"), "bond price with reduced motion");
      assert.equal(await evaluate("document.querySelector('.price-hero [aria-hidden]') === null"), true, "reduced motion displays the exact price directly");
      await send("Page.navigate", { url: `${appUrl}/crisis` });
      await waitFor(() => evaluate("Boolean(document.querySelector('[aria-label=\"Replay position\"]'))"), "static replay scrubber");
      assert.equal(await evaluate("document.querySelector('button[aria-label=Play]') === null"), true);
    }
    process.stdout.write(`${milestone} complete live guided demo passed\n`);
  }
} finally {
  connection?.close();
  browser.kill();
  await rm(profile, { recursive: true, force: true, maxRetries: 5 }).catch(() => undefined);
}
