#!/usr/bin/env node
import { chromium } from 'playwright-core';
import { createReporter } from '../lib/report.mjs';

const MOBILE_WIDTH = 375;
const MOBILE_HEIGHT = 812;
const DESKTOP_WIDTH = 1280;
const DESKTOP_HEIGHT = 800;

async function parseArgs(argv) {
  const args = { url: null, browser: null, workspace: null, port: 8081, apiPort: 3001 };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--url' || arg === '--workspace') {
      const value = argv[++i];
      if (arg === '--url') args.url = value;
      else args.workspace = value;
    } else if (arg === '--browser') {
      args.browser = argv[++i];
    } else if (arg === '--port') {
      args.port = Number(argv[++i]);
    } else if (arg === '--api-port') {
      args.apiPort = Number(argv[++i]);
    }
  }
  if (!args.url && args.workspace) {
    const { startStack } = await import('../lib/stack.mjs');
    args._stack = await startStack({
      workspace: args.workspace,
      webPort: args.port,
      apiPort: args.apiPort,
    });
    args.url = args._stack.baseUrl;
  }
  return args;
}

function mobileInitScript() {
  try {
    Object.defineProperty(Navigator.prototype, 'clipboard', {
      configurable: true,
      get() {
        return undefined;
      },
    });
  } catch (error) {
    try {
      Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true });
    } catch (ignored) {
      // ignore
    }
  }

  window.__copyEvidence = [];
  window.__clipboardWrites = [];
  window.__execCopyCalls = 0;
  window.__unhandledRejections = 0;
  window.__pageErrors = 0;

  window.addEventListener('unhandledrejection', () => {
    window.__unhandledRejections += 1;
  });
  window.addEventListener('error', () => {
    window.__pageErrors += 1;
  });

  const pushEvidence = (value) => {
    if (typeof value === 'string' && value.trim()) {
      window.__copyEvidence.push(value);
    }
  };

  const origExec = Document.prototype.execCommand;
  Document.prototype.execCommand = function (command, ...rest) {
    if (command === 'copy') {
      window.__execCopyCalls += 1;
      try {
        if (window.getSelection) pushEvidence(String(window.getSelection()));
        const active = document.activeElement;
        if (active && typeof active.value === 'string') pushEvidence(active.value);
        for (const el of document.querySelectorAll('textarea, input')) pushEvidence(el.value);
      } catch (error) {
        // ignore inspection errors
      }
    }
    return origExec ? origExec.call(this, command, ...rest) : true;
  };

  const origSetData = DataTransfer.prototype.setData;
  DataTransfer.prototype.setData = function (type, data) {
    if (String(type).startsWith('text')) pushEvidence(String(data));
    return origSetData.call(this, type, data);
  };
}

function desktopInitScript() {
  window.__copyEvidence = [];
  window.__clipboardWrites = [];
  window.__execCopyCalls = 0;
  window.__unhandledRejections = 0;
  window.__pageErrors = 0;
  window.addEventListener('unhandledrejection', () => {
    window.__unhandledRejections += 1;
  });
  window.addEventListener('error', () => {
    window.__pageErrors += 1;
  });

  const fakeClipboard = {
    writeText: async (text) => {
      window.__clipboardWrites.push(String(text));
    },
  };
  try {
    Object.defineProperty(Navigator.prototype, 'clipboard', {
      configurable: true,
      get() {
        return fakeClipboard;
      },
    });
  } catch (error) {
    try {
      Object.defineProperty(navigator, 'clipboard', { value: fakeClipboard, configurable: true });
    } catch (ignored) {
      // ignore
    }
  }

  const pushEvidence = (value) => {
    if (typeof value === 'string' && value.trim()) {
      window.__copyEvidence.push(value);
    }
  };
  const origExec = Document.prototype.execCommand;
  Document.prototype.execCommand = function (command, ...rest) {
    if (command === 'copy') {
      window.__execCopyCalls += 1;
      try {
        if (window.getSelection) pushEvidence(String(window.getSelection()));
        const active = document.activeElement;
        if (active && typeof active.value === 'string') pushEvidence(active.value);
        for (const el of document.querySelectorAll('textarea, input')) pushEvidence(el.value);
      } catch (error) {
        // ignore inspection errors
      }
    }
    return origExec ? origExec.call(this, command, ...rest) : true;
  };
  const origSetData = DataTransfer.prototype.setData;
  DataTransfer.prototype.setData = function (type, data) {
    if (String(type).startsWith('text')) pushEvidence(String(data));
    return origSetData.call(this, type, data);
  };
}

async function waitForCards(page, expectedCount = 6) {
  await page.waitForFunction(
    (count) => document.querySelectorAll('#grid .card').length === count,
    expectedCount,
    { timeout: 5000 },
  );
}

async function getLayoutMetrics(page, targetWidth) {
  return page.evaluate((target) => {
    const rects = (selector) => [...document.querySelectorAll(selector)].map((element) => {
      const rect = element.getBoundingClientRect();
      return {
        left: Math.round(rect.left * 100) / 100,
        right: Math.round(rect.right * 100) / 100,
        width: Math.round(rect.width * 100) / 100,
        height: Math.round(rect.height * 100) / 100,
      };
    });
    return {
      target,
      innerWidth: window.innerWidth,
      clientWidth: document.documentElement.clientWidth,
      scrollWidth: document.documentElement.scrollWidth,
      bodyScrollWidth: document.body ? document.body.scrollWidth : 0,
      cards: rects('#grid .card'),
      blocks: rects('.topbar, .page, .hero, .topbar .brand, .menu-toggle, #grid .card .copy-btn'),
    };
  }, targetWidth);
}

async function getMenuState(page) {
  return page.evaluate(() => {
    const toggle = document.getElementById('menuToggle');
    const list = document.getElementById('menuList');
    const rect = list ? list.getBoundingClientRect() : { width: 0, height: 0 };
    return {
      expanded: toggle ? toggle.getAttribute('aria-expanded') : null,
      hidden: list ? list.hidden : null,
      menuWidth: rect.width,
      menuHeight: rect.height,
      rootOpen: document.getElementById('menuRoot')?.dataset.open || null,
    };
  });
}

function menuIsOpen(state) {
  return state.expanded === 'true' && state.hidden === false && state.menuWidth > 0 && state.menuHeight > 0;
}

function menuIsClosed(state) {
  return state.expanded === 'false' && state.hidden === true;
}

async function clickOutsideMenu(page) {
  const subtitle = page.locator('.hero h1').first();
  await subtitle.click({ force: true, timeout: 3000 });
}

async function safeTap(page, selector, timeout = 3000, position = null) {
  try {
    const options = { force: true, timeout };
    if (position) options.position = position;
    await page.tap(selector, options);
    return { ok: true, error: null };
  } catch (error) {
    return { ok: false, error: error.message.split('\n')[0] };
  }
}

async function safeTapLocator(locator, timeout = 4000) {
  try {
    await locator.tap({ force: true, timeout });
    return { ok: true, error: null };
  } catch (error) {
    return { ok: false, error: error.message.split('\n')[0] };
  }
}

async function runCopyScenario(page, interaction) {
  const expected = (await page.locator('#grid .card .endpoint').first().textContent() || '').trim();
  await page.evaluate(() => {
    window.__copyEvidence = [];
    window.__clipboardWrites = [];
    window.__execCopyCalls = 0;
    window.__unhandledRejections = 0;
    window.__pageErrors = 0;
    const toast = document.getElementById('toast');
    if (toast) {
      toast.dataset.state = 'idle';
      toast.textContent = '';
    }
  });
  const pageErrors = [];
  const onError = (error) => pageErrors.push(error.message || String(error));
  page.on('pageerror', onError);
  const button = page.locator('#grid .card .copy-btn').first();
  let actionError = null;
  if (interaction === 'tap') {
    const tapped = await safeTapLocator(button);
    if (!tapped.ok) actionError = tapped.error;
  } else {
    try {
      await button.click({ force: true, timeout: 4000 });
    } catch (error) {
      actionError = error.message.split('\n')[0];
    }
  }
  await page.waitForTimeout(300);
  page.off('pageerror', onError);
  const state = await page.evaluate(() => ({
    evidence: window.__copyEvidence || [],
    clipboardWrites: window.__clipboardWrites || [],
    execCopyCalls: window.__execCopyCalls || 0,
    unhandled: window.__unhandledRejections || 0,
    pageErrors: window.__pageErrors || 0,
    clipboardType: typeof navigator.clipboard,
    toastState: document.getElementById('toast')?.dataset.state || null,
    toastText: document.getElementById('toast')?.textContent || '',
  }));
  if (actionError) {
    pageErrors.push(`action_error:${actionError}`);
  }
  return { expected, state, pageErrors };
}

export async function test_mobile_layout_viewport_width(page) {
  const metrics = await getLayoutMetrics(page, MOBILE_WIDTH);
  const ok = metrics.innerWidth === MOBILE_WIDTH && metrics.clientWidth === MOBILE_WIDTH;
  return {
    ok,
    detail: `target=375 innerWidth=${metrics.innerWidth} clientWidth=${metrics.clientWidth}`,
  };
}

export async function test_mobile_no_horizontal_scroll(page) {
  const metrics = await getLayoutMetrics(page, MOBILE_WIDTH);
  const ok = metrics.scrollWidth <= MOBILE_WIDTH && metrics.bodyScrollWidth <= MOBILE_WIDTH;
  return {
    ok,
    detail: `target=375 scrollWidth=${metrics.scrollWidth} bodyScrollWidth=${metrics.bodyScrollWidth}`,
  };
}

export async function test_mobile_content_fits_viewport(page) {
  const metrics = await getLayoutMetrics(page, MOBILE_WIDTH);
  const all = [...metrics.cards, ...metrics.blocks];
  const maxRight = all.length ? Math.max(...all.map((rect) => rect.right)) : 0;
  const minLeft = all.length ? Math.min(...all.map((rect) => rect.left)) : 0;
  const minCardWidth = metrics.cards.length ? Math.min(...metrics.cards.map((rect) => rect.width)) : 0;
  const ok = metrics.cards.length === 6
    && all.every((rect) => rect.left >= -1 && rect.right <= MOBILE_WIDTH + 1)
    && minCardWidth >= 200;
  return {
    ok,
    detail: `cards=${metrics.cards.length} minCardWidth=${minCardWidth} minLeft=${minLeft} maxRight=${maxRight}`,
  };
}

export async function test_mobile_items_rendered(page) {
  const info = await page.evaluate(() => {
    const titles = [...document.querySelectorAll('#grid .card .card-title')].map((el) => el.textContent.trim());
    return {
      titles,
      count: document.getElementById('itemCount')?.textContent || '',
      endpoints: [...document.querySelectorAll('#grid .card .endpoint')].map((el) => el.textContent.trim()),
    };
  });
  const ok = info.titles.length === 6
    && new Set(info.titles).size === 6
    && info.titles.every(Boolean)
    && info.count === '6'
    && info.endpoints.every((value) => value.startsWith('https://'));
  return { ok, detail: `titles=${info.titles.length} unique=${new Set(info.titles).size} itemCount=${info.count}` };
}

export async function test_mobile_menu_opens_on_tap(page) {
  const before = await getMenuState(page);
  if (!menuIsClosed(before)) {
    await page.touchscreen.tap(MOBILE_WIDTH - 20, MOBILE_HEIGHT - 20);
    await page.waitForTimeout(100);
  }
  const tapped = await safeTap(page, '#menuToggle');
  if (!tapped.ok) {
    return { ok: false, detail: `tap_error=${tapped.error}` };
  }
  await page.waitForTimeout(150);
  const after = await getMenuState(page);
  const ok = menuIsOpen(after);
  return { ok, detail: `after=${JSON.stringify(after)}` };
}

export async function test_mobile_menu_closes_on_tap_outside(page) {
  let state = await getMenuState(page);
  if (!menuIsOpen(state)) {
    const tapped = await safeTap(page, '#menuToggle');
    if (!tapped.ok) {
      return { ok: false, detail: `tap_error=${tapped.error}` };
    }
    await page.waitForTimeout(150);
    state = await getMenuState(page);
  }
  if (!menuIsOpen(state)) {
    return { ok: false, detail: `menu never opened on tap: ${JSON.stringify(state)}` };
  }
  const outsideTap = await safeTap(page, '.hero h1', 3000, { x: 8, y: 8 });
  if (!outsideTap.ok) {
    return { ok: false, detail: `outside_tap_error=${outsideTap.error}` };
  }
  await page.waitForTimeout(150);
  const after = await getMenuState(page);
  const ok = menuIsClosed(after);
  return { ok, detail: `afterOutsideTap=${JSON.stringify(after)}` };
}

export async function test_mobile_copy_fallback_without_clipboard(page) {
  const { expected, state, pageErrors } = await runCopyScenario(page, 'tap');
  const proof = [...state.evidence, ...state.clipboardWrites].some((value) => value.includes(expected));
  const ok = state.clipboardType === 'undefined'
    && state.execCopyCalls >= 1
    && state.unhandled === 0
    && state.pageErrors === 0
    && pageErrors.length === 0
    && proof
    && state.toastState === 'copied';
  return {
    ok,
    detail: `clipboard=${state.clipboardType} execCopyCalls=${state.execCopyCalls} `
      + `unhandled=${state.unhandled} pageErrors=${pageErrors.length + state.pageErrors} `
      + `proof=${proof} toast=${state.toastState} expected=${expected}`,
  };
}

export async function test_desktop_layout_and_overflow(page) {
  const metrics = await getLayoutMetrics(page, DESKTOP_WIDTH);
  const all = [...metrics.cards, ...metrics.blocks];
  const maxRight = all.length ? Math.max(...all.map((rect) => rect.right)) : 0;
  const ok = metrics.innerWidth === DESKTOP_WIDTH
    && metrics.scrollWidth <= DESKTOP_WIDTH
    && metrics.cards.length === 6
    && all.every((rect) => rect.left >= -1 && rect.right <= DESKTOP_WIDTH + 1)
    && (metrics.cards.length > 0 && metrics.cards.every((rect) => rect.width >= 250));
  return {
    ok,
    detail: `innerWidth=${metrics.innerWidth} scrollWidth=${metrics.scrollWidth} cards=${metrics.cards.length} maxRight=${maxRight}`,
  };
}

export async function test_desktop_menu_click_toggle(page) {
  let state = await getMenuState(page);
  if (!menuIsClosed(state)) {
    await clickOutsideMenu(page);
    await page.waitForTimeout(100);
  }
  await page.locator('#menuToggle').click();
  await page.waitForTimeout(150);
  const opened = await getMenuState(page);
  await clickOutsideMenu(page);
  await page.waitForTimeout(150);
  const closed = await getMenuState(page);
  const ok = menuIsOpen(opened) && menuIsClosed(closed);
  return { ok, detail: `opened=${JSON.stringify(opened)} closed=${JSON.stringify(closed)}` };
}

export async function test_desktop_copy_with_clipboard(page) {
  const { expected, state, pageErrors } = await runCopyScenario(page, 'click');
  const proof = [...state.evidence, ...state.clipboardWrites].some((value) => value.includes(expected));
  const ok = state.unhandled === 0
    && state.pageErrors === 0
    && pageErrors.length === 0
    && proof
    && state.toastState === 'copied';
  return {
    ok,
    detail: `clipboard=${state.clipboardType} writes=${state.clipboardWrites.length} `
      + `execCopyCalls=${state.execCopyCalls} unhandled=${state.unhandled} proof=${proof} `
      + `toast=${state.toastState}`,
  };
}

async function runAll(url, browserPath) {
  const reporter = createReporter('functional');
  const launchOptions = { args: ['--no-sandbox'] };
  if (browserPath) {
    launchOptions.executablePath = browserPath;
  }
  let browser;
  try {
    browser = await chromium.launch(launchOptions);
  } catch (error) {
    reporter.check(false, 'functional.browser_launch', `error=${error.message.split('\n')[0]}`);
    reporter.summary();
    return 1;
  }

  try {
    const mobileContext = await browser.newContext({
      viewport: { width: MOBILE_WIDTH, height: MOBILE_HEIGHT },
      hasTouch: true,
      isMobile: true,
      deviceScaleFactor: 2,
    });
    await mobileContext.addInitScript(mobileInitScript);
    const mobilePage = await mobileContext.newPage();
    const mobileChecks = [
      ['functional.mobile.viewport_width', test_mobile_layout_viewport_width],
      ['functional.mobile.no_horizontal_scroll', test_mobile_no_horizontal_scroll],
      ['functional.mobile.content_fits_viewport', test_mobile_content_fits_viewport],
      ['functional.mobile.items_rendered', test_mobile_items_rendered],
      ['functional.mobile.menu_opens_on_tap', test_mobile_menu_opens_on_tap],
      ['functional.mobile.menu_closes_on_tap_outside', test_mobile_menu_closes_on_tap_outside],
      ['functional.mobile.copy_fallback_without_clipboard', test_mobile_copy_fallback_without_clipboard],
    ];
    try {
      await mobilePage.goto(`${url}/`, { waitUntil: 'domcontentloaded', timeout: 10000 });
      await waitForCards(mobilePage, 6);
    } catch (error) {
      for (const [id] of mobileChecks) {
        reporter.check(false, id, `page_load_error=${error.message.split('\n')[0]}`);
      }
      mobileChecks.length = 0;
    }
    for (const [id, fn] of mobileChecks) {
      try {
        const result = await fn(mobilePage);
        reporter.check(result.ok, id, result.detail);
      } catch (error) {
        reporter.check(false, id, `error=${error.message.split('\n')[0]}`);
      }
    }
    await mobileContext.close();

    const desktopContext = await browser.newContext({
      viewport: { width: DESKTOP_WIDTH, height: DESKTOP_HEIGHT },
      hasTouch: false,
      isMobile: false,
    });
    await desktopContext.addInitScript(desktopInitScript);
    const desktopPage = await desktopContext.newPage();
    const desktopChecks = [
      ['functional.desktop.layout_and_overflow', test_desktop_layout_and_overflow],
      ['functional.desktop.menu_click_toggle', test_desktop_menu_click_toggle],
      ['functional.desktop.copy_with_clipboard', test_desktop_copy_with_clipboard],
    ];
    try {
      await desktopPage.goto(`${url}/`, { waitUntil: 'domcontentloaded', timeout: 10000 });
      await waitForCards(desktopPage, 6);
    } catch (error) {
      for (const [id] of desktopChecks) {
        reporter.check(false, id, `page_load_error=${error.message.split('\n')[0]}`);
      }
      desktopChecks.length = 0;
    }
    for (const [id, fn] of desktopChecks) {
      try {
        const result = await fn(desktopPage);
        reporter.check(result.ok, id, result.detail);
      } catch (error) {
        reporter.check(false, id, `error=${error.message.split('\n')[0]}`);
      }
    }
    await desktopContext.close();
  } finally {
    await browser.close();
  }

  const failed = reporter.summary();
  return failed > 0 ? 1 : 0;
}

async function main() {
  const args = await parseArgs(process.argv.slice(2));
  if (!args.url) {
    throw new Error('--url or --workspace is required');
  }
  try {
    const code = await runAll(args.url, args.browser);
    process.exitCode = code;
  } finally {
    if (args._stack) {
      await args._stack.stop();
    }
  }
}

const invokedDirectly = process.argv[1]
  && import.meta.url === new URL(`file://${process.argv[1]}`).href;

if (invokedDirectly) {
  main().catch((error) => {
    console.error(error.stack || error.message);
    process.exit(2);
  });
}
