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
  async function capture(name) {
    const directory = new URL("./screenshots/", import.meta.url);
    await mkdir(directory, { recursive: true });
    for (const [width, height] of [[1366, 768], [1920, 1080]]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
      await evaluate("document.activeElement?.blur(); window.scrollTo(0, 0)");
      await delay(200);
      const screenshot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
      await writeFile(new URL(`${name}-${width}x${height}.png`, directory), Buffer.from(screenshot.data, "base64"));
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
  const milestone = process.env.DRISHTI_QA ?? "C2";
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
    for (const [button, copy, side] of [
      ["Rich example", "38 bp rich", "right"],
      ["Inside example", "inside the 90% interval", "inside"],
      ["Cheap example", "45 bp cheap", "left"],
    ]) {
      await click(button);
      await visible(copy);
      assert.equal(await evaluate(`Boolean(document.querySelector(".interval-strip__marker--${side}"))`), true);
      if (side === "right") {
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
    assert.equal(await evaluate('Boolean(document.querySelector(".interval-strip__marker"))'), false);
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
    await press(" ", "Space", 32);
    await capture("crisis-shock");
    await evaluate("document.querySelector('input[type=range]').focus()");
    await press("End", "End", 35);
    await visible("Drishti returns to the promised coverage");
    await visible("110 trades");
    await capture("crisis-recovered");
    await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
    await send("Page.navigate", { url: `${appUrl}/crisis` });
    await visible("Drishti returns to the promised coverage");
    assert.equal(await evaluate("document.querySelector('button[aria-label=Play]') === null"), true);
    process.stdout.write("C4 browser checks passed\n");
  }
} finally {
  connection?.close();
  browser.kill();
  await rm(profile, { recursive: true, force: true, maxRetries: 5 }).catch(() => undefined);
}
