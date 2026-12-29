import { randomUUID } from 'node:crypto';
import { setTimeout as sleep } from 'node:timers/promises';

const REFUSAL = /\b(?:too many requests|rate limit(?:ed| exceeded)|access denied|temporarily blocked)\b|请求过于频繁|访问过于频繁|访问被拒绝|请求次数超限|访问次数超限/i;
// 站点的缺失页会带明确文字。只有通用的 HTTP 404 时不推断收录状态。
const MISSING = [
  /(?:未(?:能)?找到|没有找到|找不到)与[您你]的请求匹配的(?:文章|论文|文献)/,
  /(?:未(?:能)?找到|没有找到|找不到|尚未收录|没有收录|未收录|暂无|没有)(?:您请求的|该|这篇|此)?(?:文献|文章|论文|全文|资源)/,
  /(?:文献|文章|论文|全文|资源)(?:尚未收录|未收录|不存在|不可用)/,
  /(?:article|paper|document|publication|full[ -]?text|doi)\s+(?:is |was |could |can )?(?:not (?:be )?(?:found|available|in (?:the |our )?(?:database|archive))|unavailable)/i,
  /(?:sci-hub|we) (?:doesn['’]t|does not|do not|don['’]t) have (?:this |the |the requested )?(?:article|paper|document)/i,
  /статья не найдена|論文が見つかりません/i,
];
const CHALLENGE = /你是机器人|您是机器人|机器人吗|are you (?:a )?robot|ロボットですか|verify (?:that )?you are human|captcha/i;

export function isRefusal(status, headers = {}, text = '') {
  return [401, 403, 429].includes(status) || (status === 503 && headers['retry-after'] !== undefined)
    || REFUSAL.test(text);
}

// 浏览器只展示落地页。拦住内嵌预览，避免还在验证时就并行下载同一 PDF。
export async function pageGuard(context, origin) {
  await context.route('**/*', route => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.isNavigationRequest() && url.origin !== origin) return route.abort('blockedbyclient');
    if (!url.pathname.startsWith('/10.') && (/\.pdf$/i.test(url.pathname) || url.pathname.startsWith('/download/')))
      return route.abort('blockedbyclient');
    return route.continue();
  });
}

function readPage() {
  const pdf = document.querySelector('iframe#pdf[src],iframe[src*=".pdf" i],embed[src*=".pdf" i],object[data*=".pdf" i]');
  const links = [...document.querySelectorAll('a[href]')].filter(a =>
    /^https?:$/.test(a.protocol) && a.href.split('#')[0] !== location.href.split('#')[0]);
  const anchor = links.find(a => /\.pdf(?:$|[?#])|\/download\//i.test(a.href))
    || links.find(a => /^(?:download(?: pdf)?|pdf|下载(?:全文)?|ダウンロード)$/i.test(a.textContent.trim()));
  const url = pdf?.src || pdf?.data || anchor?.href || document.querySelector('meta[name="citation_pdf_url"]')?.content;
  const button = [...document.querySelectorAll('button, [role="button"], a')].find(el =>
    !el.disabled && el.getClientRects().length &&
    /^(?:(?:展开|查看|显示|打开)[ \t]*(?:全文|原文|PDF)|(?:show|view|open|read)[ \t]+(?:full[- ]?text|pdf))$/i.test(el.innerText?.trim()));
  return {
    title: document.title.trim(),
    text: document.body?.innerText.slice(0, 3000).replace(/\s+/g, ' ').trim() || '',
    challenge: !!document.querySelector('altcha-widget, [data-sitekey], iframe[src*="captcha" i]')?.getClientRects().length,
    button: button?.innerText.trim(),
    url: url || null,
  };
}

export async function inspectPaper(page, doi, config, { stopped, block, log }) {
  const { origin, verifyMs, settleMs, mode } = config;
  let status;
  page.on('popup', popup => popup.close().catch(() => {}));
  page.on('response', response => {
    const request = response.request();
    if (new URL(response.url()).origin !== origin) return;
    const main = request.isNavigationRequest() && response.frame() === page.mainFrame();
    if (main) status = response.status();
    if ((main || ['xhr', 'fetch'].includes(request.resourceType())) && isRefusal(response.status(), response.headers()))
      block(`HTTP ${response.status()}`);
  });
  const path = doi.split('/').map(encodeURIComponent).join('/');
  await page.goto(`${origin}/${path}`, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  const started = performance.now();
  let lastMessage = -Infinity;
  let unknownSince;
  let requested = false;
  while (!stopped() && performance.now() - started < verifyMs + settleMs) {
    if (page.isClosed()) return { status: 'closed' };
    const info = await page.evaluate(readPage).catch(error => {
      // 验证后页面可能正在跳转，此时还没有可以判读的正文。
      if (/context was destroyed|Cannot find context|navigation/i.test(error.message)) return null;
      throw error;
    });
    if (!info) { await sleep(200); continue; }
    const text = info.title + ' ' + info.text;
    if (isRefusal(status, {}, text)) return { status: block('页面提示访问受限') };
    if (status >= 400 && ![404, 410].includes(status)) return { status: `page-http-${status}` };
    const now = performance.now();
    if (info.challenge || CHALLENGE.test(info.title) || (!info.url && CHALLENGE.test(info.text.slice(0, 300)))) {
      if (now - started >= verifyMs) return { status: 'captcha-timeout' };
      if (now - lastMessage >= 30_000) {
        log('等待网站验证，若需要点击，请本人在对应窗口操作');
        lastMessage = now;
      }
      unknownSince = undefined;
    } else {
      // 缺失页也可能列出推荐文章。优先看网站给本条 DOI 的结论。
      if (MISSING.some(pattern => pattern.test(text))) {
        return { status: 'not-found', detail: `站点未找到匹配论文（HTTP ${status}）` };
      }
      if (info.url && status < 400) {
        const url = new URL(info.url, page.url());
        if (url.origin !== origin || url.username || url.password) return { status: 'external-link' };
        return { status: 'ready', url: url.href };
      }
      if ([404, 410].includes(status)) return { status: `page-http-${status}` };
      if (info.button && mode !== 'headless') {
        // Skill 负责调用宿主的 Computer Use，脚本只等正常页面变化，不点击验证控件。
        if (!requested && mode === 'auto') {
          const mark = `[Paper-${randomUUID().slice(0, 8)}]`;
          const tagged = await page.evaluate(({mark, title}) => {
            if (document.title !== title) return false;
            document.title = mark + ' ' + title;
            return true;
          }, {mark, title:info.title}).catch(() => false);
          if (!tagged) { await sleep(200); continue; }
          const warning = config.conflict ? '  同名应用正在运行，只能精确匹配任务页' : '';
          log(`CUA_REQUEST  ${mark}  ${info.button}${warning}`);
        } else if (!requested) log(`请手动操作  ${info.button}`);
        requested = true;
        if (now - started >= verifyMs) return { status: 'action-timeout' };
        unknownSince = undefined;
      } else {
        unknownSince ??= now;
        if (now - unknownSince >= settleMs) return { status: 'no-pdf' };
      }
    }
    await sleep(500);
  }
  return { status: stopped() ? 'deferred' : requested ? 'action-timeout' : 'captcha-timeout' };
}
