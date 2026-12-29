#!/usr/bin/env node

import { execFile } from 'node:child_process';
import { mkdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);
const kinds = new Set(['event', 'decision', 'fact', 'procedure', 'concept']);
const reviewStates = new Set(['pending', 'deferred', 'accepted', 'dismissed']);
const publicationStates = new Set(['not_requested', 'queued', 'verified', 'failed']);
const secretPatterns = [
  /-----BEGIN [A-Z ]*PRIVATE KEY-----/i,
  /\bAKIA[0-9A-Z]{16}\b/,
  /\b(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S+/i
];

function output(value) {
  process.stdout.write(`${JSON.stringify(value)}\n`);
}

function fail(message, detail) {
  const error = new Error(message);
  error.detail = detail;
  throw error;
}

function parseArgs(argv) {
  const positionals = [];
  const options = {};
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (!arg.startsWith('--')) {
      positionals.push(arg);
      continue;
    }
    const [name, inlineValue] = arg.slice(2).split('=', 2);
    if (name === 'apply' || name === 'dry-run') {
      options[name] = true;
      continue;
    }
    const value = inlineValue ?? argv[++index];
    if (!value || value.startsWith('--')) fail(`选项 --${name} 需要值`);
    options[name] = value;
  }
  if (options.apply && options['dry-run']) fail('--apply 与 --dry-run 不能同时使用');
  return { positionals, options };
}

function validateCandidate(candidate) {
  const errors = [];
  const required = ['schema_version', 'id', 'project_id', 'source_thread', 'kind', 'review_status', 'publication_status', 'captured_at', 'review_after', 'summary', 'evidence_refs'];
  for (const field of required) if (!(field in candidate)) errors.push(`缺少字段 ${field}`);
  if (candidate.schema_version !== 1) errors.push('schema_version 必须为 1');
  if (!/^kc-[0-9]{8}-[a-z0-9][a-z0-9-]{2,63}$/.test(candidate.id ?? '')) errors.push('id 格式无效');
  if (!kinds.has(candidate.kind)) errors.push('kind 无效');
  if (!reviewStates.has(candidate.review_status)) errors.push('review_status 无效');
  if (!publicationStates.has(candidate.publication_status)) errors.push('publication_status 无效');
  if (typeof candidate.captured_at !== 'string' || Number.isNaN(Date.parse(candidate.captured_at))) errors.push('captured_at 无效');
  if (candidate.review_status === 'deferred' && (typeof candidate.review_after !== 'string' || Number.isNaN(Date.parse(candidate.review_after)))) errors.push('deferred 候选必须有 review_after');
  if (candidate.review_status !== 'deferred' && candidate.review_after !== null) errors.push('非 deferred 候选的 review_after 必须为 null');
  if (candidate.publication_status !== 'not_requested' && candidate.review_status !== 'accepted') errors.push('未接受候选不得进入发布流程');
  if (!Array.isArray(candidate.evidence_refs)) errors.push('evidence_refs 必须为数组');
  const reviewableText = [candidate.summary, ...(Array.isArray(candidate.evidence_refs) ? candidate.evidence_refs : [])].join('\n');
  if (secretPatterns.some((pattern) => pattern.test(reviewableText))) errors.push('检测到直接凭证信号');
  return errors;
}

function quote(value) {
  return `'${String(value).replaceAll("'", "''")}'`;
}

function stateDb(stateDir) {
  if (!stateDir) fail('必须显式提供 --state-dir；工具不会猜测本机状态位置');
  return path.join(path.resolve(stateDir), 'knowledge-capture.sqlite');
}

async function sqlite(db, sql, { json = false } = {}) {
  const args = json ? [db, '-json', sql] : [db, sql];
  const { stdout } = await execFileAsync('sqlite3', args, { maxBuffer: 1024 * 1024 });
  return json ? JSON.parse(stdout || '[]') : stdout;
}

async function stateExists(db) {
  try {
    await stat(db);
    return true;
  } catch (error) {
    if (error.code === 'ENOENT') return false;
    throw error;
  }
}

async function ensureState(db) {
  await mkdir(path.dirname(db), { recursive: true });
  await sqlite(db, `CREATE TABLE IF NOT EXISTS candidates (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    source_thread TEXT NOT NULL,
    kind TEXT NOT NULL,
    review_status TEXT NOT NULL,
    publication_status TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    review_after TEXT,
    summary TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
  );`);
}

async function readCandidate(file) {
  try {
    return JSON.parse(await readFile(path.resolve(file), 'utf8'));
  } catch (error) {
    fail(`无法读取候选 JSON：${error.message}`);
  }
}

async function addCandidate(options) {
  if (!options.input) fail('candidate add 需要 --input <candidate.json>');
  const candidate = await readCandidate(options.input);
  const errors = validateCandidate(candidate);
  if (errors.length) fail('候选未通过契约校验', errors);
  const db = stateDb(options['state-dir']);
  const apply = Boolean(options.apply);
  if (!apply) return output({ command: 'candidate add', mode: 'dry_run', id: candidate.id, result: 'validated_no_write' });

  await ensureState(db);
  const existing = await sqlite(db, `SELECT id FROM candidates WHERE id = ${quote(candidate.id)};`, { json: true });
  if (existing.length) return output({ command: 'candidate add', mode: 'apply', id: candidate.id, result: 'already_exists' });

  const now = new Date().toISOString();
  await sqlite(db, `INSERT INTO candidates (id, project_id, source_thread, kind, review_status, publication_status, captured_at, review_after, summary, evidence_refs_json, updated_at) VALUES (${quote(candidate.id)}, ${quote(candidate.project_id)}, ${quote(candidate.source_thread)}, ${quote(candidate.kind)}, ${quote(candidate.review_status)}, ${quote(candidate.publication_status)}, ${quote(candidate.captured_at)}, ${candidate.review_after === null ? 'NULL' : quote(candidate.review_after)}, ${quote(candidate.summary)}, ${quote(JSON.stringify(candidate.evidence_refs))}, ${quote(now)});`);
  output({ command: 'candidate add', mode: 'apply', id: candidate.id, result: 'created' });
}

async function listCandidates(options) {
  const db = stateDb(options['state-dir']);
  if (!(await stateExists(db))) return output({ command: 'candidate list', mode: 'read_only', candidates: [], result: 'state_absent' });
  const candidates = await sqlite(db, 'SELECT id, project_id, source_thread, kind, review_status, publication_status, captured_at, review_after, summary, evidence_refs_json, updated_at FROM candidates ORDER BY captured_at, id;', { json: true });
  output({ command: 'candidate list', mode: 'read_only', candidates: candidates.map((candidate) => ({ ...candidate, evidence_refs: JSON.parse(candidate.evidence_refs_json) })) });
}

async function digest(options) {
  const db = stateDb(options['state-dir']);
  if (!(await stateExists(db))) return output({ command: 'digest', mode: 'read_only', total: 0, by_review_status: {}, overdue_deferred: 0, result: 'state_absent' });
  const grouped = await sqlite(db, 'SELECT review_status, COUNT(*) AS count FROM candidates GROUP BY review_status;', { json: true });
  const overdue = await sqlite(db, `SELECT COUNT(*) AS count FROM candidates WHERE review_status = 'deferred' AND review_after <= ${quote(new Date().toISOString())};`, { json: true });
  const byReviewStatus = Object.fromEntries(grouped.map((entry) => [entry.review_status, entry.count]));
  output({ command: 'digest', mode: 'read_only', total: grouped.reduce((sum, entry) => sum + entry.count, 0), by_review_status: byReviewStatus, overdue_deferred: overdue[0].count });
}

async function reviewCandidate(options) {
  const id = options.id;
  const action = options.action;
  if (!id || !action) fail('candidate review 需要 --id 与 --action');
  if (!['accept', 'defer', 'dismiss', 'restore-pending'].includes(action)) fail('未知 review action');
  const db = stateDb(options['state-dir']);
  if (!(await stateExists(db))) fail('状态库不存在，不能审核候选');
  const existing = await sqlite(db, `SELECT id, review_status FROM candidates WHERE id = ${quote(id)};`, { json: true });
  if (!existing.length) fail('候选不存在');
  const currentStatus = existing[0].review_status;
  if (['accept', 'defer', 'dismiss'].includes(action) && !['pending', 'deferred'].includes(currentStatus)) {
    fail(`当前状态 ${currentStatus} 不允许执行 ${action}；请先 restore-pending`);
  }
  if (action === 'restore-pending' && currentStatus !== 'dismissed') fail('只有 dismissed 候选可以 restore-pending');

  let reviewStatus;
  let publicationStatus;
  let reviewAfter = 'NULL';
  if (action === 'accept') {
    reviewStatus = 'accepted';
    publicationStatus = 'queued';
  } else if (action === 'defer') {
    if (!options['review-after'] || Number.isNaN(Date.parse(options['review-after']))) fail('defer 需要有效 --review-after');
    reviewStatus = 'deferred';
    publicationStatus = 'not_requested';
    reviewAfter = quote(options['review-after']);
  } else if (action === 'dismiss') {
    reviewStatus = 'dismissed';
    publicationStatus = 'not_requested';
  } else {
    reviewStatus = 'pending';
    publicationStatus = 'not_requested';
  }

  if (!options.apply) return output({ command: 'candidate review', mode: 'dry_run', id, action, result: 'validated_no_write' });
  await sqlite(db, `UPDATE candidates SET review_status = ${quote(reviewStatus)}, publication_status = ${quote(publicationStatus)}, review_after = ${reviewAfter}, updated_at = ${quote(new Date().toISOString())} WHERE id = ${quote(id)};`);
  output({ command: 'candidate review', mode: 'apply', id, action, result: 'updated' });
}

function help() {
  output({
    command: 'kc',
    usage: [
      'candidate add --input candidate.json --state-dir /private/path [--apply]',
      'candidate list --state-dir /private/path',
      'candidate review --id kc-... --action accept|defer|dismiss|restore-pending --state-dir /private/path [--review-after ISO-8601] [--apply]',
      'digest --state-dir /private/path'
    ],
    default_mode: 'dry_run',
    forbidden_writes: ['Obsidian formal knowledge pages', 'project repositories', 'external services']
  });
}

async function main() {
  const { positionals, options } = parseArgs(process.argv.slice(2));
  if (positionals.length === 0 || positionals[0] === 'help') return help();
  if (positionals[0] === 'candidate' && positionals[1] === 'add') return addCandidate(options);
  if (positionals[0] === 'candidate' && positionals[1] === 'list') return listCandidates(options);
  if (positionals[0] === 'candidate' && positionals[1] === 'review') return reviewCandidate(options);
  if (positionals[0] === 'digest') return digest(options);
  fail('未知命令；运行 help 查看用法');
}

main().catch((error) => {
  output({ error: error.message, detail: error.detail ?? null });
  process.exitCode = 1;
});
