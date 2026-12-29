#!/usr/bin/env node
import { randomInt, randomUUID } from 'node:crypto';
import { closeSync, existsSync, fstatSync, linkSync, mkdirSync, openSync, readFileSync,
  readSync, realpathSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { inspectPaper, isRefusal, pageGuard } from './paper-page.mjs';
import { browserInventory, browserNames, createWindows } from './windows.mjs';

const DEFAULT_BATCH = 3;
const MAX_BATCH = 4;
const ORIGIN = 'https://sci-hub.jp';

function usage() {
  console.log(`从项目根目录运行
  node .agents/skills/openpaper-download/scripts/download.mjs DOI... [选项]
  --file, -f FILE          另读 DOI 清单，每行一条，忽略空行和以 # 开头的行
  --out, -o DIR            输出目录，默认 ./papers
  --batch-size N           每批 1～${MAX_BATCH} 页，默认 ${DEFAULT_BATCH}，开页间隔随机 0.8～1.2 秒
  --download-concurrency N 同时下载的文件数，默认 1，不超过本批容量
  --manual                 独立窗口平铺，需要操作时由用户点击（默认）
  --auto                   普通全文按钮交给 Agent 的 Computer Use，验证仍需本人处理
  --mode manual|auto       与 --manual、--auto 等效
  --browser NAME           默认 chromium，可指定 chrome、edge、edge-dev、firefox
                           多种浏览器用逗号分隔，例如 chrome,edge
  --list-browsers          列出浏览器，不启动、不安装
  --check-windows           只在本机检查空白窗口位置，不访问 DOI
  --headless               无窗口运行，无法人工操作
  --force                  即使已有文件也下载，校验通过后才替换
  --help, -h               查看帮助`);
}

function options(argv) {
  const { values, positionals } = parseArgs({ args: argv, allowPositionals: true, options: {
    out: { type: 'string', short: 'o', default: './papers' },
    file: { type: 'string', short: 'f' },
    'batch-size': { type: 'string', default: String(DEFAULT_BATCH) },
    'download-concurrency': { type: 'string', default: '1' },
    manual: { type: 'boolean' }, auto: { type: 'boolean' }, headless: { type: 'boolean' },
    mode: { type: 'string' }, browser: { type: 'string', default: 'chromium' },
    'list-browsers': { type: 'boolean' }, 'check-windows': { type: 'boolean' },
    force: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } });
  function capacity(key, max) {
    const value = values[key];
    if (!/^[1-9]\d*$/.test(value) || Number(value) > max)
      throw new Error(`--${key} 需要 1～${max} 的整数`);
    return Number(value);
  }
  const modes = ['manual', 'auto', 'headless'].filter(name => values[name]);
  if (values.mode !== undefined) {
    if (!['manual', 'auto'].includes(values.mode)) throw new Error('--mode 应为 manual 或 auto');
    modes.push(values.mode);
  }
  if (new Set(modes).size > 1) throw new Error('--manual、--auto 和 --headless 仅能选一种');
  if (values['check-windows'] && values.headless) throw new Error('检查排窗时不能使用 --headless');
  const batchSize = capacity('batch-size', MAX_BATCH);
  const downloads = capacity('download-concurrency', batchSize);
  return { ...values, mode: modes[0] ?? 'manual', browsers: browserNames(values.browser),
    batchSize, downloads, dois: positionals };
}

// 已有文件只读首尾，避免把 HTML 或中断留下的半个 PDF 计为成功。
function looksLikePdf(size, head, tail) {
  return size >= 1000 && head.subarray(0, 5).toString() === '%PDF-' && tail.includes('%%EOF');
}

function localStatus(path) {
  const fd = openSync(path, 'r');
  try {
    const stat = fstatSync(fd);
    if (!stat.isFile()) throw new Error(`输出路径不是普通文件 ${path}`);
    const head = Buffer.alloc(5);
    const tail = Buffer.alloc(Math.min(stat.size, 4096));
    readSync(fd, head, 0, head.length, 0);
    readSync(fd, tail, 0, tail.length, stat.size - tail.length);
    return looksLikePdf(stat.size, head, tail) ? 'existing' : 'invalid-existing';
  } finally {
    closeSync(fd);
  }
}

function makeJobs(opts) {
  const lines = opts.file ? readFileSync(opts.file, 'utf8').split(/\r?\n/) : [];
  const jobs = new Map();
  const paths = new Set();
  for (const line of [...opts.dois, ...lines]) {
    const doi = line.trim().replace(/^doi:\s*/i, '').replace(/^https?:\/\/(?:dx\.)?doi\.org\//i, '');
    if (!doi || doi.startsWith('#') || jobs.has(doi.toLowerCase())) continue;
    if (!/^10\.\d{4,9}\/\S+$/i.test(doi) || doi.split('/').some(p => p === '.' || p === '..'))
      throw new Error(`DOI 格式有误 ${doi}`);
    const path = join(opts.out, doi.replace(/[^a-zA-Z0-9]/g, '_') + '.pdf');
    if (paths.has(path.toLowerCase())) throw new Error(`不同 DOI 对应同一个文件名 ${path}`);
    paths.add(path.toLowerCase());
    const status = !opts.force && existsSync(path) ? localStatus(path) : 'pending';
    jobs.set(doi.toLowerCase(), { doi, path, status });
  }
  return [...jobs.values()];
}

function savePdf(job, bytes, force) {
  const temp = job.path + '.' + randomUUID() + '.part';
  try {
    writeFileSync(temp, bytes, { flag: 'wx' });
    if (force) renameSync(temp, job.path);
    else linkSync(temp, job.path); // 另一进程在预检后写入时也不覆盖。
    return 'downloaded';
  } catch (error) {
    if (!force && error.code === 'EEXIST') return localStatus(job.path);
    throw error;
  } finally {
    rmSync(temp, { force: true });
  }
}

async function download(context, job, force, stop) {
  const response = await context.request.get(job.url, { timeout: 90_000, maxRedirects: 0 });
  try {
    const status = response.status();
    if (isRefusal(status, response.headers())) return stop(job, `PDF HTTP ${status}`);
    if (status === 404 || status === 410) return 'pdf-not-found';
    if (!response.ok()) return `pdf-http-${status}`;
    const bytes = await response.body();
    if (!looksLikePdf(bytes.length, bytes, bytes.subarray(-4096))) {
      if (isRefusal(status, {}, bytes.subarray(0, 4096).toString()))
        return stop(job, '下载时收到访问限制提示');
      return 'invalid-pdf';
    }
    job.bytes = bytes.length;
    return savePdf(job, bytes, force);
  } finally {
    await response.dispose();
  }
}

async function processBatches(pool, pending, opts, config, log) {
  let stopped = false;
  config.signal?.addEventListener('abort', () => { stopped = true; }, { once: true });
  let lastOpen;
  function stop(job, reason) {
    if (!stopped) log(`停止新请求  ${job.doi}  ${reason}`);
    stopped = true;
    job.status = 'blocked';
    return 'blocked';
  }
  const total = Math.ceil(pending.length / opts.batchSize);
  for (let i = 0; i < pending.length && !stopped; i += opts.batchSize) {
    const batch = pending.slice(i, i + opts.batchSize);
    const number = i / opts.batchSize + 1;
    log(`第 ${number}/${total} 批，${batch.length} 页`);
    // 此处只有空白窗口。遇到本机浏览器故障时由 Skill 选择备选，不把站点拒绝当成启动失败。
    let windows;
    try {
      windows = await pool.open(batch.length);
    } catch (error) {
      if (config.signal?.aborted) return config.signal.reason;
      log(`BROWSER_UNAVAILABLE ${error.message}，第 ${number} 批尚未访问网站`);
      log(`本批及后续待处理  ${pending.slice(i).map(job => job.doi).join(' ')}`);
      return 4;
    }
    const checks = [];
    try {
      await Promise.all(windows.map(w => pageGuard(w.context, config.origin)));
      for (const [index, job] of batch.entries()) {
        if (stopped) break;
        if (lastOpen !== undefined) {
          const remaining = randomInt(800, 1201) - (performance.now() - lastOpen);
          if (remaining > 0) await sleep(remaining);
        }
        if (stopped) break;
        const { page, name, rect, conflict } = windows[index];
        const slot = `${number}-${index + 1} ${name}`;
        const area = rect ? ` ${rect.left},${rect.top} ${rect.width}×${rect.height}` : '';
        lastOpen = performance.now();
        log(`打开  ${job.doi}  [${slot}${area}]`);
        checks.push(inspectPaper(page, job.doi, { ...config, mode: opts.mode, slot, conflict }, {
          stopped: () => stopped,
          block: reason => stop(job, reason),
          log: message => log(`[${slot}] ${job.doi}  ${message}`),
        }).then(result => {
          if (job.status !== 'blocked') Object.assign(job, result);
          log(`${job.doi}  ${job.status}`);
        }).catch(error => {
          if (job.status !== 'blocked') job.status = error.name === 'TimeoutError' ? 'page-timeout' : 'page-error';
          log(`${job.doi}  ${job.status}`);
        }));
      }
      // 全批就绪才开始请求 PDF。单篇缺失、超时或手动关页不影响其他文献。
      await Promise.all(checks);
      const ready = batch.map((job, index) => ({ job, context: windows[index].context }))
        .filter(item => item.job.status === 'ready');
      async function worker() {
        while (!stopped && ready.length) {
          const { job, context } = ready.shift();
          log(`下载  ${job.doi}`);
          try {
            job.status = await download(context, job, opts.force, stop);
          } catch (error) {
            job.status = error.name === 'TimeoutError' ? 'download-timeout' : 'download-error';
            if (error.code) job.detail = error.code;
          }
          log(`${job.doi}  ${job.status}${job.bytes ? '  ' + job.bytes + ' B' : ''}`);
        }
      }
      await Promise.all(Array.from({ length: Math.min(ready.length, opts.downloads) }, worker));
    } finally {
      // 关闭失败时交给外层销毁浏览器，不能带着未关闭的页面进入下一批。
      await Promise.all(windows.map(w => w.context.close().catch(error => {
        if (!config.signal?.aborted) throw error;
      })));
      log(`第 ${number} 批已关闭`);
    }
  }
  return config.signal?.reason ?? (stopped ? 3 : 0);
}

export async function run(argv, { origin = ORIGIN, verifyMs = 360_000, settleMs = 5000, print = console.log, signal } = {}) {
  if (signal?.aborted) return signal.reason;
  const opts = options(argv);
  if (opts.help) { usage(); return 0; }
  if (opts['list-browsers']) {
    for (const {name, managed, available} of browserInventory())
      print(`${name}  ${managed ? 'Playwright' : '本机'}  ${available ? '已安装' : managed ? '首次使用时安装' : '未检测到'}`);
    return 0;
  }
  if (opts['check-windows']) {
    if (opts.file || opts.dois.length) throw new Error('--check-windows 不接受 DOI 或清单');
    const pool = createWindows(opts);
    try {
      const windows = await pool.open(opts.batchSize);
      windows.forEach(({name, rect, conflict}, i) => {
        print(`窗口 ${i+1}  ${name}  ${rect.left},${rect.top}  ${rect.width}×${rect.height}  可见${conflict ? '  同名应用正在运行' : ''}`);
      });
      return 0;
    } catch (error) {
      if (signal?.aborted) return signal.reason;
      print(`BROWSER_UNAVAILABLE ${error.message}`);
      return 4;
    } finally { await pool.close(); }
  }
  const jobs = makeJobs(opts);
  if (!jobs.length) { usage(); return 1; }
  const start = performance.now();
  const log = message => print(`[+${((performance.now() - start) / 1000).toFixed(3)}s] ${message}`);
  const pending = jobs.filter(j => j.status === 'pending');
  log(`共 ${jobs.length} 个 DOI，待访问 ${pending.length} 个，每批最多 ${opts.batchSize} 页，下载并发 ${opts.downloads}`);
  let result = 0;
  if (pending.length) {
    mkdirSync(opts.out, { recursive: true });
    const pool = createWindows(opts);
    try {
      result = await processBatches(pool, pending, opts, { origin, verifyMs, settleMs, signal }, log);
    } finally {
      await pool.close();
    }
  } else log('无需启动浏览器');
  const count = status => jobs.filter(j => j.status === status).length;
  for (const j of jobs) {
    if (['pending', 'ready'].includes(j.status)) j.status = 'deferred';
    const note = j.status === 'invalid-existing' ? '已有文件未通过检查，请检查后再决定是否使用 --force' : j.detail;
    print(`${j.status}  ${j.doi}  ${note || (['existing', 'downloaded'].includes(j.status) ? j.path : '')}`.trim());
  }
  const failed = jobs.length - count('downloaded') - count('existing');
  log(`新下载 ${count('downloaded')}，已有 ${count('existing')}，未完成 ${failed}`);
  return result || (failed ? 2 : 0);
}

// 兼容旧版 Node，以及通过 macOS /var 等符号链接启动的入口。
const entry = process.argv[1];
if (import.meta.main ?? (entry && existsSync(entry) && realpathSync(entry) === fileURLToPath(import.meta.url))) {
  const cancel = new AbortController();
  function interrupt(code) {
    if (cancel.signal.aborted) return;
    console.error('任务已中止，保留已保存的文件。');
    cancel.abort(code);
  }
  process.once('SIGINT', () => interrupt(130));
  process.once('SIGTERM', () => interrupt(143));
  run(process.argv.slice(2), { signal: cancel.signal }).then(code => { process.exitCode = code; }).catch(error => {
    if (!cancel.signal.aborted) console.error(error.message);
    process.exitCode = 1;
  }).finally(() => {
    if (cancel.signal.aborted) process.exitCode = cancel.signal.reason;
  });
}
