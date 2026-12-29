import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const installed = () => existsSync(join(here, 'node_modules/playwright/package.json'));
const names = ['chromium', 'edge', 'edge-dev', 'chrome', 'firefox'];

export function browserNames(input) {
  const result = input.split(',').map(s => {
    const key = s.trim().toLowerCase();
    return ({ builtin: 'chromium', msedge: 'edge', 'msedge-dev': 'edge-dev' })[key] ?? key;
  });
  if (result.some(s => !names.includes(s))) throw new Error(`--browser 可选 ${names.join(', ')}`);
  return result;
}

function nativePath(name) {
  const [mac, linux, win] = {
    chrome: ['Google Chrome', 'google-chrome', 'Google/Chrome/Application/chrome.exe'],
    edge: ['Microsoft Edge', 'microsoft-edge', 'Microsoft/Edge/Application/msedge.exe'],
    'edge-dev': ['Microsoft Edge Dev', 'microsoft-edge-dev', 'Microsoft/Edge Dev/Application/msedge.exe'],
  }[name];
  const { ProgramFiles, LOCALAPPDATA } = process.env;
  const paths = process.platform === 'darwin'
    ? ['/Applications', join(homedir(), 'Applications')].map(dir => join(dir, mac + '.app', 'Contents/MacOS', mac))
    : process.platform === 'win32'
      ? [ProgramFiles, process.env['ProgramFiles(x86)'], LOCALAPPDATA].filter(Boolean).map(dir => join(dir, win))
      : ['/usr/bin', '/usr/local/bin'].map(dir => join(dir, linux));
  return paths.find(path => existsSync(path));
}

// 只检查程序文件。绝不接管现有浏览器或读取日常用户配置。
export function browserInventory() {
  const pw = installed() ? require('playwright') : null;
  return names.map(name => {
    const managed = name === 'chromium' || name === 'firefox';
    const available = managed ? !!pw && existsSync(pw[name].executablePath()) : !!nativePath(name);
    return { name, managed, available };
  });
}

// macOS 按应用名绑定时，同名的常用浏览器可能被选中。只查实例数量，不查看其窗口内容。
function applicationConflict(exe) {
  if (process.platform !== 'darwin') return undefined;
  try {
    const bundle = dirname(dirname(dirname(exe)));
    const count = execFileSync('/usr/bin/osascript', ['-l', 'JavaScript', '-e', `
      ObjC.import('AppKit');
      const id = $.NSBundle.bundleWithPath(${JSON.stringify(bundle)}).bundleIdentifier;
      $.NSRunningApplication.runningApplicationsWithBundleIdentifier(id).count;
    `], { encoding: 'utf8', timeout: 3000 });
    return Number(count) > 0;
  } catch { return undefined; }
}

function workArea(page) {
  if (process.platform === 'darwin') {
    // Firefox 和 Chromium 对刘海、菜单栏及 Dock 的估算不同，统一用 macOS 的逻辑点。
    try {
      return JSON.parse(execFileSync('/usr/bin/osascript', ['-l', 'JavaScript', '-e', `
        ObjC.import('AppKit');
        const f = $.NSScreen.mainScreen.visibleFrame;
        const primary = $.NSScreen.screens.objectAtIndex(0).frame.size.height;
        JSON.stringify({ left:f.origin.x, top:primary-f.origin.y-f.size.height, width:f.size.width, height:f.size.height });
      `], { encoding: 'utf8', timeout: 3000 }));
    } catch { /* 无 AppKit 时用浏览器提供的可用区域 */ }
  }
  return page.evaluate(() => ({
    left: screen.availLeft || 0, top: screen.availTop || 0,
    width: screen.availWidth, height: screen.availHeight,
  }));
}

export function tile(area, count) {
  const gap = 10;
  const cols = count === 1 ? 1 : count === 3 && area.width >= 1540 ? 3 : 2;
  const rows = Math.ceil(count / cols);
  const width = Math.min(1160, Math.floor((area.width - gap * (cols + 1)) / cols));
  const height = Math.min(1000, Math.floor((area.height - gap * (rows + 1)) / rows));
  if (width < 380 || height < 280) throw new Error('当前屏幕无法平铺，请减小 --batch-size');
  return Array.from({ length: count }, (_, i) => {
    const row = Math.floor(i / cols);
    const n = Math.min(cols, count - row * cols);
    return {
      left: Math.round(area.left + (area.width - n * width - (n - 1) * gap) / 2 + (i % cols) * (width + gap)),
      top: Math.round(area.top + (area.height - rows * height - (rows - 1) * gap) / 2 + row * (height + gap)),
      width, height,
    };
  });
}

async function placeWindow(page, name, rect) {
  if (name === 'firefox') {
    // Firefox 只允许脚本移动由它自己新建的窗口。临时空白页不会访问网站。
    const source = page;
    const popup = source.waitForEvent('popup', { timeout: 5000 });
    const [child] = await Promise.all([popup, source.evaluate(({ left, top, width, height }) => {
      window.open('about:blank', '_blank', `popup=1,left=${left},top=${top},width=${width},height=${height - 100}`);
    }, rect)]);
    await source.close();
    page = child;
    await page.evaluate(({ left, top, width, height }) => {
      window.resizeTo(width, height);
      window.moveTo(left, top);
    }, rect);
  } else {
    const cdp = await page.context().newCDPSession(page);
    try {
      const { windowId } = await cdp.send('Browser.getWindowForTarget');
      await cdp.send('Browser.setWindowBounds', { windowId, bounds: rect });
    } finally {
      await cdp.detach();
    }
  }
  return page;
}

async function checkPlacement({ page, rect, name }) {
  for (let i = 0; i < 12; i++) {
    const observed = await page.evaluate(() => ({
      left: screenX, top: screenY, width: outerWidth, height: outerHeight, visible: document.visibilityState === 'visible',
    }));
    if (observed.visible && Object.keys(rect).every(k => Math.abs(observed[k] - rect[k]) <= 3)) return;
    await sleep(100);
  }
  throw new Error(`${name} 窗口未能按指定区域独立显示`);
}

// 浏览器进程按需复用，每篇独立 context，下载凭据也只在该窗口中使用。
export function createWindows(opts) {
  const browsers = new Map();
  async function getBrowser(name) {
    if (browsers.has(name)) return browsers.get(name);
    if (!installed()) {
      execFileSync('npm', ['install', '--no-save', '--prefix', here, 'playwright'], { stdio: 'inherit' });
    }
    const pw = require('playwright');
    const engine = name === 'firefox' ? pw.firefox : pw.chromium;
    const launch = { headless: !!opts.headless, timeout: 20_000 };
    if (name === 'chromium' || name === 'firefox') {
      if (!existsSync(engine.executablePath())) {
        execFileSync(process.execPath, [join(here, 'node_modules/playwright/cli.js'), 'install', name],
          { stdio: 'inherit', cwd: here, env: { ...process.env, PLAYWRIGHT_SKIP_BROWSER_GC: '1' } });
      }
    } else {
      launch.executablePath = nativePath(name);
      if (!launch.executablePath) throw new Error(`找不到 ${name} 浏览器`);
    }
    const conflict = opts.mode === 'auto' ? applicationConflict(launch.executablePath || engine.executablePath()) : undefined;
    const entry = { browser: await engine.launch(launch), conflict };
    browsers.set(name, entry);
    return entry;
  }

  async function open(count) {
    const windows = [];
    let layout;
    let name;
    try {
      for (let i = 0; i < count; i++) {
        name = opts.browsers[i % opts.browsers.length];
        if (name === 'edge' && !nativePath('edge') && nativePath('edge-dev')) name = 'edge-dev';
        const { browser, conflict } = await getBrowser(name);
        const context = await browser.newContext({ viewport: null, acceptDownloads: false, serviceWorkers: 'block' });
        let page = await context.newPage();
        if (!opts.headless) {
          layout ??= tile(await workArea(page), count);
          page = await placeWindow(page, name, layout[i]);
        }
        windows.push({ page, context, name, conflict, rect: layout?.[i] });
      }
      if (layout) await Promise.all(windows.map(checkPlacement));
      return windows;
    } catch (error) {
      throw new Error(`${name} 准备失败，${error.message.split('\n')[0]}`, { cause: error });
    }
  }
  return { open, close: () => Promise.all([...browsers.values()].map(entry => entry.browser.close())) };
}
