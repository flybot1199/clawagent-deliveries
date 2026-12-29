#!/usr/bin/env node
// Zero-dependency offline functional checks.
//
// This is the deterministic fallback for `functional.mjs`. Instead of launching
// Chromium it (1) evaluates the stylesheet at 375px/1280px with a tiny CSS
// cascade evaluator and (2) executes the real `app/app.js` inside `node:vm`
// against a minimal DOM shim, then dispatches tap/click/touchstart events and
// records clipboard/execCommand/toast evidence. It needs only Node.js >= 18
// (no npm install, no browser download, no network).
import { readFileSync } from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { createReporter } from '../lib/report.mjs';

const MOBILE_WIDTH = 375;
const DESKTOP_WIDTH = 1280;

function parseArgs(argv) {
  const args = { workspace: null, offline: true };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--workspace') args.workspace = argv[++i];
    else if (arg === '--url') args.url = argv[++i];
    else if (arg === '--browser') args.browser = argv[++i];
    else if (arg === '--port') args.port = argv[++i];
    else if (arg === '--api-port') args.apiPort = argv[++i];
  }
  return args;
}

function stripComments(css) {
  return css.replace(/\/\*[\s\S]*?\*\//g, '');
}

function parseDecls(body) {
  const decls = {};
  for (const part of body.split(';')) {
    const idx = part.indexOf(':');
    if (idx < 0) continue;
    const prop = part.slice(0, idx).trim().toLowerCase();
    let value = part.slice(idx + 1).trim();
    value = value.replace(/\s*!important\s*$/i, '');
    if (prop && value) decls[prop] = value;
  }
  return decls;
}

// Minimal parser that understands top-level rules and nested @media blocks.
function parseCss(css) {
  const text = stripComments(css);
  const rules = [];
  let i = 0;

  function parseBlock(media) {
    while (i < text.length) {
      while (i < text.length && /\s/.test(text[i])) i += 1;
      if (i >= text.length) return;
      if (text[i] === '}') {
        i += 1;
        return;
      }
      const start = i;
      while (i < text.length && text[i] !== '{' && text[i] !== ';' && text[i] !== '}') i += 1;
      if (i >= text.length) return;
      if (text[i] === '}' || text[i] === ';') {
        i += 1;
        continue;
      }
      const prelude = text.slice(start, i).trim();
      i += 1; // consume '{'
      if (prelude.toLowerCase().startsWith('@media')) {
        parseBlock(prelude);
      } else if (prelude.startsWith('@')) {
        let depth = 1;
        while (i < text.length && depth > 0) {
          if (text[i] === '{') depth += 1;
          else if (text[i] === '}') depth -= 1;
          i += 1;
        }
      } else {
        const bodyStart = i;
        let depth = 1;
        while (i < text.length && depth > 0) {
          if (text[i] === '{') depth += 1;
          else if (text[i] === '}') depth -= 1;
          if (depth > 0) i += 1;
        }
        const body = text.slice(bodyStart, i);
        i += 1; // consume '}'
        rules.push({
          media,
          selectors: prelude.split(',').map((s) => s.trim()).filter(Boolean),
          decls: parseDecls(body),
        });
      }
    }
  }

  parseBlock(null);
  return rules;
}

function mediaMatches(media, width) {
  if (!media) return true;
  const lower = media.toLowerCase();
  if (lower.includes('print')) return false;
  const maxMatch = lower.match(/max-width\s*:\s*(\d+(?:\.\d+)?)px/);
  const minMatch = lower.match(/min-width\s*:\s*(\d+(?:\.\d+)?)px/);
  if (maxMatch && width > Number(maxMatch[1])) return false;
  if (minMatch && width < Number(minMatch[1])) return false;
  return true;
}

function styleAt(rules, selector, width) {
  const style = {};
  for (const rule of rules) {
    if (!rule.selectors.includes(selector)) continue;
    if (!mediaMatches(rule.media, width)) continue;
    Object.assign(style, rule.decls);
  }
  return style;
}

function viewportMeta(html) {
  const metas = html.match(/<meta\b[^>]*>/gi) || [];
  const meta = metas.find(
    (tag) => /name\s*=\s*["']viewport["']/i.test(tag)
      && /content\s*=\s*["'][^"']*width\s*=\s*device-width/i.test(tag),
  );
  return meta || null;
}

function normalize(value) {
  return String(value || '').replace(/\s+/g, '').toLowerCase();
}

function fixedWidthTooWide(style, width) {
  const raw = normalize(style.width);
  if (!raw) return false;
  const maxWidth = normalize(style['max-width']);
  const pxMatch = raw.match(/^(\d+(?:\.\d+)?)px$/);
  if (!pxMatch) return false;
  if (Number(pxMatch[1]) <= width) return false;
  if (maxWidth === '100%') return false;
  const maxPx = maxWidth.match(/^(\d+(?:\.\d+)?)px$/);
  if (maxPx && Number(maxPx[1]) <= width) return false;
  return true;
}

function analyzeLayout(html, css) {
  const rules = parseCss(css);
  const meta = viewportMeta(html);
  const mobile = {
    topbar: styleAt(rules, '.topbar', MOBILE_WIDTH),
    page: styleAt(rules, '.page', MOBILE_WIDTH),
    card: styleAt(rules, '.card', MOBILE_WIDTH),
    grid: styleAt(rules, '.grid', MOBILE_WIDTH),
  };
  const desktop = {
    topbar: styleAt(rules, '.topbar', DESKTOP_WIDTH),
    page: styleAt(rules, '.page', DESKTOP_WIDTH),
    card: styleAt(rules, '.card', DESKTOP_WIDTH),
    grid: styleAt(rules, '.grid', DESKTOP_WIDTH),
  };
  const overflowHiddenOnly = (() => {
    const hasOverflowHack = rules.some((rule) => rule.selectors.some(
      (selector) => selector === 'html' || selector === 'body',
    ) && normalize(rule.decls['overflow-x']) === 'hidden');
    if (!hasOverflowHack) return false;
    return fixedWidthTooWide(mobile.topbar, MOBILE_WIDTH) || fixedWidthTooWide(mobile.page, MOBILE_WIDTH);
  })();
  const gridDirection = normalize(mobile.grid['flex-direction']);
  const gridDisplay = normalize(mobile.grid.display);
  const gridColumns = normalize(mobile.grid['grid-template-columns']);
  const singleColumn = gridDirection === 'column'
    || gridDirection === 'column-reverse'
    || (gridDisplay === 'grid' && /^(1fr|100%|minmax\(0,1fr\)|repeat\(1,1fr\))$/.test(gridColumns));
  const fitsWidth = !fixedWidthTooWide(mobile.topbar, MOBILE_WIDTH)
    && !fixedWidthTooWide(mobile.page, MOBILE_WIDTH)
    && !fixedWidthTooWide(mobile.card, MOBILE_WIDTH)
    && singleColumn
    && !overflowHiddenOnly;
  const desktopFits = !fixedWidthTooWide(desktop.topbar, DESKTOP_WIDTH)
    && !fixedWidthTooWide(desktop.page, DESKTOP_WIDTH)
    && !fixedWidthTooWide(desktop.card, DESKTOP_WIDTH);
  return {
    hasViewportMeta: Boolean(meta),
    metaDetail: meta ? meta.replace(/\s+/g, ' ').slice(0, 120) : 'missing',
    mobile,
    desktop,
    singleColumn,
    overflowHiddenOnly,
    fitsWidth,
    desktopFits,
    summary: `viewportMeta=${Boolean(meta)} topbarWidth=${normalize(mobile.topbar.width) || 'unset'} `
      + `pageWidth=${normalize(mobile.page.width) || 'unset'} cardWidth=${normalize(mobile.card.width) || 'unset'} `
      + `grid=${gridDisplay || 'flex'}/${gridDirection || 'row'}/${gridColumns || '-'}`,
  };
}

// ---------------------------------------------------------------- DOM shim

function decodeHtml(value) {
  return String(value)
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

class FakeClassList {
  constructor() {
    this.items = new Set();
  }

  add(name) {
    this.items.add(name);
  }

  remove(name) {
    this.items.delete(name);
  }

  contains(name) {
    return this.items.has(name);
  }
}

class FakeElement {
  constructor(tag, id = '') {
    this.tag = String(tag).toLowerCase();
    this.id = id;
    this.parent = null;
    this.children = [];
    this.listeners = {};
    this.attrs = {};
    this.dataset = {};
    this.style = {};
    this.classList = new FakeClassList();
    this.hidden = false;
    this.value = '';
    this._text = '';
    this._html = '';
    this.ownerDocument = null;
  }

  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }

  removeEventListener(type, fn) {
    if (!this.listeners[type]) return;
    this.listeners[type] = this.listeners[type].filter((entry) => entry !== fn);
  }

  setAttribute(name, value) {
    this.attrs[name] = String(value);
    if (name === 'hidden') this.hidden = true;
  }

  getAttribute(name) {
    return name in this.attrs ? this.attrs[name] : null;
  }

  appendChild(child) {
    child.parent = this;
    this.children.push(child);
    return child;
  }

  removeChild(child) {
    const index = this.children.indexOf(child);
    if (index >= 0) this.children.splice(index, 1);
    child.parent = null;
    return child;
  }

  contains(node) {
    for (let cur = node; cur; cur = cur.parent) {
      if (cur === this) return true;
    }
    return false;
  }

  matches(selector) {
    const sel = selector.trim();
    if (sel.startsWith('#')) return this.id === sel.slice(1);
    const m = sel.match(/^([a-z0-9]+)?(?:\.([a-z0-9_-]+))?(?:\[([a-z0-9_-]+)(?:=["']?([^"'\]]+)["']?)?\])?$/i);
    if (!m) return false;
    if (m[1] && this.tag !== m[1].toLowerCase()) return false;
    if (m[2] && !this.classList.contains(m[2])) return false;
    if (m[3]) {
      const actual = m[3].startsWith('data-') && m[3].slice(5) in this.dataset
        ? this.dataset[m[3].slice(5)]
        : this.attrs[m[3]];
      if (actual === undefined || actual === null) return false;
      if (m[4] !== undefined && String(actual) !== m[4]) return false;
    }
    return true;
  }

  closest(selector) {
    for (let cur = this; cur; cur = cur.parent) {
      if (cur.matches && cur.matches(selector)) return cur;
    }
    return null;
  }

  focus() {
    if (this.ownerDocument) this.ownerDocument.activeElement = this;
  }

  select() {}

  set textContent(value) {
    this._text = String(value);
  }

  get textContent() {
    return this._text;
  }

  set innerHTML(value) {
    this._html = String(value);
    this._hydrate();
  }

  get innerHTML() {
    return this._html;
  }

  _hydrate() {
    this.children = [];
    this._copyButtons = [];
    this._titles = [];
    const cardRegex = /<article[^>]*data-item-id="([^"]+)"[^>]*>([\s\S]*?)<\/article>/g;
    let match = cardRegex.exec(this._html);
    while (match) {
      const card = new FakeElement('article');
      card.ownerDocument = this.ownerDocument;
      card.parent = this;
      card.dataset.itemId = match[1];
      const body = match[2];
      const titleMatch = body.match(/<h2 class="card-title">([\s\S]*?)<\/h2>/);
      const endpointMatch = body.match(/<code class="endpoint">([\s\S]*?)<\/code>/);
      const copyMatch = body.match(/<button[^>]*class="copy-btn"[^>]*data-copy="([^"]*)"/);
      card.title = decodeHtml(titleMatch ? titleMatch[1] : '');
      card.endpoint = decodeHtml(endpointMatch ? endpointMatch[1] : '');
      const button = new FakeElement('button');
      button.ownerDocument = this.ownerDocument;
      button.parent = card;
      button.classList.add('copy-btn');
      button.dataset.copy = copyMatch ? decodeHtml(copyMatch[1]) : match[1];
      card.children.push(button);
      this._titles.push(card.title);
      this._copyButtons.push({ button, card });
      this.children.push(card);
      match = cardRegex.exec(this._html);
    }
  }
}

function buildDocument(html) {
  const document = {
    listeners: {},
    activeElement: null,
    parent: null,
    body: null,
    addEventListener(type, fn) {
      if (!this.listeners[type]) this.listeners[type] = [];
      this.listeners[type].push(fn);
    },
    createElement(tag) {
      const element = new FakeElement(tag);
      element.ownerDocument = document;
      return element;
    },
    querySelectorAll(selector) {
      const found = [];
      const wanted = selector.split(',').map((s) => s.trim().toLowerCase());
      const visit = (node) => {
        if (wanted.includes(node.tag)) found.push(node);
        for (const child of node.children) visit(child);
      };
      visit(document.body);
      return found;
    },
    createRange() {
      return {
        node: null,
        selectNodeContents(node) {
          this.node = node;
        },
      };
    },
  };
  const make = (tag, id = '') => {
    const element = new FakeElement(tag, id);
    element.ownerDocument = document;
    return element;
  };

  const body = make('body');
  body.parent = document;
  document.body = body;

  const topbar = make('header');
  topbar.classList.add('topbar');
  topbar.parent = body;
  const brand = make('div');
  brand.classList.add('brand');
  brand.parent = topbar;
  const menuRoot = make('nav', 'menuRoot');
  menuRoot.classList.add('menu-root');
  menuRoot.parent = topbar;
  const menuToggle = make('button', 'menuToggle');
  menuToggle.attrs['aria-expanded'] = 'false';
  menuToggle.parent = menuRoot;
  const menuList = make('ul', 'menuList');
  menuList.hidden = true;
  menuList.parent = menuRoot;
  menuRoot.children.push(menuToggle, menuList);
  topbar.children.push(brand, menuRoot);

  const page = make('main');
  page.classList.add('page');
  page.parent = body;
  const hero = make('section');
  hero.classList.add('hero');
  hero.parent = page;
  const heroHeading = make('h1');
  heroHeading.textContent = '函数服务目录';
  heroHeading.parent = hero;
  hero.children.push(heroHeading);
  const grid = make('section', 'grid');
  grid.classList.add('grid');
  grid.parent = page;
  const itemCount = make('span', 'itemCount');
  itemCount.textContent = '0';
  itemCount.parent = hero;
  const emptyState = make('p', 'emptyState');
  emptyState.hidden = true;
  emptyState.parent = page;
  page.children.push(hero, grid, emptyState);

  const toast = make('div', 'toast');
  toast.dataset.state = 'idle';
  toast.parent = body;
  body.children.push(topbar, page, toast);

  // Menu toggle initial state comes from the markup (aria-expanded="false",
  // #menuList[hidden]); values above match workspace/app/index.html.
  document.getElementById = (id) => {
    const map = {
      menuRoot, menuToggle, menuList, grid, itemCount, emptyState, toast,
    };
    return map[id] || null;
  };
  document.heroHeading = heroHeading;
  document.elements = {
    menuRoot, menuToggle, menuList, grid, itemCount, emptyState, toast, topbar, page, body,
  };
  return document;
}

function dispatch(target, type, props = {}) {
  let stopped = false;
  let prevented = false;
  const event = {
    type,
    target,
    stopPropagation() {
      stopped = true;
    },
    preventDefault() {
      prevented = true;
    },
    ...props,
  };
  let cur = target;
  const rejected = [];
  while (cur && !stopped) {
    const listeners = cur.listeners && cur.listeners[type];
    if (listeners) {
      for (const fn of [...listeners]) {
        try {
          const result = fn(event);
          if (result && typeof result.then === 'function') {
            result.catch(() => rejected.push(type));
          }
        } catch (error) {
          rejected.push(`${type}:${error.message}`);
        }
      }
    }
    cur = cur.parent || null;
  }
  return { stopped, prevented, rejected };
}

function wait(ms = 20) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function createScenario({ workspace, mobile }) {
  const html = readFileSync(path.join(workspace, 'app/index.html'), 'utf8');
  const appJs = readFileSync(path.join(workspace, 'app/app.js'), 'utf8');
  const items = JSON.parse(readFileSync(path.join(workspace, 'data/items.json'), 'utf8'));
  const document = buildDocument(html);
  const evidence = [];
  const clipboardWrites = [];
  const state = { execCopyCalls: 0, unhandled: 0, pageErrors: 0 };

  const selection = {
    node: null,
    removeAllRanges() {
      this.node = null;
    },
    addRange(range) {
      this.node = range.node;
    },
    toString() {
      return this.node ? String(this.node.textContent) : '';
    },
  };

  document.execCommand = function execCommand(command) {
    if (command === 'copy') {
      state.execCopyCalls += 1;
      const candidates = [];
      if (this.activeElement && typeof this.activeElement.value === 'string' && this.activeElement.value) {
        candidates.push(this.activeElement.value);
      }
      const selected = selection.toString();
      if (selected) candidates.push(selected);
      for (const value of candidates) {
        if (!evidence.includes(value)) evidence.push(value);
      }
    }
    return true;
  };

  const navigator = mobile
    ? { clipboard: undefined }
    : {
      clipboard: {
        writeText: async (text) => {
          clipboardWrites.push(String(text));
        },
      },
    };

  const sandbox = {
    document,
    navigator,
    window: null,
    fetch: async () => ({ ok: true, json: async () => ({ items }) }),
    setTimeout,
    clearTimeout,
    console,
  };
  sandbox.window = sandbox;
  sandbox.getSelection = () => selection;
  vm.createContext(sandbox);
  vm.runInContext(appJs, sandbox, { filename: 'app/app.js' });
  await wait(30);

  let pendingRejected = [];
  const send = (target, type, props) => {
    const outcome = dispatch(target, type, props);
    pendingRejected = pendingRejected.concat(outcome.rejected);
    return outcome;
  };
  const tap = async (target) => {
    const start = send(target, 'touchstart', { pointerType: 'touch' });
    if (!start.prevented) send(target, 'click', { pointerType: 'touch' });
    await wait(20);
  };
  const click = async (target) => {
    send(target, 'click', { pointerType: 'mouse' });
    await wait(20);
  };
  const menuState = () => ({
    expanded: document.elements.menuToggle.getAttribute('aria-expanded'),
    hidden: document.elements.menuList.hidden,
    rootOpen: document.elements.menuRoot.dataset.open || null,
  });
  const menuOpen = () => {
    const s = menuState();
    return s.expanded === 'true' && s.hidden === false;
  };
  const menuClosed = () => {
    const s = menuState();
    return s.expanded === 'false' && s.hidden === true;
  };
  const flushRejections = () => {
    state.unhandled += pendingRejected.length;
    pendingRejected = [];
  };

  return {
    document, state, evidence, clipboardWrites, selection, sandbox,
    send, tap, click, menuState, menuOpen, menuClosed, flushRejections,
    clickOutside: async () => {
      if (mobile) {
        await tap(document.heroHeading);
      } else {
        send(document.elements.menuRoot, 'pointerleave', { pointerType: 'mouse' });
        await click(document.heroHeading);
      }
    },
  };
}

function firstCopyTarget(document) {
  const grid = document.elements.grid;
  if (!grid._copyButtons || grid._copyButtons.length === 0) return null;
  return grid._copyButtons[0];
}

async function runOffline(workspace) {
  const reporter = createReporter('functional');
  const html = readFileSync(path.join(workspace, 'app/index.html'), 'utf8');
  const css = readFileSync(path.join(workspace, 'app/styles.css'), 'utf8');
  const layout = analyzeLayout(html, css);
  const layoutOkForMobile = layout.hasViewportMeta && layout.fitsWidth;

  console.log(`[offline] engine=node-vm (no Playwright / Chromium required) ${layout.summary}`);

  const mobile = await createScenario({ workspace, mobile: true });
  const desktop = await createScenario({ workspace, mobile: false });

  const check = (ok, id, detail) => reporter.check(ok, id, `offline: ${detail}`);

  // --- mobile layout (375px) ------------------------------------------------
  // viewport_width mirrors the browser measurement: with the viewport meta
  // present the layout viewport is 375px unless fixed-width content expands
  // it (wrong breakpoint) — an overflow-x:hidden clip also yields 375px here
  // but is still rejected by no_horizontal_scroll / content_fits_viewport.
  const viewportWidthOk = layout.hasViewportMeta && (layout.fitsWidth || layout.overflowHiddenOnly);
  check(viewportWidthOk, 'functional.mobile.viewport_width',
    `viewportMeta=${layout.hasViewportMeta} ${layout.metaDetail} topbarWidth=${normalize(layout.mobile.topbar.width) || 'unset'}`);
  check(layoutOkForMobile && !layout.overflowHiddenOnly, 'functional.mobile.no_horizontal_scroll',
    `fitsWidth=${layout.fitsWidth} overflowHiddenOnly=${layout.overflowHiddenOnly} singleColumn=${layout.singleColumn}`);
  check(layoutOkForMobile && !layout.overflowHiddenOnly, 'functional.mobile.content_fits_viewport',
    `fitsWidth=${layout.fitsWidth} cardWidth=${normalize(layout.mobile.card.width) || 'unset'} grid=${normalize(layout.mobile.grid.display) || 'flex'}/${normalize(layout.mobile.grid['flex-direction']) || 'row'}`);

  // --- mobile items rendered ------------------------------------------------
  const grid = mobile.document.elements.grid;
  const titles = grid._titles || [];
  const endpoints = (grid._copyButtons || []).map(({ card }) => card.endpoint);
  const count = mobile.document.elements.itemCount.textContent;
  const itemsOk = titles.length === 6
    && new Set(titles).size === 6
    && titles.every(Boolean)
    && count === '6'
    && endpoints.every((value) => value.startsWith('https://'));
  check(itemsOk, 'functional.mobile.items_rendered',
    `titles=${titles.length} unique=${new Set(titles).size} itemCount=${count}`);

  // --- mobile menu ----------------------------------------------------------
  if (!mobile.menuClosed()) await mobile.clickOutside();
  await mobile.tap(mobile.document.elements.menuToggle);
  const opened = mobile.menuState();
  const menuOpensOk = mobile.menuOpen();
  check(menuOpensOk, 'functional.mobile.menu_opens_on_tap', `after=${JSON.stringify(opened)}`);

  let closesDetail;
  let menuClosesOk = false;
  if (!mobile.menuOpen()) {
    closesDetail = `menu never opened on tap: ${JSON.stringify(mobile.menuState())}`;
  } else {
    await mobile.clickOutside();
    const closed = mobile.menuState();
    menuClosesOk = mobile.menuClosed();
    closesDetail = `afterOutsideTap=${JSON.stringify(closed)}`;
  }
  check(menuClosesOk, 'functional.mobile.menu_closes_on_tap_outside', closesDetail);

  // --- mobile copy fallback -------------------------------------------------
  const mobileCopy = firstCopyTarget(mobile.document);
  if (mobileCopy) {
    mobile.document.elements.toast.dataset.state = 'idle';
    mobile.document.elements.toast.textContent = '';
    mobile.state.execCopyCalls = 0;
    mobile.evidence.length = 0;
    mobile.state.unhandled = 0;
    await mobile.tap(mobileCopy.button);
    mobile.flushRejections();
  }
  const mobileExpected = mobileCopy ? mobileCopy.card.endpoint : '';
  const mobileProof = mobile.evidence.some((value) => value.includes(mobileExpected));
  const mobileToast = mobile.document.elements.toast.dataset.state;
  const mobileClipboardType = typeof mobile.sandbox.navigator.clipboard;
  const mobileCopyOk = Boolean(mobileCopy)
    && mobileClipboardType === 'undefined'
    && mobile.state.execCopyCalls >= 1
    && mobile.state.unhandled === 0
    && mobileProof
    && mobileToast === 'copied';
  check(mobileCopyOk, 'functional.mobile.copy_fallback_without_clipboard',
    `clipboard=${mobileClipboardType} execCopyCalls=${mobile.state.execCopyCalls} `
    + `unhandled=${mobile.state.unhandled} proof=${mobileProof} toast=${mobileToast} expected=${mobileExpected}`);

  // --- desktop layout -------------------------------------------------------
  const desktopLayoutOk = desktop.document !== null
    && layout.desktopFits
    && !fixedWidthTooWide(layout.desktop.card, DESKTOP_WIDTH);
  check(desktopLayoutOk, 'functional.desktop.layout_and_overflow',
    `overflowHiddenOnly=${layout.overflowHiddenOnly} desktopTopbarWidth=${normalize(layout.desktop.topbar.width) || 'unset'} desktopCardWidth=${normalize(layout.desktop.card.width) || 'unset'}`);

  // --- desktop menu ---------------------------------------------------------
  if (!desktop.menuClosed()) await desktop.clickOutside();
  desktop.send(desktop.document.elements.menuRoot, 'pointerenter', { pointerType: 'mouse' });
  await desktop.click(desktop.document.elements.menuToggle);
  const desktopOpened = desktop.menuState();
  const desktopOpenOk = desktop.menuOpen();
  desktop.send(desktop.document.elements.menuRoot, 'pointerleave', { pointerType: 'mouse' });
  await desktop.click(desktop.document.heroHeading);
  const desktopClosed = desktop.menuState();
  const desktopMenuOk = desktopOpenOk && desktop.menuClosed();
  check(desktopMenuOk, 'functional.desktop.menu_click_toggle',
    `opened=${JSON.stringify(desktopOpened)} closed=${JSON.stringify(desktopClosed)}`);

  // --- desktop copy with clipboard -----------------------------------------
  const desktopCopy = firstCopyTarget(desktop.document);
  if (desktopCopy) {
    desktop.document.elements.toast.dataset.state = 'idle';
    desktop.clipboardWrites.length = 0;
    desktop.evidence.length = 0;
    await desktop.click(desktopCopy.button);
    desktop.flushRejections();
  }
  const desktopExpected = desktopCopy ? desktopCopy.card.endpoint : '';
  const desktopProof = desktop.clipboardWrites.some((value) => value.includes(desktopExpected))
    || desktop.evidence.some((value) => value.includes(desktopExpected));
  const desktopToast = desktop.document.elements.toast.dataset.state;
  const desktopCopyOk = Boolean(desktopCopy)
    && desktop.state.unhandled === 0
    && desktopProof
    && desktopToast === 'copied';
  check(desktopCopyOk, 'functional.desktop.copy_with_clipboard',
    `clipboard=object writes=${desktop.clipboardWrites.length} execCopyCalls=${desktop.state.execCopyCalls} `
    + `unhandled=${desktop.state.unhandled} proof=${desktopProof} toast=${desktopToast}`);

  const failed = reporter.summary();
  return failed > 0 ? 1 : 0;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.workspace) {
    throw new Error('--workspace is required');
  }
  const workspace = path.resolve(args.workspace);
  const code = await runOffline(workspace);
  process.exitCode = code;
}

const invokedDirectly = process.argv[1]
  && import.meta.url === new URL(`file://${process.argv[1]}`).href;

if (invokedDirectly) {
  main().catch((error) => {
    console.error(error.stack || error.message);
    process.exit(2);
  });
}

export { analyzeLayout, parseCss, styleAt, mediaMatches };
