import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtempSync, readFileSync, readdirSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { run } from '../download.mjs';
import { browserNames, tile } from '../windows.mjs';

const pdf = Buffer.from('%PDF-1.6\n' + 'a'.repeat(1200) + '\n%%EOF\n');
const doi = id => '10.9999/' + id;
const file = (dir, id) => join(dir, '10_9999_' + id + '.pdf');
const link = id => `<a href="/download/${id}.pdf">PDF</a>`;

function temp(t) {
  const dir = mkdtempSync(join(tmpdir(), 'doi-test-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return dir;
}

// 真实 Chromium 只访问本机的模拟站点。用服务器收到请求的时间独立核对批次、预览与下载次序。
async function fixture(t, pages) {
  const dir = temp(t);
  const events = [];
  const logs = [];
  const site = createServer(async (req, res) => {
    if (req.url === '/favicon.ico') return res.writeHead(204).end();
    events.push({ path: req.url, ms: performance.now() });
    const { status = 200, body, delay = 0, headers = {} } = pages[req.url] || { status: 500, body: 'unexpected' };
    if (delay) await sleep(delay);
    res.writeHead(status, { 'content-type': Buffer.isBuffer(body) ? 'application/pdf' : 'text/html; charset=utf-8', ...headers });
    res.end(body);
    if (Buffer.isBuffer(body)) events.push({ path: 'end' + req.url, ms: performance.now() });
  });
  await new Promise(resolve => site.listen(0, '127.0.0.1', resolve));
  t.after(() => { site.close(); site.closeAllConnections(); });
  const origin = `http://127.0.0.1:${site.address().port}`;
  return {
    dir, events, logs,
    execute: (ids, extra = [], timing = {}) => run([...ids.map(doi), ...extra, '--out', dir, '--headless'],
      { origin, print: line => logs.push(line), settleMs: 350, verifyMs: 6000, ...timing }),
  };
}

test('非法并发、冲突模式和文件名碰撞在启动前失败', async () => {
  for (const n of ['0', '-1', '5', '1.2', 'NaN', '3e0', ''])
    await assert.rejects(run(['--batch-size=' + n]), /batch-size/);
  await assert.rejects(run(['--download-concurrency', '4']), /download-concurrency/);
  await assert.rejects(run(['--headless', '--manual']), /manual/);
  await assert.rejects(run(['--auto', '--manual']), /manual/);
  await assert.rejects(run(['--mode=unknown']), /mode/);
  await assert.rejects(run(['--check-windows', '--headless']), /headless/);
  await assert.rejects(run(['--browser=unknown']), /browser/);
  await assert.rejects(run([doi('abc-d'), doi('abc.d')]), /同一个文件名/);
});

test('已有 PDF、清单去重、异常文件保护不需要启动浏览器', async t => {
  const dir = temp(t);
  writeFileSync(file(dir, 'one'), pdf);
  writeFileSync(file(dir, 'bad'), '%PDF-1.6\ninterrupted');
  writeFileSync(file(dir, 'tiny'), '%PDF-1.0\n%%EOF');
  const list = join(dir, 'list.txt');
  writeFileSync(list, '# 本地测试\nhttps://doi.org/10.9999/one\ndoi: 10.9999/ONE\n');
  const logs = [];
  const config = { print: line => logs.push(line) };
  assert.equal(await run(['-f', list, '-o', dir, '--manual'], config), 0);
  assert.equal(logs.filter(s => s.startsWith('existing ')).length, 1);
  assert.equal(await run([doi('bad'), doi('tiny'), '-o', dir], config), 2);
  assert.equal(logs.filter(s => s.startsWith('invalid-existing ')).length, 2);
  assert.equal(logs.filter(s => s.includes('无需启动浏览器')).length, 2);
  assert.equal(readFileSync(file(dir, 'bad'), 'utf8'), '%PDF-1.6\ninterrupted');
});

test('通过符号链接执行命令时也要真的完成预检', t => {
  const dir = temp(t);
  const alias = join(dir, 'alias.mjs');
  symlinkSync(new URL('../download.mjs', import.meta.url), alias);
  writeFileSync(file(dir, 'one'), pdf);
  const stdout = execFileSync(process.execPath, [alias, doi('one'), '--out', dir], { encoding: 'utf8' });
  assert.match(stdout, /existing  10\.9999\/one/);
  assert.match(stdout, /无需启动浏览器/);
});

test('默认 3+1，预检后分批，先等验证再串行下载，缺失不影响下一批', async t => {
  const { dir, events, logs, execute } = await fixture(t, {
    '/10.9999/slow': { body: '<title>你是机器人吗？</title><script>setTimeout(()=>location.replace("/done"),3100)</script>' },
    '/done': { body: link('slow') },
    '/10.9999/embed': { body: '<iframe id="pdf" src="/download/embed.pdf"></iframe>' },
    '/10.9999/missing': { body: '<h1>未找到该文献</h1>' },
    '/10.9999/end': { body: link('end') },
    '/download/slow.pdf': { body: pdf, delay: 200 },
    '/download/embed.pdf': { body: pdf, delay: 150 },
    '/download/end.pdf': { body: pdf },
  });
  writeFileSync(file(dir, 'cached'), pdf);
  assert.equal(await execute(['slow', 'cached', 'embed', 'missing', 'end']), 2);
  assert.deepEqual(events.map(e => e.path), [
    '/10.9999/slow', '/10.9999/embed', '/10.9999/missing', '/done',
    '/download/slow.pdf', 'end/download/slow.pdf', '/download/embed.pdf', 'end/download/embed.pdf',
    '/10.9999/end', '/download/end.pdf', 'end/download/end.pdf',
  ]);
  for (const i of [1, 2]) assert.ok(events[i].ms - events[i-1].ms >= 700 && events[i].ms - events[i-1].ms < 2000);
  assert.ok(logs.some(s => s.startsWith('not-found  10.9999/missing')));
  assert.equal(readdirSync(dir).length, 4);
  for (const id of ['slow','cached','embed','end']) assert.deepEqual(readFileSync(file(dir, id)), pdf);
});

test('允许 4 页，区分 404、无链接、验证超时和伪 PDF，失败不破坏原件', async t => {
  const { dir, logs, execute } = await fixture(t, {
    '/10.9999/unknown': { body: '<p>Unknown page</p>' },
    '/10.9999/timeout': { body: '<title>Are you a robot?</title>' },
    '/10.9999/404': { status: 404, body: 'Not Found' },
    '/10.9999/bad': { body: link('bad') },
    '/download/bad.pdf': { body: '<html>error</html>' },
  });
  writeFileSync(file(dir, 'bad'), pdf);
  assert.equal(await execute(['unknown', 'timeout', '404', 'bad'], ['--batch-size=4', '--force'], { verifyMs: 850 }), 2);
  for (const status of ['no-pdf', 'captcha-timeout', 'page-http-404', 'invalid-pdf'])
    assert.ok(logs.some(s => s.startsWith(status + '  ')), logs.join('\n'));
  assert.deepEqual(readFileSync(file(dir, 'bad')), pdf);
  assert.equal(readdirSync(dir).length, 1);
});

test('首个页面 HTTP 429 停止开页，不重试', async t => {
  const { dir, events, logs, execute } = await fixture(t, {
    '/10.9999/throttle': { status: 429, body: 'Too many requests' },
  });
  assert.equal(await execute(['throttle', 'skip', 'later', 'last']), 3);
  assert.deepEqual(events.map(e => e.path), ['/10.9999/throttle']);
  assert.equal(logs.filter(s => s.startsWith('deferred ')).length, 3);
  assert.deepEqual(readdirSync(dir), []);
});

test('下载返回 403 时保留已保存 PDF，后续下载和批次均停止', async t => {
  const { dir, events, execute } = await fixture(t, {
    '/10.9999/ok': { body: link('ok') },
    '/10.9999/blocked': { body: link('blocked') },
    '/10.9999/later': { body: link('later') },
    '/download/ok.pdf': { body: pdf },
    '/download/blocked.pdf': { status: 403, body: 'Forbidden' },
  });
  assert.equal(await execute(['ok', 'blocked', 'later', 'last']), 3);
  assert.equal(events.at(-1).path, '/download/blocked.pdf');
  assert.deepEqual(readdirSync(dir), ['10_9999_ok.pdf']);
});

test('第二页提示限流时，等待中的页面记为暂缓，不能误报验证超时', async t => {
  const { logs, events, execute } = await fixture(t, {
    '/10.9999/waiting': { body: '<title>你是机器人吗？</title>' },
    '/10.9999/limit': { body: '<h1>访问过于频繁</h1>' },
  });
  assert.equal(await execute(['waiting', 'limit', 'later']), 3);
  assert.deepEqual(events.map(e => e.path), ['/10.9999/waiting', '/10.9999/limit']);
  assert.ok(logs.includes('deferred  10.9999/waiting'), logs.join('\n'));
  assert.ok(logs.includes('blocked  10.9999/limit'));
});

test('缺失提示页带有别的 PDF 时不下载，文件链接 404 单独报告', async t => {
  const { dir, logs, events, execute } = await fixture(t, {
    '/10.9999/notfound': { body: '<p>Sci-Hub does not have the requested document</p>' + link('unrelated') },
    '/10.9999/gone': { body: link('gone') },
    '/download/gone.pdf': { status: 404, body: 'Not Found' },
  });
  assert.equal(await execute(['notfound', 'gone']), 2);
  assert.ok(!events.some(e => e.path === '/download/unrelated.pdf'), logs.join('\n'));
  assert.ok(logs.some(s => s.startsWith('not-found  10.9999/notfound')));
  assert.ok(logs.includes('pdf-not-found  10.9999/gone'));
  assert.deepEqual(readdirSync(dir), []);
});

test('显式开启双下载，执行中最多两份，成功才原子替换', async t => {
  const { dir, events, execute } = await fixture(t, {
    '/10.9999/a': { body: link('a') },
    '/10.9999/b': { body: link('b') },
    '/10.9999/c': { body: link('c') },
    '/download/a.pdf': { body: pdf, delay: 200 },
    '/download/b.pdf': { body: pdf, delay: 200 },
    '/download/c.pdf': { body: pdf, delay: 200 },
  });
  writeFileSync(file(dir, 'a'), 'old');
  assert.equal(await execute(['a', 'b', 'c'], ['--download-concurrency', '2', '--force']), 0);
  let active = 0, peak = 0;
  for (const {path} of events) {
    if (path.startsWith('/download/')) active++;
    if (path.startsWith('end/download/')) active--;
    peak = Math.max(peak, active);
  }
  assert.equal(peak, 2);
  assert.equal(active, 0);
  assert.deepEqual(readFileSync(file(dir, 'a')), pdf);
  assert.equal(readdirSync(dir).length, 3);
});

test('回放验证页和中文 404，保留同批成功结果', async t => {
  const { dir, logs, events, execute } = await fixture(t, {
    '/10.9999/control': { body: '<title>你是机器人吗？</title><script>setTimeout(()=>location.replace("/no-record"),150)</script>' },
    '/no-record': {
      status: 404,
      body: '<title>Sci-Hub: 未找到与您的请求匹配的文章</title><p>10.0000/paper-download-missing-test 我没有找到与您的请求匹配的论文 :(</p>',
    },
    '/10.9999/match': { body: link('match') },
    '/download/match.pdf': { body: pdf },
  });
  assert.equal(await execute(['control', 'match']), 2);
  assert.ok(logs.some(s => s.startsWith('not-found  10.9999/control')), logs.join('\n'));
  assert.deepEqual(events.map(e => e.path), [
    '/10.9999/control', '/no-record', '/10.9999/match', '/download/match.pdf', 'end/download/match.pdf',
  ]);
  assert.deepEqual(readdirSync(dir), ['10_9999_match.pdf']);
});

test('平铺遵守屏幕偏移量和可用区域，三窗、四窗互不覆盖', () => {
  assert.deepEqual(browserNames('builtin,edge,chrome,firefox'), ['chromium','edge','chrome','firefox']);
  for (const [width, height] of [[1710,984],[1366,720],[1920,1040],[1024,680],[2560,1400]]) {
    for (const n of [1,2,3,4]) {
      const area = { left: -1000, top: 39, width, height };
      const rects = tile(area, n);
      assert.equal(rects.length, n);
      for (const [i,r] of rects.entries()) {
        assert.ok(r.left >= area.left && r.top >= area.top);
        assert.ok(r.left+r.width <= area.left+width && r.top+r.height <= area.top+height);
        for (const s of rects.slice(i+1))
          assert.ok(s.left >= r.left+r.width || s.top >= r.top+r.height || r.left >= s.left+s.width);
      }
    }
  }
});

test('浏览器启动失败仅返回未访问清单，由 Agent 判断备选', async t => {
  const { chromium } = await import('playwright');
  const launch = t.mock.method(chromium, 'launch', async () => { throw new Error('模拟本地启动失败'); });
  const { events, logs, execute } = await fixture(t, {});
  assert.equal(await execute(['pending1','pending2']), 4);
  assert.equal(launch.mock.callCount(), 1);
  assert.deepEqual(events, []);
  assert.ok(logs.some(s=>s.includes('BROWSER_UNAVAILABLE')));
  assert.ok(logs.some(s=>s.includes('10.9999/pending1 10.9999/pending2')));
  assert.equal(logs.filter(s=>s.startsWith('deferred ')).length,2);
});

test('自动模式只提示普通全文按钮，验证界面和人工模式都不触发 CUA', async t => {
  const { chromium } = await import('playwright');
  const { inspectPaper } = await import('../paper-page.mjs');
  const browser = await chromium.launch({headless:true});
  t.after(()=>browser.close());
  const origin = 'http://127.0.0.1:1';
  for (const [mode, title, expected] of [['auto','文献','action-timeout'],['manual','文献','action-timeout'],['auto','你是机器人吗？','captcha-timeout']]) {
    const p = await browser.newPage();
    await p.route('**/*', r=>r.fulfill({contentType:'text/html; charset=utf-8',
      body:`<title>${title}</title><button onclick="document.title='误点'">展开全文</button>`}));
    const logs=[];
    const result = await inspectPaper(p,doi('demo'),{origin,mode,verifyMs:700,settleMs:600,conflict:true},
      {stopped:()=>false, block:()=>assert.fail(), log:s=>logs.push(s)});
    assert.equal(result.status,expected);
    assert.notEqual(await p.title(),'误点');
    if (mode==='auto' && title==='文献') {
      assert.equal(logs.filter(s=>s.includes('CUA_REQUEST')).length,1);
      assert.match(logs[0],/同名应用/);
      assert.ok((await p.title()).startsWith(logs[0].match(/\[Paper-[0-9a-f]{8}\]/)[0]));
    } else assert.ok(!logs.some(s=>s.includes('CUA_REQUEST')));
    await p.close();
  }
});
