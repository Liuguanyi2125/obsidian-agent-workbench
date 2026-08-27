# 北冥商业文案 AI 工作台：基础、首个预览与项目文件底座 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 Sites 上交付北冥商业文案 AI 工作台的可识别首屏预览，并建立由 D1 保存项目与文件元数据、R2 保存文件字节的 owner-only 基础能力。

**Architecture:** 使用 Vinext / React 的 Server Components 和 Route Handlers 构成 Cloudflare Worker 兼容 ESM 站点。首个切片只渲染固定的、真实北冥项目概览数据；在该页面已编译且通过一次非浏览器 `curl` 后才打开预览。随后将项目和文件写操作放在服务端：从可信的 Sites 用户请求头取得 owner，D1 保存项目和文件元数据，R2 仅保存上传原始字节，浏览器不拥有权威状态。

**Tech Stack:** `@openai/create-sites@0.2.0`、Vinext / React、TypeScript、Vitest、Drizzle ORM / Drizzle Kit、Cloudflare D1、Cloudflare R2、Sites capability path。

**Spec:** `docs/superpowers/specs/2026-08-27-beiming-ai-workbench-design.md`

## Global Constraints

- Site 根目录固定为 `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827`；该目录当前为空，初始化只执行一次。
- Site 根目录必须是独立嵌套 Git 仓库。scaffold 后若 `git rev-parse --show-toplevel` 不是该绝对目录，则只在该目录执行 `git init`；此计划的每个 commit 片段都先 `cd` 到站点根，且 `git add` 只能使用站点内相对路径。
- 使用 Sites capability path，并且初始化时启用 `d1` 和 `r2`；不添加应用自建认证，也不添加 `auth` add-on。
- 所有运行时代码必须是 Cloudflare Worker 兼容 ESM；不得依赖本地文件系统、raw TCP、`localStorage`、`sessionStorage` 或内存状态作为项目真源。
- 只有服务端读取 `oai-authenticated-user-id`；浏览器传入的用户 ID 一律不可信。缺失该 header 的 API 写操作必须返回 `401`。
- 首个预览只包括 Apple 风格三栏壳、首页任务入口、真实项目总览、6 个阶段导航、当前状态、阻断项、下一步及“生成订单判断卡”主动作；不得先打开 starter、骨架、空白页或 loading-only 页面。
- 首个预览的唯一放行顺序是：最小切片编译成功 → 对开发服务器打印的精确本地 URL 执行一次成功的 `curl` → 使用 `open_in_codex` 打开该 URL；在 `curl` 成功前不得调用浏览器打开工具，`curl` 后到首次打开前不得继续修改产品源代码。
- UI 必须遵守：浅色 `#F5F5F7` / `#FFFFFF` / `#1D1D1F` / `#6E6E73` / `#0071E3`，成功 `#248A3D`，警告 `#B25000`，阻断 `#D70015`；系统字体栈、4/8 px 间距、44 px 最小点击目标和 10/14/20 px 三档圆角。禁止 Apple Logo、泛紫渐变、装饰光斑、满屏毛玻璃、空洞 Hero、虚构客户事实与虚构案例数据。
- 左栏宽度为 `248px`、右侧检查器宽度为 `320px`；`1180px` 以下左栏折叠为可呼出的侧栏，`1024px` 以下检查器变为抽屉，手机端改为底部阶段导航与全屏编辑器；支持 `prefers-reduced-motion`。
- D1 是结构化项目真源，R2 是原始与派生文件字节真源；每个 R2 对象在 D1 有唯一元数据记录，R2 key 使用随机不可猜 ID，展示文件名不可作为对象路径。
- 原始上传文件须保留、只读和可追溯。解析失败只写 `parse_failed` 状态，不删除或覆盖原件；本切片不实现解析器或 AI 调用。
- 在首次预览之后才启动唯一一个 imagegen 子代理来制作品牌社交卡；首次任务只允许一次 imagegen 请求，结果确实不可用时只可通过 `followup_task` 给同一代理明确授权额外一次最终重试，不得创建第二个图像代理。子代理只能写站点目录外的图片，不得调用任何 Sites 工具或编辑站点源代码。社交卡不得含客户数据、密钥、项目文件名或虚构业务数据。
- 每个任务按 TDD 执行，先取得失败证据，再写最小实现、取得通过证据，并使用本任务列出的单独 commit。不得跨任务合并 commit。

---

## File Structure

| 路径 | 责任 |
| --- | --- |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/.openai/hosting.json` | Sites 生成的部署配置；保留生成器的逻辑 D1 `DB` 与 R2 `FILES` binding。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/layout.tsx` | 全站 metadata、字体与 `lang="zh-CN"` 根布局。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/page.tsx` | 首个可识别首页，只组合预览数据和工作台组件。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/globals.css` | Apple 风格 token、三栏响应式布局、动效降级和无障碍 focus 样式。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/workbench-shell.tsx` | 组合左侧阶段导航、中心概览、右侧检查器的静态工作台壳。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/project-overview.tsx` | 显示当前阶段、阻断项、单一下一步和“生成订单判断卡”可识别主动作。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/stage-navigation.tsx` | 6 个阶段的左栏与移动端底部导航，明确当前阶段。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/project-inspector.tsx` | 右栏的证据、参数、风险、版本只读摘要。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/preview-project.ts` | 无虚构客户事实的固定预览项目、阶段、阻断项与界面 Props 类型。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/domain/projects.ts` | 项目阶段、文种、决策模式、输入解析与领域记录类型。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/domain/files.ts` | 文件状态、上传输入及不可猜 R2 key 的领域类型和纯函数。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/http.ts` | `HttpProblem`、JSON 错误响应和不信任请求体的最小公共边界。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/runtime.ts` | 由当前 Sites scaffold 的 server runtime accessor 适配出的唯一 `DB` / `FILES` binding 入口。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/auth.ts` | 从 Sites 可信请求头取得 `AuthenticatedUser` 的唯一入口。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/db/schema.ts` | Drizzle 的 `projects`、`project_members`、`source_files`、`artifacts` 表与确有查询用途的索引。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/db/migrations/0000_beiming_foundation.sql` | 由 Drizzle 生成并检查的初始 D1 migration。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/project-repository.ts` | 所有项目 D1 prepared statements 与 `assertProjectOwner`；不向页面或路由泄漏 SQL。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/file-repository.ts` | 所有 source file metadata D1 prepared statements与 owner-scoped metadata 查询。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/file-storage.ts` | Source file R2 `put`、SHA-256、metadata 创建补偿与 `readSourceFileBytesForOwner`。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/artifact-storage.ts` | 后续计划复用的 artifact put/read、暂存签发、supersession prepared statement 与失败 quarantine 基础。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/api/projects/route.ts` | `GET` 当前 owner 的项目列表与 `POST` 当前 owner 创建项目。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/files/route.ts` | `GET` 项目文件元数据与 `POST` multipart 原始文件上传。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/*.test.ts(x)` | Preview、领域、schema、项目 API、文件 API 和 metadata 的隔离测试。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/public/og.png` | 首次预览后生成的无客户数据品牌社交卡。 |
| `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/vitest.config.ts`、`/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/setup.ts` | 可重复的 React 与 server-side 单元测试设置。 |

### Task 1: 创建带 D1 / R2 capability 的 Sites 根目录与可运行测试契约

**Files:**
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/`（由 Sites initializer 产生）
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/vitest.config.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/setup.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/scaffold-contract.test.ts`
- Modify: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/package.json`
- Modify: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/.openai/hosting.json`

**Interfaces:**
- Consumes: 空的 `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827` 目录与 Sites CLI。
- Produces: `npm run dev`、`npm run test`、`npm run test:run`、`npm run db:generate`、`npm run db:check` 和 `npm run build`；运行时 binding 名字固定为 `DB: D1Database` 与 `FILES: R2Bucket`。

- [ ] **Step 1: 仅初始化一次 capability Site，并保留安装会话**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
npm create --yes @openai/sites@0.2.0 . -- --yes --add-ons d1,r2 --install
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1 || [ "$(git rev-parse --show-toplevel)" != "$PWD" ]; then git init; fi
```

立即读取生成的 `package.json`、`app/page.tsx`、`app/layout.tsx`、`app/globals.css` 和 `.openai/hosting.json`。确认 `.openai/hosting.json` 中由生成器声明 D1 binding `DB` 和 R2 binding `FILES`；若生成器没有产生这两个精确 binding，停止并记录 initializer 输出，不要手改成猜测格式。

- [ ] **Step 2: 写出会失败的 Sites capability 与测试脚本契约**

创建 `tests/scaffold-contract.test.ts`：

```ts
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const root = resolve(import.meta.dirname, "..");

describe("Sites foundation scaffold", () => {
  it("declares the DB and FILES logical bindings", () => {
    const hosting = readFileSync(resolve(root, ".openai/hosting.json"), "utf8");
    expect(hosting).toContain('"DB"');
    expect(hosting).toContain('"FILES"');
  });

  it("exposes repeatable test and schema scripts", () => {
    const packageJson = JSON.parse(readFileSync(resolve(root, "package.json"), "utf8"));
    expect(packageJson.scripts["test:run"]).toBe("vitest run");
    expect(packageJson.scripts.typecheck).toBe("tsc --noEmit");
    expect(packageJson.scripts.check).toBe("npm run typecheck && npm run test:run");
    expect(packageJson.scripts["db:generate"]).toBe("drizzle-kit generate");
    expect(packageJson.scripts["db:check"]).toBe("drizzle-kit check");
  });
});
```

- [ ] **Step 3: 运行测试，确认它因缺少测试配置与脚本而失败**

Run: `npm run test:run -- tests/scaffold-contract.test.ts`  
Expected: FAIL，因为 `test:run` script 尚未定义或 `vitest` 尚未安装；不接受“找不到测试所以通过”。

- [ ] **Step 4: 以最小配置使测试基础可用**

安装并写入以下配置，不替换生成器已经选择的运行时、包管理器或 lockfile：

```bash
npm install --save-dev vitest @testing-library/jest-dom @testing-library/react jsdom drizzle-kit
npm install drizzle-orm
```

`vitest.config.ts`：

```ts
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.ts", "tests/**/*.test.tsx"],
  },
});
```

`tests/setup.ts`：

```ts
import "@testing-library/jest-dom/vitest";
```

在 `package.json` 合并以下 scripts，不删除生成器脚本：

```json
{
  "test": "vitest",
  "test:run": "vitest run",
  "typecheck": "tsc --noEmit",
  "check": "npm run typecheck && npm run test:run",
  "db:generate": "drizzle-kit generate",
  "db:check": "drizzle-kit check"
}
```

新增 `drizzle.config.ts`，明确把 schema 和 migration 固定到本计划路径：

```ts
import { defineConfig } from "drizzle-kit";

export default defineConfig({
  dialect: "sqlite",
  schema: "./db/schema.ts",
  out: "./db/migrations",
});
```

- [ ] **Step 5: 运行测试，确认 capability 与工具契约通过**

Run: `npm run check -- tests/scaffold-contract.test.ts`  
Expected: PASS，两个断言通过。

- [ ] **Step 6: Commit**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
git add .openai package.json package-lock.json drizzle.config.ts vitest.config.ts tests
git commit -m "chore: scaffold beiming Sites foundation"
```

### Task 2: 用真实北冥内容实现 Apple 三栏首个预览，并执行不可跳过的预览闸门

**Files:**
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/preview-project.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/workbench-shell.tsx`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/stage-navigation.tsx`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/project-overview.tsx`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/components/project-inspector.tsx`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/workbench-preview.test.tsx`
- Modify: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/page.tsx`
- Modify: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/layout.tsx`
- Modify: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/globals.css`

**Interfaces:**
- Consumes: `PreviewProject`、`PreviewStage`、`PreviewBlocker` 和 `PreviewInspectorItem`，全部在 `lib/preview-project.ts` 定义。
- Produces: `WorkbenchShell({ project }: { project: PreviewProject }): JSX.Element`；它是首页唯一的产品 surface，后续真实数据层只替换 `project` 参数。

- [ ] **Step 1: 写出会失败的首个预览测试**

创建 `tests/workbench-preview.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Home from "../app/page";

describe("北冥首个可识别预览", () => {
  it("在首屏同时呈现真实项目、6 个阶段、阻断项和唯一下一步", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { name: "北冥商业文案工作台" })).toBeVisible();
    expect(screen.getByText("示例项目｜商业计划书（非客户数据）")).toBeVisible();
    expect(screen.getAllByRole("listitem", { name: /阶段：/ })).toHaveLength(6);
    expect(screen.getByText("客户交付用途尚未确认")).toBeVisible();
    expect(screen.getByRole("button", { name: "生成订单判断卡" })).toBeVisible();
    expect(screen.getByText("当前阶段：订单识别")).toBeVisible();
  });
});
```

- [ ] **Step 2: 运行测试，确认 starter 不具备北冥工作台语义**

Run: `npm run test:run -- tests/workbench-preview.test.tsx`  
Expected: FAIL，缺少“北冥商业文案工作台”或所需角色与真实北冥字段。

- [ ] **Step 3: 写入固定预览项目和无业务副作用的组件**

`lib/preview-project.ts`：

```ts
export type PreviewStageId = "intake" | "sources" | "outline" | "writing" | "finance" | "delivery";

export interface PreviewStage {
  id: PreviewStageId;
  label: string;
  state: "complete" | "current" | "locked";
}

export interface PreviewBlocker {
  label: string;
  action: string;
}

export interface PreviewInspectorItem {
  label: string;
  value: string;
  tone: "neutral" | "warning" | "blocked";
}

export interface PreviewProject {
  name: string;
  currentStageLabel: string;
  feedbackRevision: number;
  nextAction: string;
  stages: readonly PreviewStage[];
  blockers: readonly PreviewBlocker[];
  inspectorItems: readonly PreviewInspectorItem[];
}

export const previewProject: PreviewProject = {
  name: "示例项目｜商业计划书（非客户数据）",
  currentStageLabel: "订单识别",
  feedbackRevision: 0,
  nextAction: "生成订单判断卡",
  stages: [
    { id: "intake", label: "订单识别", state: "current" },
    { id: "sources", label: "资料与证据", state: "locked" },
    { id: "outline", label: "大纲规划", state: "locked" },
    { id: "writing", label: "写作工作区", state: "locked" },
    { id: "finance", label: "财务复核", state: "locked" },
    { id: "delivery", label: "交付中心", state: "locked" },
  ],
  blockers: [{ label: "客户交付用途尚未确认", action: "补充订单判断卡" }],
  inspectorItems: [
    { label: "文种", value: "商业计划书", tone: "neutral" },
    { label: "决策模式", value: "待冻结", tone: "warning" },
    { label: "版本", value: "反馈版本 0", tone: "neutral" },
    { label: "门控", value: "尚未评估", tone: "blocked" },
  ],
};
```

`app/page.tsx` 保持为 Server Component，只装配预览，不发出 AI、写入或网络请求：

```tsx
import { WorkbenchShell } from "../components/workbench-shell";
import { previewProject } from "../lib/preview-project";

export default function Home() {
  return <WorkbenchShell project={previewProject} />;
}
```

`components/workbench-shell.tsx` 使用明确 landmark，确保测试和键盘用户可识别三栏：

```tsx
import type { PreviewProject } from "../lib/preview-project";
import { ProjectInspector } from "./project-inspector";
import { ProjectOverview } from "./project-overview";
import { StageNavigation } from "./stage-navigation";

export function WorkbenchShell({ project }: { project: PreviewProject }) {
  return (
    <main className="workbench" aria-label="北冥商业文案工作台">
      <StageNavigation stages={project.stages} />
      <ProjectOverview project={project} />
      <ProjectInspector items={project.inspectorItems} />
    </main>
  );
}
```

`components/stage-navigation.tsx` 的每个阶段为命名 list item，`components/project-overview.tsx` 将唯一下一步渲染为 `type="button"` 的 44 px 主按钮，`components/project-inspector.tsx` 渲染 `aside` 与 `dl`。按钮在此任务仅显示动作，不会伪造 AI 已运行。

在 `app/layout.tsx` 设置站点 metadata：

```tsx
export const metadata = {
  title: "北冥商业文案 AI 工作台",
  description: "将订单、证据、版本与交付门置于同一项目的私有工作台。",
};
```

在 `app/globals.css` 定义下列可验证 token 与布局规则；其余规则只可从这些 token 派生：

```css
:root { --page: #F5F5F7; --surface: #FFFFFF; --text: #1D1D1F; --muted: #6E6E73; --accent: #0071E3; --success: #248A3D; --warning: #B25000; --blocked: #D70015; --rule: rgba(0, 0, 0, 0.08); font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif; }
.workbench { display: grid; grid-template-columns: 248px minmax(0, 1fr) 320px; min-height: 100dvh; background: var(--page); color: var(--text); }
.primary-action { min-height: 44px; border-radius: 14px; background: var(--accent); color: #fff; }
@media (max-width: 1180px) { .stage-navigation { position: fixed; inset: 0 auto 0 0; transform: translateX(-100%); } .stage-navigation[data-open="true"] { transform: translateX(0); } }
@media (max-width: 1024px) { .project-inspector { position: fixed; inset: auto 0 0; } }
@media (max-width: 720px) { .workbench { display: block; } .mobile-stage-navigation { display: flex; position: fixed; inset: auto 0 0; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition-duration: 0.01ms !important; animation-duration: 0.01ms !important; } }
```

- [ ] **Step 4: 运行组件测试，确认首个切片通过**

Run: `npm run test:run -- tests/workbench-preview.test.tsx`  
Expected: PASS，测试找到指定项目、6 个命名阶段、阻断项、当前阶段和唯一主动作。

- [ ] **Step 5: 在首次预览前完成一次 build，且只修复编译或运行时阻断错误**

Run: `npm run build`  
Expected: PASS，生成 Cloudflare Worker 兼容构建产物；此步之后不再增加任何产品功能或做视觉扩展。

- [ ] **Step 6: 启动开发服务器并用一次 `curl` 放行首个预览**

在保留会话中运行 `npm run dev`，从 stdout 记录它打印的精确 Local URL。只对该 URL 执行一次：

```bash
curl -fsS 'http://127.0.0.1:<dev-server-printed-port>/' -o /dev/null
```

Expected: 退出码 `0`，并且开发服务器日志没有阻断运行时错误。`<dev-server-printed-port>` 必须替换为该会话刚打印的真实端口；禁止扫描端口或猜测替代端口。

- [ ] **Step 7: 在 `curl` 成功后且未改动任何产品文件的情况下，首次打开预览**

使用 `open_in_codex` 仅打开 Step 6 的同一 Local URL。记录返回的 tab ID，并在本网站后续 HMR、发布与修复中复用它。不要截图、DOM 检查、点击、调整窗口或进行浏览器 QA；这些不在当前验收范围。

- [ ] **Step 8: Commit**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
git add app components lib/preview-project.ts tests/workbench-preview.test.tsx
git commit -m "feat: add beiming workbench first preview"
```

### Task 3: 固定项目与源文件的 D1 schema、迁移和领域契约

**Files:**
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/domain/projects.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/domain/files.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/domain/artifacts.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/db/schema.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/domain-contracts.test.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/schema-contract.test.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/db/migrations/0000_beiming_foundation.sql`

**Interfaces:**
- Consumes: D1 `DB` binding和 R2 `FILES` binding；当前可信 owner ID。
- Produces: `CreateProjectInput`、`ProjectRecord`、`ProjectMemberRecord`、`SourceFileRecord`、`ArtifactRecord`、`parseCreateProjectInput(value)`、`createSourceFileObjectKey(projectId, fileId)`、`createArtifactObjectKey(projectId, artifactId)`、Drizzle tables `projects`、`projectMembers`、`sourceFiles` 和 `artifacts`。

- [ ] **Step 1: 写出会失败的领域与 migration 测试**

`tests/domain-contracts.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { artifactStatuses } from "../lib/domain/artifacts";
import { createSourceFileObjectKey } from "../lib/domain/files";
import { parseCreateProjectInput } from "../lib/domain/projects";

describe("project and file contracts", () => {
  it("only accepts a nonempty project name and a declared document kind", () => {
    expect(parseCreateProjectInput({ name: "示例项目", documentKind: "business_plan", decisionMode: "standard" })).toEqual({ name: "示例项目", documentKind: "business_plan", decisionMode: "standard" });
    expect(() => parseCreateProjectInput({ name: "", documentKind: "unknown", decisionMode: "standard" })).toThrow("invalid project input");
  });

  it("creates an opaque R2 key without the display filename", () => {
    expect(createSourceFileObjectKey("project_01", "file_01")).toBe("projects/project_01/source-files/file_01/original");
  });

  it("locks the complete artifact lifecycle states", () => {
    expect(artifactStatuses).toEqual(["staged", "active", "superseded", "quarantined"]);
  });
});
```

`tests/schema-contract.test.ts`：

```ts
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const sql = readFileSync("db/migrations/0000_beiming_foundation.sql", "utf8");

describe("foundation migration", () => {
  it("preserves owner-scoped project and R2 metadata invariants", () => {
    expect(sql).toContain("CREATE TABLE `projects`");
    expect(sql).toContain("CREATE TABLE `project_members`");
    expect(sql).toContain("CREATE TABLE `source_files`");
    expect(sql).toContain("CREATE TABLE `artifacts`");
    expect(sql).toContain("`owner_user_id` text NOT NULL");
    expect(sql).toContain("`r2_key` text NOT NULL");
    expect(sql).toContain("`status` text NOT NULL DEFAULT 'staged'");
    expect(sql).toContain("`superseded_at` text");
    expect(sql).toContain("`superseded_reason` text");
    expect(sql).toContain("UNIQUE(`r2_key`)");
    expect(sql).toContain("idx_projects_owner_updated_at");
    expect(sql).toContain("uq_project_members_project_user");
    expect(sql).toContain("idx_source_files_project_status");
    expect(sql).toContain("idx_artifacts_project_kind");
  });
});
```

- [ ] **Step 2: 运行测试，确认领域模块和 migration 尚不存在**

Run: `npm run test:run -- tests/domain-contracts.test.ts tests/schema-contract.test.ts`  
Expected: FAIL，模块和 migration 文件不存在。

- [ ] **Step 3: 写入最小领域契约与 Drizzle schema**

`lib/domain/projects.ts`：

```ts
export const documentKinds = ["business_plan", "financing_plan", "feasibility_study", "due_diligence", "implementation_plan"] as const;
export const decisionModes = ["standard", "urgent_call", "normal_pre_call", "follow_up_call", "post_call"] as const;
export const workflowStages = ["new", "triaged", "sources_in_progress", "sources_frozen", "outline_frozen", "content_draft", "finance_reviewed", "content_gated", "layout_candidate", "final_delivery"] as const;

export type DocumentKind = (typeof documentKinds)[number];
export type DecisionMode = (typeof decisionModes)[number];
export type WorkflowStage = (typeof workflowStages)[number];
export interface CreateProjectInput { name: string; documentKind: DocumentKind; decisionMode: DecisionMode; }
export interface ProjectRecord extends CreateProjectInput { id: string; ownerUserId: string; currentStage: WorkflowStage; feedbackRevision: number; currentRulesetVersion: string | null; createdAt: string; updatedAt: string; }
export interface ProjectMemberRecord { projectId: string; userId: string; role: "owner"; status: "active"; createdAt: string; }

export function parseCreateProjectInput(value: unknown): CreateProjectInput {
  if (!value || typeof value !== "object") throw new Error("invalid project input");
  const input = value as Record<string, unknown>;
  if (typeof input.name !== "string" || input.name.trim().length === 0 || input.name.trim().length > 120 || !documentKinds.includes(input.documentKind as DocumentKind) || !decisionModes.includes(input.decisionMode as DecisionMode)) throw new Error("invalid project input");
  return { name: input.name.trim(), documentKind: input.documentKind as DocumentKind, decisionMode: input.decisionMode as DecisionMode };
}
```

`lib/domain/files.ts`：

```ts
export const sourceFileStatuses = ["stored", "parse_failed"] as const;
export type SourceFileStatus = (typeof sourceFileStatuses)[number];
export interface SourceFileRecord { id: string; projectId: string; ownerUserId: string; r2Key: string; displayName: string; contentType: string; byteSize: number; sha256: string; sourceType: "upload"; feedbackRevision: number; status: SourceFileStatus; createdAt: string; }
export function createSourceFileObjectKey(projectId: string, fileId: string): string { return `projects/${projectId}/source-files/${fileId}/original`; }
```

`lib/domain/artifacts.ts`：

```ts
export const artifactVisibilities = ["internal", "client_clean", "delivery", "qa_evidence"] as const;
export type ArtifactVisibility = (typeof artifactVisibilities)[number];
export type ArtifactKind =
  | "triage_card" | "delivery_spec" | "source_extraction" | "evidence_inventory"
  | "source_ledger" | "source_conflict_register" | "market_research" | "liaison_gap_packet" | "liaison_packet" | "pre_call_research_card" | "question_record" | "call_record" | "post_call_closure" | "post_call_confirmation"
  | "outline" | "chapter_argument_card" | "chapter_budget" | "title_graph" | "draft_section" | "draft_markdown" | "internal_draft" | "clean_copy"
  | "client_clean_markdown" | "client_clean_draft" | "finance_trace" | "finance_input_dictionary" | "finance_formula_graph" | "finance_scenario" | "workbook" | "history_closure"
  | "gate_application" | "gate_evidence" | "gate_run_evidence" | "review_evidence" | "delivery_file" | "wps_receipt"
  | "qa_report" | "qa_page" | "page_preview" | "rule_bundle" | "rule_sync_request" | "rule_sync_report";
export const artifactStatuses = ["staged", "active", "superseded", "quarantined"] as const;
export type ArtifactStatus = (typeof artifactStatuses)[number];
export interface ArtifactRecord { id: string; projectId: string; ownerUserId: string; kind: ArtifactKind; visibility: ArtifactVisibility; status: ArtifactStatus; r2Key: string; contentType: string; byteSize: number; sha256: string; feedbackRevision: number; parentArtifactId: string | null; supersededAt: string | null; supersededReason: string | null; createdAt: string; }
export function createArtifactObjectKey(projectId: string, artifactId: string): string { return `projects/${projectId}/artifacts/${artifactId}/content`; }
```

`db/schema.ts` 使用 `sqliteTable`、`text`、`integer`、`index` 与 `uniqueIndex` 定义所有非空字段和如下索引：`idx_projects_owner_updated_at` 对 `(owner_user_id, updated_at)`，`uq_project_members_project_user` 对 `(project_id, user_id)`，`idx_source_files_project_status` 对 `(project_id, status)`，`uq_source_files_r2_key` 对 `r2_key`，`idx_artifacts_project_kind` 对 `(project_id, kind)` 与 `uq_artifacts_r2_key` 对 `r2_key`。`project_members.project_id`、`source_files.project_id` 和 `artifacts.project_id` 引用 `projects.id`；首版项目创建时只写一条 `role='owner', status='active'` membership。所有时间使用 ISO 8601 `text`，所有整数大小与 revision 使用 `integer`。`artifacts` 包含 `kind`、`visibility`、`status text NOT NULL DEFAULT 'staged'`、`parent_artifact_id`、`superseded_at`、`superseded_reason`、当前输入版本的 `feedback_revision` 及 R2 metadata 字段。不要提前创建后续工作流、门控、章节或财务表。

运行 `npm run db:generate`，将生成出的首个 SQL migration 命名为 `db/migrations/0000_beiming_foundation.sql`，并确认生成内容含有 Step 1 要求的 SQL。不要手写第二份语义相同的 migration。

- [ ] **Step 4: 运行领域测试、Drizzle 检查和本地 migration 检查**

Run: `npm run test:run -- tests/domain-contracts.test.ts tests/schema-contract.test.ts`  
Expected: PASS。

Run: `npm run db:check`  
Expected: PASS，Drizzle schema 与 migration snapshot 一致。

Run: `npx wrangler d1 execute beiming-ai-workbench --local --file db/migrations/0000_beiming_foundation.sql`  
Expected: PASS，SQLite 接受迁移中每一条语句。

- [ ] **Step 5: Commit**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
git add db lib/domain tests/domain-contracts.test.ts tests/schema-contract.test.ts drizzle.config.ts
git commit -m "feat: add owner scoped project and file schema"
```

### Task 4: 以可信 Sites owner header 实现项目 repository 与项目 API

**Files:**
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/http.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/runtime.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/auth.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/project-repository.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/api/projects/route.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/project-repository.test.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/projects-route.test.ts`

**Interfaces:**
- Consumes: `Request`、`Headers`、`D1Database`、`parseCreateProjectInput(value)`、`oai-authenticated-user-id`、`oai-authenticated-user-email` 与可选 `oai-authenticated-user-full-name` headers。
- Produces: 下列跨计划稳定接口；后续计划不得改名、改变字段名或从客户端传入 `userId`：

```ts
export interface RuntimeBindings {
  DB: D1Database;
  FILES: R2Bucket;
}

export interface AuthenticatedUser {
  id: string;
  email: string | null;
  fullName: string | null;
}

export interface ProjectRow {
  id: string;
  ownerUserId: string;
  name: string;
  documentKind: DocumentKind;
  decisionMode: DecisionMode;
  currentStage: WorkflowStage;
  feedbackRevision: number;
  currentRulesetVersion: string | null;
  createdAt: string;
  updatedAt: string;
}

export function getRuntimeBindings(): RuntimeBindings;
export function requireWorkspaceUser(headers: Headers): AuthenticatedUser;
export function assertProjectOwner(db: D1Database, projectId: string, userId: string): Promise<ProjectRow>;
```

`ProjectRecord` 是 `ProjectRow` 的 type alias。`createProjectRepository(db)` 仍提供 `listByOwner(ownerUserId): Promise<ProjectRow[]>`、`create(ownerUserId, input, now, id): Promise<ProjectRow>` 与 `findOwned(projectId, ownerUserId): Promise<ProjectRow | null>`；`GET /api/projects` 与 `POST /api/projects` 均先调用 `requireWorkspaceUser(request.headers)`。

- [ ] **Step 1: 写出会失败的 owner 与项目 API 测试**

`tests/projects-route.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { requireWorkspaceUser } from "../lib/server/auth";

describe("trusted owner boundary", () => {
  it("accepts only the Sites authenticated user header", () => {
    expect(requireWorkspaceUser(new Headers({ "oai-authenticated-user-id": "owner_01", "oai-authenticated-user-email": "owner@example.test", "x-owner-user-id": "attacker" }))).toEqual({ id: "owner_01", email: "owner@example.test", fullName: null });
    expect(() => requireWorkspaceUser(new Headers({ "x-owner-user-id": "attacker" }))).toThrow("authentication required");
  });
});
```

`tests/project-repository.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { createProjectRepository } from "../lib/server/project-repository";

function createFakeD1ForProjects(rows: Array<{ id: string; owner_user_id: string; name: string }>) {
  const sql: string[] = [];
  return {
    sql,
    prepare(statement: string) {
      sql.push(statement);
      return {
        bind(ownerUserId: string) {
          return { all: async () => ({ results: rows.filter((row) => row.owner_user_id === ownerUserId) }) };
        },
      };
    },
  } as unknown as D1Database & { sql: string[] };
}

function createFakeD1ForProjectCreation() {
  const batchStatements: string[] = [];
  const db = {
    batch: async (statements: Array<{ statement: string }>) => { batchStatements.push(...statements.map((item) => item.statement)); return []; },
    prepare(statement: string) {
      return {
        statement,
        bind() {
          return {
            statement,
            first: async () => ({ id: "p1", owner_user_id: "owner_a", name: "示例项目", document_kind: "business_plan", decision_mode: "standard", current_stage: "new", feedback_revision: 0, current_ruleset_version: null, created_at: "2026-08-27T00:00:00.000Z", updated_at: "2026-08-27T00:00:00.000Z" }),
          };
        },
      };
    },
  };
  return Object.assign(db, { batchStatements }) as unknown as D1Database & { batchStatements: string[] };
}

describe("project repository", () => {
  it("lists only the requesting owner’s projects", async () => {
    const db = createFakeD1ForProjects([{ id: "p1", owner_user_id: "owner_a", name: "A" }, { id: "p2", owner_user_id: "owner_b", name: "B" }]);
    const projects = await createProjectRepository(db).listByOwner("owner_a");
    expect(projects.map((project) => project.id)).toEqual(["p1"]);
    expect(db.sql[0]).toContain("WHERE owner_user_id = ?");
    expect(db.sql[0]).toContain("ORDER BY updated_at DESC");
  });

  it("creates the project and its sole owner membership atomically", async () => {
    const db = createFakeD1ForProjectCreation();
    await createProjectRepository(db).create("owner_a", { name: "示例项目", documentKind: "business_plan", decisionMode: "standard" }, "2026-08-27T00:00:00.000Z", "p1");
    expect(db.batchStatements).toEqual(expect.arrayContaining([
      expect.stringContaining("INSERT INTO projects"),
      expect.stringContaining("INSERT INTO project_members"),
    ]));
  });
});
```

- [ ] **Step 2: 运行测试，确认认证和 repository 模块缺失**

Run: `npm run test:run -- tests/projects-route.test.ts tests/project-repository.test.ts`  
Expected: FAIL，`auth` 与 `project-repository` 模块不存在。

- [ ] **Step 3: 写入服务器边界与最小项目持久化实现**

`lib/server/http.ts`：

```ts
export class HttpProblem extends Error { constructor(public readonly status: number, message: string) { super(message); } }
export function problemResponse(error: unknown): Response { const problem = error instanceof HttpProblem ? error : new HttpProblem(500, "internal error"); return Response.json({ error: problem.message }, { status: problem.status }); }
```

`lib/server/runtime.ts` 用 Sites initializer 产生的 server-only runtime accessor 取得 deployment `env`，并将其收窄到下面的跨计划 API；不得从 React component 或浏览器代码读取 binding：

```ts
export interface RuntimeBindings {
  DB: D1Database;
  FILES: R2Bucket;
}

export function getRuntimeBindings(): RuntimeBindings {
  const env = getSitesRuntimeEnv() as Partial<RuntimeBindings>;
  if (!env.DB || !env.FILES) throw new HttpProblem(500, "Sites storage bindings are unavailable");
  return { DB: env.DB, FILES: env.FILES };
}
```

`getSitesRuntimeEnv` 必须是 Task 1 生成 scaffold 已使用的 server runtime accessor 的本地私有 adapter；实现时将这一个名字替换为生成器的实际 accessor 并保留 `getRuntimeBindings(): RuntimeBindings` 的导出签名。不得把 adapter 或 binding 类型导出给客户端。

`lib/server/auth.ts`：

```ts
import { HttpProblem } from "./http";
export interface AuthenticatedUser { id: string; email: string | null; fullName: string | null; }
export function requireWorkspaceUser(headers: Headers): AuthenticatedUser {
  const id = headers.get("oai-authenticated-user-id");
  if (!id) throw new HttpProblem(401, "authentication required");
  const encodedName = headers.get("oai-authenticated-user-full-name");
  const nameEncoding = headers.get("oai-authenticated-user-full-name-encoding");
  return { id, email: headers.get("oai-authenticated-user-email"), fullName: encodedName && nameEncoding === "percent-encoded-utf-8" ? decodeURIComponent(encodedName) : null };
}
```

`lib/server/project-repository.ts` 必须仅使用一条 SQL statement 一个 `prepare()` 调用，`listByOwner` 必须执行：

```sql
SELECT id, owner_user_id, name, document_kind, decision_mode, current_stage, feedback_revision, current_ruleset_version, created_at, updated_at
FROM projects WHERE owner_user_id = ? ORDER BY updated_at DESC
```

`create` 使用固定的 `current_stage = 'new'`、`feedback_revision = 0`、`current_ruleset_version = null`，并用同一个 D1 `batch` 写入 `projects` 与一条 `(project_id, owner_user_id, role='owner', status='active')` membership；任一 insert 失败时两条均不得提交。随后调用 `findOwned` 返回完整 `ProjectRow`；`findOwned` 的 predicate 必须同时是 `id = ? AND owner_user_id = ?`。所有 SQL bind 值使用参数，不串接来自请求的文本。导出下列所有权断言；不存在和非 owner 必须共用 `404`，使调用方无法区分：

```ts
export async function assertProjectOwner(db: D1Database, projectId: string, userId: string): Promise<ProjectRow> {
  const project = await createProjectRepository(db).findOwned(projectId, userId);
  if (!project) throw new HttpProblem(404, "project not found");
  return project;
}
```

`app/api/projects/route.ts` 中的 handlers 将生成器提供的 `DB` runtime binding 传入 repository，不从客户端读取 owner：

```ts
export async function GET(request: Request) {
  try {
    const user = requireWorkspaceUser(request.headers);
    const { DB } = getRuntimeBindings();
    return Response.json(await createProjectRepository(DB).listByOwner(user.id));
  } catch (error) {
    return problemResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    const user = requireWorkspaceUser(request.headers);
    const { DB } = getRuntimeBindings();
    let body: unknown;
    try { body = await request.json(); } catch { throw new HttpProblem(400, "invalid project input"); }
    const input = parseCreateProjectInput(body);
    const record = await createProjectRepository(DB).create(user.id, input, new Date().toISOString(), crypto.randomUUID());
    return Response.json(record, { status: 201 });
  } catch (error) {
    return problemResponse(error);
  }
}
```

两个 handler 统一 `catch` 后调用 `problemResponse(error)`；`POST` 的 JSON 解析异常显式转换为 `HttpProblem(400, "invalid project input")`。生成器的 server runtime accessor 若与模板不同，保留它的现有导入路径，但最终调用边界必须精确等价于 `createProjectRepository(DB)`，而不是把 `DB` 放入组件 props 或客户端 bundle。

- [ ] **Step 4: 运行 repository 与 API 测试**

Run: `npm run test:run -- tests/projects-route.test.ts tests/project-repository.test.ts`  
Expected: PASS，缺 header 返回认证错误，伪造的 `x-owner-user-id` 没有授权作用，查询按 owner 过滤和时间倒序。

- [ ] **Step 5: Commit**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
git add app/api/projects lib/server/http.ts lib/server/runtime.ts lib/server/auth.ts lib/server/project-repository.ts tests/project-repository.test.ts tests/projects-route.test.ts
git commit -m "feat: add owner scoped project API"
```

### Task 5: 实现 R2 原始文件上传、SHA-256 与 D1 metadata 一致性

**Files:**
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/file-repository.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/file-storage.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/lib/server/artifact-storage.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/files/route.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/file-storage.test.ts`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/files-route.test.ts`

**Interfaces:**
- Consumes: `R2Bucket`、`D1Database`、`assertProjectOwner(db, projectId, userId)`、`SourceFileRecord`、`ArtifactRecord`、multipart form field `file`。
- Produces: `sha256Hex(bytes: ArrayBuffer): Promise<string>`、`storeOriginalSourceFile(deps, input): Promise<SourceFileRecord>`、`readSourceFileBytesForOwner(input)`、`GET /api/projects/[projectId]/files`、`POST /api/projects/[projectId]/files`，以及后续工作流可直接调用的完整 artifact 契约：

```ts
export interface PutArtifactInput {
  bindings: RuntimeBindings;
  projectId: string;
  userId: string;
  artifactId: string;
  kind: ArtifactKind;
  visibility: ArtifactVisibility;
  status: ArtifactStatus;
  contentType: string;
  bytes: ArrayBuffer;
  feedbackRevision: number;
  parentArtifactId: string | null;
  createdAt: string;
}

export interface GetArtifactForOwnerInput {
  db: D1Database;
  projectId: string;
  artifactId: string;
  userId: string;
}

export interface ReadSourceFileBytesForOwnerInput {
  db: D1Database;
  bucket: R2Bucket;
  projectId: string;
  fileId: string;
  userId: string;
}

export interface ReadArtifactBytesForOwnerInput {
  db: D1Database;
  bucket: R2Bucket;
  projectId: string;
  artifactId: string;
  userId: string;
}

export interface PrepareArtifactSupersessionInput {
  projectId: string;
  artifactId: string;
  userId: string;
  supersededAt: string;
  supersededReason: string;
}

export interface FinalizeArtifactBatchInput {
  projectId: string;
  userId: string;
  artifactIds: readonly string[];
  verifiedArtifactIds: readonly string[];
  activatedAt: string;
  quarantineReason: string;
}

export async function putArtifact(input: PutArtifactInput): Promise<ArtifactRecord>;
export async function getArtifactForOwner(input: GetArtifactForOwnerInput): Promise<ArtifactRecord>;
export async function readSourceFileBytesForOwner(input: ReadSourceFileBytesForOwnerInput): Promise<{ record: SourceFileRecord; bytes: ArrayBuffer }>;
export async function readArtifactBytesForOwner(input: ReadArtifactBytesForOwnerInput): Promise<{ record: ArtifactRecord; bytes: ArrayBuffer }>;
export function prepareArtifactSupersession(db: D1Database, input: PrepareArtifactSupersessionInput): D1PreparedStatement;
export async function finalizeArtifactBatch(db: D1Database, input: FinalizeArtifactBatchInput): Promise<void>;
```

业务调用 `putArtifact` 必须显式传入 `status: "active"`；只有已经验证但尚未签发的候续工件传 `status: "staged"`。`source_files` 与 artifact 继续保持两条独立通道，Plan 02 使用 `sourceFileId` 配合 `readSourceFileBytesForOwner`，不得把上传原件伪装为 artifact。所有这些接口只接受服务端取得的 user ID，不接受浏览器声称的 owner 身份。

- [ ] **Step 1: 写出会失败的 SHA / R2 / metadata 测试**

`tests/file-storage.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { storeOriginalSourceFile } from "../lib/server/file-storage";

describe("original source-file storage", () => {
  it("writes opaque R2 bytes before creating one matching metadata record", async () => {
    const events: string[] = [];
    const result = await storeOriginalSourceFile({
      bucket: { put: async (key: string, value: ArrayBuffer) => { events.push(`put:${key}:${value.byteLength}`); } } as unknown as R2Bucket,
      fileRepository: { create: async (record) => { events.push(`metadata:${record.r2Key}:${record.sha256}`); return record; } },
      idFactory: () => "file_01",
      now: () => "2026-08-27T00:00:00.000Z",
    }, { projectId: "project_01", ownerUserId: "owner_01", feedbackRevision: 0, file: new File(["abc"], "示例资料.pdf", { type: "application/pdf" }) });
    expect(result.r2Key).toBe("projects/project_01/source-files/file_01/original");
    expect(result.displayName).toBe("示例资料.pdf");
    expect(result.sha256).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    expect(events[0]).toBe("put:projects/project_01/source-files/file_01/original:3");
    expect(events[1]).toContain("metadata:projects/project_01/source-files/file_01/original:");
  });
});
```

`tests/files-route.test.ts` 必须覆盖三种 API 响应：无可信 header 的 `POST` 返回 `401`；未知或非 owner 的 project 返回 `404` 且 R2 `put` 未调用；owner 的有效 multipart 上传返回 `201`、只回传 metadata 而不回传原始字节。

在 `tests/file-storage.test.ts` 加入以下 owner read 契约。`fakeBucket` 必须使 `get(key)` 返回 `{ arrayBuffer: async () => new TextEncoder().encode("abc").buffer }`，使读取路径可验证且不触碰真实 R2：

```ts
import { readSourceFileBytesForOwner } from "../lib/server/file-storage";

it("returns source bytes only for the source file owner", async () => {
  await expect(readSourceFileBytesForOwner({ db: fakeDbWithSourceFile("owner_01"), bucket: fakeBucket, projectId: "project_01", fileId: "file_01", userId: "owner_01" })).resolves.toMatchObject({ record: { id: "file_01", ownerUserId: "owner_01" } });
  await expect(readSourceFileBytesForOwner({ db: fakeDbWithSourceFile("owner_01"), bucket: fakeBucket, projectId: "project_01", fileId: "file_01", userId: "owner_02" })).rejects.toThrow("source file not found");
});
```

在 `tests/files-route.test.ts` 加入 artifact 生命周期契约：`putArtifact` 先通过 `assertProjectOwner` 才写 R2，写入 `projects/project_01/artifacts/artifact_01/content`，计算 SHA-256，并以调用方明确传入的 `status: "active"` 插入唯一 D1 metadata；`getArtifactForOwner` 与 `readArtifactBytesForOwner` 对另一个 `userId` 均抛出 `HttpProblem(404, "artifact not found")`，正确 owner 得到 `ArtifactRecord` 和 `ArrayBuffer`。另加一个两个 staged artifact 的 fake D1 batch：当 `artifactIds` 和 `verifiedArtifactIds` 完全相等时，`finalizeArtifactBatch` 只在两条记录均为 `staged` 时原子写为 `active`；任一 record 不存在、非 owner 或不是 `staged` 时不得激活任何 artifact，并写成 `quarantined` 与 `quarantineReason`。最后断言 `prepareArtifactSupersession` 返回的 `D1PreparedStatement` SQL 含 `status = 'superseded'`、`superseded_at = ?`、`superseded_reason = ?` 与 `project_id = ? AND id = ? AND owner_user_id = ?`。

- [ ] **Step 2: 运行测试，确认 storage 与文件 route 缺失**

Run: `npm run test:run -- tests/file-storage.test.ts tests/files-route.test.ts`  
Expected: FAIL，`file-storage` 与 files route 模块不存在。

- [ ] **Step 3: 写入最小的原件存储与 owner-scoped route**

`lib/server/file-storage.ts` 需使用 Web Crypto，不能加入 Node `crypto` 或文件系统：

```ts
import { createSourceFileObjectKey, type SourceFileRecord } from "../domain/files";

export async function sha256Hex(bytes: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function storeOriginalSourceFile(deps: StoreSourceFileDeps, input: StoreSourceFileInput): Promise<SourceFileRecord> {
  const id = deps.idFactory();
  const bytes = await input.file.arrayBuffer();
  const r2Key = createSourceFileObjectKey(input.projectId, id);
  const sha256 = await sha256Hex(bytes);
  await deps.bucket.put(r2Key, bytes, { httpMetadata: { contentType: input.file.type || "application/octet-stream" } });
  const record: SourceFileRecord = { id, projectId: input.projectId, ownerUserId: input.ownerUserId, r2Key, displayName: input.file.name, contentType: input.file.type || "application/octet-stream", byteSize: bytes.byteLength, sha256, sourceType: "upload", feedbackRevision: input.feedbackRevision, status: "stored", createdAt: deps.now() };
  try { return await deps.fileRepository.create(record); } catch (error) { await deps.bucket.delete(r2Key); throw error; }
}
```

在同文件定义完整类型：

```ts
export interface StoreSourceFileDeps { bucket: Pick<R2Bucket, "put" | "delete">; fileRepository: { create(record: SourceFileRecord): Promise<SourceFileRecord> }; idFactory(): string; now(): string; }
export interface StoreSourceFileInput { projectId: string; ownerUserId: string; feedbackRevision: number; file: File; }

export async function readSourceFileBytesForOwner(input: ReadSourceFileBytesForOwnerInput): Promise<{ record: SourceFileRecord; bytes: ArrayBuffer }> {
  const record = await findSourceFileForOwner(input.db, input.projectId, input.fileId, input.userId);
  if (!record) throw new HttpProblem(404, "source file not found");
  const object = await input.bucket.get(record.r2Key);
  if (!object) throw new HttpProblem(409, "source file bytes missing");
  return { record, bytes: await object.arrayBuffer() };
}
```

`lib/server/file-repository.ts` 的 `listOwned(projectId, ownerUserId)` 采用 `WHERE project_id = ? AND owner_user_id = ? ORDER BY created_at DESC`，`create(record)` 以 prepared `INSERT` 写入所有 metadata 字段。它还导出 `findSourceFileForOwner(db, projectId, fileId, userId): Promise<SourceFileRecord | null>`，其唯一 SQL predicate 必须为 `project_id = ? AND id = ? AND owner_user_id = ?`。它不接收原始字节，也不生成 R2 key。

`lib/server/artifact-storage.ts` 按以下顺序实现已锁定的 API：

```ts
export async function putArtifact(input: PutArtifactInput): Promise<ArtifactRecord> {
  await assertProjectOwner(input.bindings.DB, input.projectId, input.userId);
  const r2Key = createArtifactObjectKey(input.projectId, input.artifactId);
  const sha256 = await sha256Hex(input.bytes);
  await input.bindings.FILES.put(r2Key, input.bytes, { httpMetadata: { contentType: input.contentType } });
  const record: ArtifactRecord = { id: input.artifactId, projectId: input.projectId, ownerUserId: input.userId, kind: input.kind, visibility: input.visibility, status: input.status, r2Key, contentType: input.contentType, byteSize: input.bytes.byteLength, sha256, feedbackRevision: input.feedbackRevision, parentArtifactId: input.parentArtifactId, supersededAt: null, supersededReason: null, createdAt: input.createdAt };
  try { await insertArtifactRecord(input.bindings.DB, record); return record; } catch (error) { await input.bindings.FILES.delete(r2Key); throw error; }
}

export async function getArtifactForOwner(input: GetArtifactForOwnerInput): Promise<ArtifactRecord> {
  const row = await selectArtifactRecord(input.db, input.projectId, input.artifactId, input.userId);
  if (!row) throw new HttpProblem(404, "artifact not found");
  return row;
}

export async function readArtifactBytesForOwner(input: ReadArtifactBytesForOwnerInput): Promise<{ record: ArtifactRecord; bytes: ArrayBuffer }> {
  const record = await getArtifactForOwner(input);
  const object = await input.bucket.get(record.r2Key);
  if (!object) throw new HttpProblem(409, "artifact bytes missing");
  return { record, bytes: await object.arrayBuffer() };
}

export function prepareArtifactSupersession(db: D1Database, input: PrepareArtifactSupersessionInput): D1PreparedStatement {
  return db.prepare("UPDATE artifacts SET status = 'superseded', superseded_at = ?, superseded_reason = ? WHERE project_id = ? AND id = ? AND owner_user_id = ? AND status = 'active'").bind(input.supersededAt, input.supersededReason, input.projectId, input.artifactId, input.userId);
}
```

在同文件定义并导出用于上面函数的两条 prepared-SQL helper：`insertArtifactRecord(db: D1Database, record: ArtifactRecord): Promise<void>` 和 `selectArtifactRecord(db: D1Database, projectId: string, artifactId: string, userId: string): Promise<ArtifactRecord | null>`。后者的唯一 SQL predicate 必须含有 `project_id = ? AND id = ? AND owner_user_id = ?`；任何调用 `getArtifactForOwner` 的 handler 都不得自行写该 SQL。

`finalizeArtifactBatch` 先比较去重后的 `artifactIds` 和 `verifiedArtifactIds` 是否集合完全相等；不相等则抛出 `HttpProblem(409, "artifact verification mismatch")`，不写 D1。相等时用一条带 `IN` placeholders 的 guarded `UPDATE` 完成激活：外层只更新指定 `project_id`、`owner_user_id`、`status = 'staged'` 的 ID；内层 `SELECT COUNT(*)` 使用相同 project、owner、ID 与 staged 条件，只有 count 等于 ID 数量时外层才将所有记录同时写为 `active`。这样结果只能是所有指定 verified staged artifact 同时 active，或零条 active。最小实现如下：

```ts
export async function finalizeArtifactBatch(db: D1Database, input: FinalizeArtifactBatchInput): Promise<void> {
  const ids = [...new Set(input.artifactIds)];
  const verified = [...new Set(input.verifiedArtifactIds)];
  if (ids.length === 0 || ids.length !== verified.length || ids.some((id) => !verified.includes(id))) throw new HttpProblem(409, "artifact verification mismatch");
  const slots = ids.map(() => "?").join(", ");
  const guarded = `UPDATE artifacts SET status = 'active' WHERE project_id = ? AND owner_user_id = ? AND status = 'staged' AND id IN (${slots}) AND (SELECT COUNT(*) FROM artifacts WHERE project_id = ? AND owner_user_id = ? AND status = 'staged' AND id IN (${slots})) = ?`;
  const result = await db.prepare(guarded).bind(input.projectId, input.userId, ...ids, input.projectId, input.userId, ...ids, ids.length).run();
  if (result.meta.changes === ids.length) return;
  await db.prepare(`UPDATE artifacts SET status = 'quarantined', superseded_reason = ? WHERE project_id = ? AND owner_user_id = ? AND status = 'staged' AND id IN (${slots})`).bind(input.quarantineReason, input.projectId, input.userId, ...ids).run();
  throw new HttpProblem(409, "artifact batch not finalized");
}
```

`app/api/projects/[projectId]/files/route.ts` 的 `POST` 顺序固定：取得可信 owner → `findOwned(projectId, owner)` → `await request.formData()` → 确认 `file` 是 `File` 且 `file.size > 0` → 调用 `storeOriginalSourceFile` → `Response.json(record, { status: 201 })`。无文件或空文件返回 `400` 的 `{ "error": "file is required" }`；非 owner 与不存在项目均返回 `404` 的 `{ "error": "project not found" }`，从而不泄露项目存在性。`GET` 使用相同 owner/project 验证后返回 metadata array，永不调用 R2 `get`。

- [ ] **Step 4: 运行文件存储与 API 测试**

Run: `npm run test:run -- tests/file-storage.test.ts tests/files-route.test.ts`  
Expected: PASS，SHA 与 `abc` 的已知 digest 一致；R2 使用不含展示文件名的 key；metadata 仅在 R2 put 后创建；未授权或非 owner 路径未触碰 R2。

Expected additional artifact assertions: `putArtifact` 对可访问项目返回含 SHA、feedback revision 和 parent artifact ID 的 `ArtifactRecord`；非 owner 不会创建 R2 object；`getArtifactForOwner` 不返回 bytes 且跨 owner 得到同样的 `404`。

- [ ] **Step 5: 验证 migration 的代表性查询计划**

将 Step 3 的本地 D1 数据库保持在已应用 migration 状态，然后运行：

```bash
npx wrangler d1 execute beiming-ai-workbench --local --command 'EXPLAIN QUERY PLAN SELECT id, owner_user_id, name FROM projects WHERE owner_user_id = "owner_01" ORDER BY updated_at DESC'
npx wrangler d1 execute beiming-ai-workbench --local --command 'EXPLAIN QUERY PLAN SELECT id, r2_key FROM source_files WHERE project_id = "project_01" AND status = "stored"'
```

Expected: 两条输出分别包含 `idx_projects_owner_updated_at` 与 `idx_source_files_project_status`；若任一索引未被计划使用，调整 schema 中该索引的列顺序，重新生成 migration、重跑此 task 的所有测试，再继续。

- [ ] **Step 6: Commit**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
git add app/api/projects lib/server/file-repository.ts lib/server/file-storage.ts lib/server/artifact-storage.ts tests/file-storage.test.ts tests/files-route.test.ts
git commit -m "feat: add R2 source file foundation"
```

### Task 6: 在首次预览之后接入唯一品牌社交卡并完成 metadata 与构建验证

**Files:**
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-social-card-20260827/og.png`（唯一 imagegen 子代理的站点外输出）
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/public/og.png`
- Create: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/tests/site-metadata.test.ts`
- Modify: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827/app/layout.tsx`

**Interfaces:**
- Consumes: Task 2 已打开且持续复用的首个预览 tab、`public/og.png`、站点根 metadata。
- Produces: `metadata.openGraph` 与 `metadata.twitter` 使用同一个绝对可信站点 origin 下的 `/og.png`；图像标题为“北冥商业文案 AI 工作台”，不继承任何项目页面的客户数据。

- [ ] **Step 1: 先写会失败的社交 metadata 测试**

创建 `tests/site-metadata.test.ts`：

```ts
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { buildMetadata } from "../app/layout";

describe("site-wide social preview", () => {
  it("uses the public branded card for Open Graph and X", () => {
    expect(existsSync(resolve("public/og.png"))).toBe(true);
    const metadata = buildMetadata("https://beiming-ai-workbench.example");
    expect(metadata.openGraph?.title).toBe("北冥商业文案 AI 工作台");
    expect(metadata.openGraph?.images).toEqual(["https://beiming-ai-workbench.example/og.png"]);
    expect(metadata.twitter?.images).toEqual(["https://beiming-ai-workbench.example/og.png"]);
  });
});
```

- [ ] **Step 2: 运行测试，确认当前 metadata 没有社交卡**

Run: `npm run test:run -- tests/site-metadata.test.ts`  
Expected: FAIL，因为 `public/og.png` 与 `openGraph` / `twitter` metadata 尚未同时存在。

- [ ] **Step 3: 在首次预览已完成的前提下，启动唯一 imagegen 子代理**

仅由 Site-owning agent 派生一个 `fork_turns="none"` 的图像子代理；给它以下完整、不可扩展的任务说明：

```text
只执行一次 imagegen 请求，生成一张 3840 × 2160、高质量横向品牌社交卡。卡片需以可读中文排字准确呈现：主标题“北冥商业文案 AI 工作台”；副标题“把证据、版本与交付门放在同一项目里”。视觉为安静、精确的 Apple 风格专业工作台：#F5F5F7 和 #FFFFFF 实体表面、#1D1D1F 主文字、#0071E3 克制强调、少量 248px 左栏 / 主工作区 / 320px 检查器的抽象布局暗示。不要 Apple Logo、渐变光斑、满屏毛玻璃、虚构业务数据、客户名称、文件名、密钥或人物肖像。将唯一结果保存到 /Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-social-card-20260827/og.png，然后只返回该绝对路径。不得调用任何 Sites 工具、不得读取或编辑站点目录、不得初始化站点、不得派生代理。
```

Site-owning agent 检查图上两处中文是否缺字、错字或被虚构；仅在不可用时，使用 `followup_task` 向同一子代理明确授权“额外且最后一次” imagegen 重试，不得新建第二个图像代理。图片可用后将其复制为 `public/og.png`；Site-owning agent 负责此复制和源代码改动，子代理绝不写入站点 checkout。

- [ ] **Step 4: 写入可信绝对 URL 的全站 Open Graph 与 X metadata**

在 `app/layout.tsx` 用下列 metadata 替换 Task 2 的简化对象；生产中 `metadataBase` 只可由已配置的 Sites deployment origin 注入，不能信任 `x-forwarded-host`：

```tsx
import type { Metadata } from "next";

export function buildMetadata(siteOrigin = process.env.SITE_ORIGIN): Metadata {
  const image = siteOrigin ? new URL("/og.png", siteOrigin).toString() : undefined;
  return {
    metadataBase: siteOrigin ? new URL(siteOrigin) : undefined,
    title: "北冥商业文案 AI 工作台",
    description: "将订单、证据、版本与交付门置于同一项目的私有工作台。",
    openGraph: {
      title: "北冥商业文案 AI 工作台",
      description: "将订单、证据、版本与交付门置于同一项目的私有工作台。",
      ...(image ? { images: [image] } : {}),
    },
    twitter: {
      card: "summary_large_image",
      title: "北冥商业文案 AI 工作台",
      description: "将订单、证据、版本与交付门置于同一项目的私有工作台。",
      ...(image ? { images: [image] } : {}),
    },
  };
}

export const metadata = buildMetadata();
```

在 `.env.example` 新增非机密 `SITE_ORIGIN=https://beiming-ai-workbench.example` 作为格式示例；实际私密 Sites deployment 时由托管配置覆盖为已确认的 canonical origin。未配置可信 origin 时 metadata 必须省略 `og:image` 与 X image，而不是使用示例域名。不要把 `OPENAI_API_KEY`、用户 ID、配对令牌或客户信息写入 `.env.example`。

- [ ] **Step 5: 运行 metadata 测试、全量测试和最终 build**

Run: `npm run test:run -- tests/site-metadata.test.ts`  
Expected: PASS。

Run: `npm run check`  
Expected: PASS，`tsc --noEmit` 与 Task 1–6 的所有非 watch 测试通过。

Run: `npm run build`  
Expected: PASS，构建包含 Cloudflare Worker 和静态 `public/og.png`，没有把 server-only R2 / D1 binding 打进浏览器 bundle。

- [ ] **Step 6: Commit**

```bash
cd '/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827'
git add app/layout.tsx public/og.png tests/site-metadata.test.ts .env.example
git commit -m "feat: add branded social preview metadata"
```

## Self-Review

### 1. Spec coverage

- Section 5 的三栏、token、断点、动效降级和反向视觉约束：Task 2。
- Section 6 的首页任务入口、项目名、当前状态、`feedback_revision`、检查器与主动作：Task 2；其余路由明确不属于本基础切片。
- Section 9 的 Sites capability path、D1 / R2、Server Components 与 Route Handlers：Task 1、4、5。
- Section 11 的本阶段 `projects`、`source_files`、`artifacts`、owner 查询索引、R2 metadata 唯一性、artifact staged / active / superseded / quarantined 状态与正式记录所需 SHA / revision：Task 3、5。工作流、门控、章节、财务、设备和审计表被后续子系统计划覆盖。
- Section 12 的原件保留、SHA、独立 metadata、R2 不以客户名称命名路径、解析失败不可删除原则：Task 3、5；解析器本身不在基础范围，后续 Plan 02 使用 `sourceFileId` 与 `readSourceFileBytesForOwner` 读取原件。
- Section 17 的服务端鉴权、不可猜 R2 key、文件名仅显示、无密钥进入客户端：Task 4、5、6。
- Section 18 的身份 / owner、跨 owner `404`、上传 SHA、R2 metadata 一致性、artifact 暂存签发 / supersession / quarantine、D1 migration / 查询计划、Worker build 自动验证：Task 3–6。
- Section 19 的首个可识别预览及“先 `curl`、后 `open_in_codex`”门：Task 2 Step 5–7；社交卡在首次预览后：Task 6。
- Section 20 的 owner-only 私密站点与未配置模型不得伪装成功：Task 1、2；本切片没有 AI action 后端，按钮仅为明确的未执行动作。

无缺口：本计划刻意只实现被分配的“Sites 基础、Apple UI 壳、首个可识别预览、D1/R2 项目与文件基础、社交预览”；AI、规则包、完整工作流、门控、WPS、导出和私密部署留给其各自的后续实施计划，而不是在本计划内伪实现。

### 2. Placeholder scan

已检查标题、任务、代码步骤、命令和自审内容；没有未填充标记、泛化错误处理指令、没有测试正文的测试步骤或依赖读者回看其他任务的指令。开发服务器端口用 `<dev-server-printed-port>` 仅表示必须替换为本次 `npm run dev` 实际打印值，且同一段明确禁止猜测或扫描端口。

### 3. Type consistency

- `PreviewProject` 从 `lib/preview-project.ts` 传给 `WorkbenchShell`，并由首页唯一使用；阶段数量、字段名和主动作与预览测试一致。
- `CreateProjectInput`、`ProjectRecord`、`SourceFileRecord`、`ArtifactRecord`、`parseCreateProjectInput`、`createSourceFileObjectKey` 和 `createArtifactObjectKey` 都在 Task 3 定义，并被 Task 4、5 的 repository / storage 接口直接消费。
- `requireWorkspaceUser`、`HttpProblem`、`createProjectRepository`、`storeOriginalSourceFile` 的名称、参数和返回值均先在对应 task 的 Interfaces 中固定，后续任务未改名。
- `getRuntimeBindings`、`requireWorkspaceUser`、`assertProjectOwner`、`putArtifact`、`getArtifactForOwner`、`readSourceFileBytesForOwner`、`readArtifactBytesForOwner`、`prepareArtifactSupersession` 和 `finalizeArtifactBatch` 的名称、全量字段和 owner 边界已在 Task 4–5 锁定；后续计划只可复用这些导出，不能自行建立平行存取接口。
- R2 key 始终为 `projects/{projectId}/source-files/{fileId}/original`；测试、storage、D1 metadata 与索引验证使用同一拼法。
- 首次预览只打开一次，Task 6 仅接入 metadata 与 `public/og.png`，不会打开新 tab 或替换首个预览 tab。

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-08-27-beiming-ai-workbench-01-foundation-preview.md`. Two execution options:

1. **Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

2. **Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
