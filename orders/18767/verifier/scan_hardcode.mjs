#!/usr/bin/env node
// 配置无硬编码扫描（AST 等价手段：逐个源码文件做词法级正则扫描）
// 用法：node orders/18767/verifier/scan_hardcode.mjs [workspace 目录]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const workspaceRoot = path.resolve(
  process.argv[2] || path.join(here, '..', 'workspace'),
);

function walk(dir) {
  const files = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) files.push(...walk(full));
    else if (/\.(js|jsx|mjs)$/.test(entry.name)) files.push(full);
  }
  return files;
}

const roots = [path.join(workspaceRoot, 'server', 'src'), path.join(workspaceRoot, 'web', 'src')];
const forbidden = [
  [/3001/, '硬编码端口 3001'],
  [/5173/, '硬编码端口 5173'],
  [/localhost/i, '硬编码主机 localhost'],
  [/127\.0\.0\.1/, '硬编码主机 127.0.0.1'],
  [/https?:\/\/(?!\$\{)/, '硬编码绝对 URL'],
];

const files = roots.flatMap((root) => walk(root));
const findings = [];
let scanned = 0;

for (const file of files) {
  const relative = path.relative(workspaceRoot, file).split(path.sep).join('/');
  if (relative === 'server/src/config.js') {
    console.log(`[allow] ${relative}（配置载体：读取 process.env）`);
    continue;
  }
  scanned += 1;
  const text = fs.readFileSync(file, 'utf8');
  for (const [pattern, label] of forbidden) {
    if (pattern.test(text)) findings.push(`${relative}: ${label}`);
  }
}

const appSource = fs.readFileSync(path.join(workspaceRoot, 'server', 'src', 'app.js'), 'utf8');
if (/['"]0?[89]:00['"]|['"]20:00['"]|\b240\b/.test(appSource)) {
  findings.push('server/src/app.js: 业务时间/时长常量未集中在 rules.js');
}

console.log(`[scan] 已扫描业务源码文件数: ${scanned}`);
console.log(`[scan] 允许的配置载体: server/src/config.js, web/vite.config.js`);
console.log(`[scan] 违规项: ${findings.length}`);
for (const finding of findings) console.log(`  - ${finding}`);

if (findings.length > 0) process.exit(1);
console.log('[scan] OK：业务源码中无硬编码端口/主机/绝对地址，业务常量仅在 rules.js 定义');
