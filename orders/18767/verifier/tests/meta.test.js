import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { PROJECT_ROOT, ROOMS } from '../support/harness.js';

const ITEM_ROOT = process.env.ITEM_ROOT;

function itemPath(...parts) {
  if (!ITEM_ROOT) {
    throw new Error('ITEM_ROOT 环境变量未设置：请通过 verifier/verify.sh 运行验收测试');
  }
  return path.join(ITEM_ROOT, ...parts);
}

function readItem(...parts) {
  return fs.readFileSync(itemPath(...parts), 'utf8');
}

function listFiles(dir) {
  const result = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) result.push(...listFiles(full));
    else result.push(full);
  }
  return result;
}

const REQUIRED_FILES = [
  'task/PROBLEM.md',
  'workspace/package.json',
  'workspace/package-lock.json',
  'workspace/README.md',
  'workspace/vitest.config.js',
  'workspace/server/src/index.js',
  'workspace/server/src/app.js',
  'workspace/server/src/store.js',
  'workspace/server/src/rules.js',
  'workspace/server/src/config.js',
  'workspace/server/data/rooms.json',
  'workspace/server/data/bookings.json',
  'workspace/server/test/api.test.js',
  'workspace/web/index.html',
  'workspace/web/vite.config.js',
  'workspace/web/src/main.jsx',
  'workspace/web/src/App.jsx',
  'workspace/web/src/api.js',
  'workspace/web/src/utils/date.js',
  'workspace/web/src/components/FilterBar.jsx',
  'workspace/web/src/components/BookingForm.jsx',
  'workspace/web/src/components/BookingList.jsx',
  'workspace/web/test/App.test.jsx',
  'verifier/verify.sh',
  'verifier/selfcheck.sh',
  'verifier/vitest.verifier.config.js',
  'verifier/support/harness.js',
  'verifier/tests/backend.test.js',
  'verifier/tests/frontend.test.jsx',
  'verifier/tests/regression.test.js',
  'verifier/tests/meta.test.js',
  'verifier/mutants/gaming.patch',
  'reference-solution/solution.patch',
  'reference-solution/alternate.patch',
  'sources/SOURCES_AND_LICENSE.md',
];

describe('验收标准 1：题目四件套齐全（任务说明 / 初始 workspace / 参考解 / verifier）', () => {
  it('任务说明包含背景、业务规则、接口契约、前端契约、约束与复现步骤', () => {
    const task = readItem('task/PROBLEM.md');
    expect(task.length).toBeGreaterThan(1500);
    for (const heading of [
      '## 背景',
      '## 一、业务规则',
      '## 二、HTTP API 契约',
      '## 三、前端行为契约',
      '## 四、约束',
      '## 五、复现与自测',
      '## 六、交付',
    ]) {
      expect(task, `缺少章节 ${heading}`).toContain(heading);
    }
    expect(task).toContain('08:00');
    expect(task).toContain('20:00');
    expect(task).toContain('240');
    expect(task).toContain('/api/bookings');
    expect(task).toContain('role="alert"');
    expect(task).toContain('npm test');
  });

  it('初始 workspace 包含服务端、前端、种子数据、基础测试与依赖锁文件', () => {
    for (const relative of REQUIRED_FILES) {
      const full = itemPath(relative);
      expect(fs.existsSync(full), `缺少文件 ${relative}`).toBe(true);
      expect(fs.statSync(full).size, `文件为空 ${relative}`).toBeGreaterThan(0);
    }

    const pkg = JSON.parse(readItem('workspace/package.json'));
    expect(pkg.scripts.start).toBe('node server/src/index.js');
    expect(pkg.scripts.test).toBe('vitest run');
    expect(pkg.scripts['dev:web']).toContain('vite');
    expect(pkg.engines.node).toBe('>=18.18.0');
    expect(pkg.dependencies).toMatchObject({
      express: expect.any(String),
      react: expect.any(String),
      'react-dom': expect.any(String),
    });

    const lock = JSON.parse(readItem('workspace/package-lock.json'));
    expect(lock.lockfileVersion).toBe(3);
    expect(Object.keys(lock.packages[''].dependencies).sort()).toEqual(
      Object.keys(pkg.dependencies).sort(),
    );

    const rooms = JSON.parse(readItem('workspace/server/data/rooms.json'));
    const bookings = JSON.parse(readItem('workspace/server/data/bookings.json'));
    expect(rooms.length).toBeGreaterThanOrEqual(4);
    expect(bookings.length).toBeGreaterThanOrEqual(4);
    expect(bookings.some((item) => item.status === 'cancelled')).toBe(true);
  });

  it('参考解补丁与替代实现补丁均为规范的 git diff（仅改应用源码）', () => {
    for (const patchFile of ['reference-solution/solution.patch', 'reference-solution/alternate.patch']) {
      const patch = readItem(patchFile);
      const files = [...patch.matchAll(/^diff --git a\/(.+?) b\/(.+)$/gm)].map((m) => m[2]);
      expect(files.length, `${patchFile} 修改文件数`).toBeGreaterThanOrEqual(5);
      expect(files).toEqual(
        expect.arrayContaining([
          'server/src/rules.js',
          'server/src/app.js',
          'web/src/App.jsx',
          'web/src/components/BookingForm.jsx',
          'web/src/utils/date.js',
        ]),
      );
      expect(files.some((file) => file.includes('node_modules'))).toBe(false);
      expect(files.some((file) => /(^|\/)test\//.test(file))).toBe(false);
      expect(patch).toMatch(/^--- a\/server\/src\/rules\.js$/m);
      expect(patch).toMatch(/^\+\+\+ b\/web\/src\/utils\/date\.js$/m);
    }
  });

  it('verifier 目录包含后端、前端、回归与元检查四类测试及验证脚本', () => {
    const backend = readItem('verifier/tests/backend.test.js');
    const frontend = readItem('verifier/tests/frontend.test.jsx');
    const regression = readItem('verifier/tests/regression.test.js');
    const meta = readItem('verifier/tests/meta.test.js');
    const count = (text, pattern) => (text.match(pattern) || []).length;

    expect(count(backend, /\bit\(/g)).toBeGreaterThanOrEqual(20);
    expect(count(frontend, /\bit\(/g)).toBeGreaterThanOrEqual(8);
    expect(count(regression, /\bit\(/g)).toBeGreaterThanOrEqual(4);
    expect(count(meta, /\bit\(/g)).toBeGreaterThanOrEqual(8);

    const verify = readItem('verifier/verify.sh');
    expect(verify).toContain('vitest');
    expect(verify).toContain('TZ="Asia/Shanghai"');
    expect(verify).toContain('__verifier__');
  });
});

describe('验收标准 2：环境可独立启动、稳定复现且配置有明确载体', () => {
  it('默认端口与配置载体在 config/vite.config/README 中一致', () => {
    const config = readItem('workspace/server/src/config.js');
    expect(config).toContain('process.env.PORT');
    expect(config).toContain('process.env.HOST');
    expect(config).toContain('process.env.DATA_DIR');
    expect(config).toContain('3001');

    const viteConfig = readItem('workspace/web/vite.config.js');
    expect(viteConfig).toContain('process.env.API_PROXY_TARGET');
    expect(viteConfig).toContain('http://127.0.0.1:3001');
    expect(viteConfig).toContain('process.env.WEB_PORT');

    const readme = readItem('workspace/README.md');
    for (const token of ['PORT', 'DATA_DIR', 'API_PROXY_TARGET', '3001', '5173', '18.18']) {
      expect(readme.toLowerCase(), `README 缺少 ${token}`).toContain(token.toLowerCase());
    }
  });

  it('配置无硬编码：业务源码不出现端口/主机字面量，业务常量集中在 rules.js', () => {
    const forbidden = [/3001/, /5173/, /localhost/i, /127\.0\.0\.1/];
    const offenders = [];
    for (const root of [
      path.join(PROJECT_ROOT, 'server', 'src'),
      path.join(PROJECT_ROOT, 'web', 'src'),
    ]) {
      for (const file of listFiles(root)) {
        const relative = path.relative(PROJECT_ROOT, file).split(path.sep).join('/');
        if (relative === 'server/src/config.js') continue;
        const text = fs.readFileSync(file, 'utf8');
        for (const pattern of forbidden) {
          if (pattern.test(text)) offenders.push(`${relative} 命中 ${pattern}`);
        }
        expect(text, `${relative} 不应包含绝对 API 地址`).not.toMatch(/https?:\/\/127|https?:\/\/localhost/i);
      }
    }
    expect(offenders).toEqual([]);

    const rules = fs.readFileSync(path.join(PROJECT_ROOT, 'server/src/rules.js'), 'utf8');
    for (const constant of ['08:00', '20:00', '240']) {
      expect(rules, `rules.js 应集中定义 ${constant}`).toContain(constant);
    }
    const appSource = fs.readFileSync(path.join(PROJECT_ROOT, 'server/src/app.js'), 'utf8');
    expect(appSource).not.toMatch(/['"]0?[89]:00['"]|['"]20:00['"]|\b240\b/);
  });

  it('运行脚本与端口可覆盖：verify.sh 支持 --workspace 与默认参考解模式', () => {
    const verify = readItem('verifier/verify.sh');
    expect(verify).toContain('--workspace');
    expect(verify).toContain('solution.patch');
    expect(verify).toContain('npm ci');
    expect(verify).toContain('PORT');
    expect(verify).toContain('DATA_DIR');
  });
});

describe('验收标准 3：verifier 独立设计，覆盖功能、回归与交互（含规模耗时检查）', () => {
  it('后端测试覆盖冲突/校验/编辑/取消/筛选/排序七类功能场景', () => {
    const backend = readItem('verifier/tests/backend.test.js');
    for (const marker of [
      '相邻时段合法',
      '部分重叠',
      '已取消的预订不占用时段',
      '营业时间边界',
      '时长上限',
      '人数校验',
      '编辑 PATCH',
      '取消预订返回 200',
      'minCapacity',
      'equipment',
      '可用性过滤',
      'status 过滤',
      '按日期升序、开始时间升序排序',
    ]) {
      expect(backend, `backend.test.js 缺少场景：${marker}`).toContain(marker);
    }
  });

  it('前端测试覆盖本地日期、错误提示、防重复提交、容量联动、请求竞态与取消联动', () => {
    const frontend = readItem('verifier/tests/frontend.test.jsx');
    for (const marker of [
      'role=alert',
      '只发出一次 POST',
      '会议室下拉按人数限制',
      '旧请求晚到不得覆盖最新结果',
      '取消接口并刷新列表',
      '本地时区的今天',
    ]) {
      expect(frontend, `frontend.test.jsx 缺少场景：${marker}`).toContain(marker);
    }
    expect(frontend).toContain('AbortError');
    expect(frontend).toContain('data-testid="booking-item"');
  });

  it('回归与性能测试包含独立进程启动、2000 条数据规模与中位数阈值', () => {
    const regression = readItem('verifier/tests/regression.test.js');
    expect(regression).toContain('PORT=0');
    expect(regression).toContain('2000');
    expect(regression).toContain('median');
    expect(regression).toContain('toBeLessThan');
    expect(regression).toContain('[perf]');
    expect(regression).toContain('/api/health');
  });
});

describe('验收标准 4：不完整/规避实现不通过，不同正确实现均通过', () => {
  it('verifier 使用独立隐藏夹具（与工作区种子数据不同）验证规则通用性', () => {
    const harness = readItem('verifier/support/harness.js');
    expect(harness).toContain("id: 'alpha'");
    expect(harness).toContain("id: 'delta'");
    const workspaceRooms = JSON.parse(readItem('workspace/server/data/rooms.json'));
    expect(workspaceRooms.map((room) => room.id)).not.toContain('alpha');
    expect(ROOMS.map((room) => room.id)).toEqual(['gamma', 'alpha', 'delta', 'beta']);
  });

  it('参考解与替代实现采用不同内部方案且均有补丁', () => {
    const solution = readItem('reference-solution/solution.patch');
    const alternate = readItem('reference-solution/alternate.patch');
    expect(solution).not.toBe(alternate);
    // 参考解用请求序号丢弃过期响应；替代实现使用 AbortController
    expect(solution).toContain('requestSeqRef');
    expect(alternate).toContain('AbortController');
    // 参考解禁用容量不足的 option；替代实现直接从选项列表移除
    expect(solution).toContain('disabled={room.capacity < attendeeCount}');
    expect(alternate).toContain('availableRooms');
  });

  it('自检脚本覆盖初始/参考解/部分修复/替代实现/硬编码规避五类运行', () => {
    const selfcheck = readItem('verifier/selfcheck.sh');
    for (const marker of ['initial', 'reference', 'partial', 'alternate', 'gaming']) {
      expect(selfcheck, `selfcheck.sh 缺少场景 ${marker}`).toContain(marker);
    }
    expect(selfcheck).toContain('expected');
    const gaming = readItem('verifier/mutants/gaming.patch');
    expect(gaming).toContain('diff --git a/server/src/rules.js');
    expect(gaming).toContain('硬编码');
  });
});

describe('验收标准 5：附来源与授权说明', () => {
  it('来源与授权说明包含原创声明、许可证、第三方依赖清单与数据声明', () => {
    const sources = readItem('sources/SOURCES_AND_LICENSE.md');
    for (const keyword of ['原创', 'MIT', '许可证', '第三方依赖', '无真实生产数据', '脱敏']) {
      expect(sources, `来源说明缺少关键词：${keyword}`).toContain(keyword);
    }

    const pkg = JSON.parse(readItem('workspace/package.json'));
    const deps = [...Object.keys(pkg.dependencies), ...Object.keys(pkg.devDependencies)];
    for (const name of deps) {
      expect(sources, `来源说明未列出依赖 ${name}`).toContain(name);
    }

    // 仓库内不应出现真实凭证或个人敏感数据痕迹
    const suspicious = [/\bsk-[A-Za-z0-9]{16,}\b/, /-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----/];
    for (const relative of REQUIRED_FILES) {
      if (relative.startsWith('workspace/')) {
        const text = readItem(relative);
        for (const pattern of suspicious) {
          expect(pattern.test(text), `${relative} 疑似包含敏感凭证`).toBe(false);
        }
      }
    }
  });
});
