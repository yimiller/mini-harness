# COMPARISON —— GitHub 上 star 最高的 harness 项目是怎么做的

> **取数方法**（可复现）：GitHub Search API，按 star 降序。
> ```bash
> curl -s -H "Authorization: token $GH_TOKEN" \
>   "https://api.github.com/search/repositories?q=agent+harness&sort=stars&order=desc&per_page=20"
> curl -s -H "Authorization: token $GH_TOKEN" \
>   "https://api.github.com/search/repositories?q=coding+agent+in:name,description&sort=stars&order=desc&per_page=20"
> ```
> 快照时间：**2026-12-17**（星数会变，只看相对量级）。许可证以仓库 LICENSE 为准，多数为 MIT。

---

## 1. 星标全景（按 star 降序）

| # | 项目 | Star | 语言 | 一句话定位 |
|---|---|---|---|---|
| 1 | affaan-m/ECC | 323.9k | JS/TS | 把 agent harness 当"操作系统"来做性能优化 |
| 2 | anomalyco/opencode | 233.6k | Rust | 终端里的开源编码 agent |
| 3 | DietrichGebert/ponytail | 214.7k | JS | 让 agent 像"最懒的资深工程师"那样思考 |
| 4 | ultraworkers/claw-code | 194.4k | Rust | agent 展馆式工程 |
| 5 | anthropics/claude-code | 159.5k | TS | 终端里的 agentic 编码工具 |
| 6 | garrytan/gstack | 144.4k | TS | 让 agent 写的代码"值得信任"：review / QA / 破坏性命令守卫 |
| 7 | openai/codex | 138.8k | Rust | 开源编码 agent，仓库即真相 |
| 8 | earendil-works/pi | 127.4k | TS | 统一 LLM API + agent loop + TUI 的工具箱 |
| 9 | bytedance/deer-flow | 86.5k | Python | 长周期 SuperAgent：沙箱 + 记忆 + 子代理 |
| 10 | ruvnet/ruflo | 84.5k | TS | "原始的 agent harness"，多 agent 编排 |
| 11 | headroomlabs-ai/headroom | 82.2k | Python | 压缩工具输出/日志/文件，省 token |
| 12 | shareAI-lab/learn-claude-code | 81.8k | Python | "Bash 就够了"：从 0 到 1 的 nano harness |
| 13 | alibaba/open-code-review | 59.5k | Java | 阿里规模的混合架构代码评审 agent |
| 14 | zhayujie/CowAgent | 48.4k | Python | 个人 AI 助手 & Agent Harness，自进化记忆 |
| 15 | langchain-ai/deepagents | 32.0k | Python | "全家桶" harness：规划 + 文件系统 + 子代理 |
| 16 | openai/openai-agents-python | 31.3k | Python | 轻量多 agent 框架：handoff / guardrail / tracing |
| 17 | nanocoai/nanoclaw | 31.3k | Python | 自托管的常驻 AI 助理 |
| 18 | xai-org/grok-build | 28.3k | Rust | 编码 agent harness + TUI |
| 19 | walkinglabs/learn-harness-engineering | 27.2k | TS | 新手向 harness 工程课 + 四家前沿 harness 逆向拆解 |

> 星数只说明**关注度**，不代表**可读性**。真正适合新手抄的往往是 12 和 19 这种"课程型"仓库。

---

## 2. 逐项目：最值得抄的一点

### shareAI-lab/learn-claude-code（81.8k · Python）★ 新手首选
- **结构**：`s01_agent_loop` → `s02_tool_use` → `s03_permission` → `s04_hooks` → … → `s17_goal_loop`，每节一个 `code.py`。
- **核心观点**：*Agency comes from the model. An Agent Product = Model + Harness.*（能动性来自模型训练，代码只是车）
- **抄什么**：它的 `s01` 就是本教程关卡 1；先跑它的 s01，再跑我们的，再读它的 s03/s08/s12（权限 / 压缩 / 后台任务）。

### walkinglabs/learn-harness-engineering（27.2k · TypeScript）★ 框架
- **核心框架**：五子系统 —— **指令 / 工具 / 环境 / 状态 / 反馈**，和本教程第 3 节的表一一对应。
- **亮点**：`docs/*/harness-designs/` 下对 **Pi、Claude Code、Codex、DeepSeek** 四家做了逆向拆解（16 种语言）。
- **抄什么**：直接用它的五子系统给任何 harness 项目做体检表。

### anthropics/claude-code（159.5k · TypeScript）
- **harness 机制**：四层记忆、五级 compaction、hooks（工具前后钩子）、sub-agent 隔离。
- **源码入口**：仓库里的 `plugins/`、`mods/`、`scripts/`；核心实现不开源，看 `docs` 类的拆解更快。
- **抄什么**：**compaction 分级**（历史先摘要、再压缩工具输出、最后才截断）与 **hooks**（工具执行前后的可插拔干预）。

### openai/codex（138.8k · Rust）★ 可读性最好的生产实现
- **源码入口**：`codex-rs/core/src/` —— `codex_thread.rs`（线程/会话）、`compact.rs`（压缩）、`agents_md.rs`（AGENTS.md 装载）、`codex_delegate.rs`（委派）、`apply_patch.rs`（补丁应用）。
- **核心主张**：*repository as source of truth*，AGENTS.md 只是"目录页"，worktree 做隔离。
- **抄什么**：`agents_md.rs` 的**分层指令装载**（全局 → 目录 → 子目录），和 `compact.rs` 的压缩入口。

### garrytan/gstack（144.4k · TypeScript）
- **核心主张**：*Ship agent-written code you can trust* —— review / QA / **destructive-command guard**。
- **目录**：`agents/`、`browser-skills/`、`build-check/`、`SKILL.md`（把方法论写成技能文件）。
- **抄什么**：**把"方法论"做成可加载的 skill 文件**，而不是塞进 system prompt。

### bytedance/deer-flow（86.5k · Python）
- **定位**：长周期 SuperAgent，sandbox + memory + 子代理协同。
- **目录**：`backend/`、`contracts/`、`extensions_config.example.json`、多语言 README（含 `README_zh.md`）。
- **抄什么**：**沙箱 + 长期记忆 + 任务编排**的三件套组合方式（对应本教程关卡 2/3/5）。

### langchain-ai/deepagents（32.0k · Python）
- **定位**："The batteries-included agent harness"。
- **目录**：`libs/code/deepagents_code`、`libs/acp/deepagents_acp`（ACP 协议）、`examples/*/subagents.yaml`、
  子代理自带 `AGENTS.md` + `skills/*/SKILL.md` + `agent.json`。
- **抄什么**：**子代理即独立人格包**（一份 yaml + 一套技能文件），以及 ACP 这种"agent 接入标准协议"的思路。

### openai/openai-agents-python（31.3k · Python）
- **源码入口**：`src/agents/` —— `_tool_invocation.py`（工具调用）、`handoffs/`（交接）、`guardrail/`、`tracing/`、`run.py`。
- **抄什么**：**guardrail（输入/输出侧拦截）+ handoff（agent 之间移交）+ tracing（可观测）** 三个工程化接口。

### headroomlabs-ai/headroom（82.2k · Python）★ 省 token 专项
- **做什么**：压缩工具输出、日志、文件、RAG chunk 再进上下文。
- **抄什么**：**在 harness 层做压缩**，而不是让模型自己"少读点"。

### affaan-m/ECC（323.9k · JS/TS）★ 概念最多
- **定位**：*the agent harness operating system* —— skills / instincts / memory / security / research-first。
- **目录**：`.claude/` `.codex/` `.cursor/` `.qwen/` `.opencode/` `.gemini/` 等**多家 IDE 的适配层**。
- **抄什么**：**同一套 harness 适配多宿主**的抽象方式（这正是"框架化 harness"的终局形态）。

---

## 3. 五子系统 × 项目 对照矩阵

`●` = 该项目有明确实现且可借鉴　`○` = 有但非重点　`—` = 未见对应机制

| 项目 | 指令 | 工具 | 环境 | 状态 | 反馈 | 边界/安全 |
|---|---|---|---|---|---|---|
| Claude Code | ● CLAUDE.md+skills | ● | ● | ● 四层记忆+五级压缩 | ● hooks/测试 | ● |
| Codex | ● AGENTS.md 分层 | ● apply_patch | ● sandbox/worktree | ● compact.rs | ● | ● |
| opencode | ● | ● | ● TUI/终端 | ● | ○ | ● |
| gstack | ● skills 文件 | ○ | ○ | ○ | ● review/QA | ● 破坏性命令守卫 |
| ECC | ● 多宿主适配 | ● | ○ | ● memory/instincts | ○ | ● security |
| deer-flow | ● | ● | ● sandbox | ● memory | ● | ● |
| deepagents | ● 子代理 AGENTS.md | ● | ● filesystem backend | ● | ● | ○ |
| openai-agents-python | ○ | ● | ○ | ● run state | ● tracing | ● guardrail |
| headroom | — | — | — | ● 压缩 | ○ | — |
| learn-claude-code | ● | ● | ● | ● | ● | ● |
| learn-harness-engineering | ● | ● | ● | ● | ● | ● |
| **本教程** | ● | ● | ● | ● | ● | ● |

**结论**：几乎所有成熟 harness 都在这五六个格子里做文章，差别只在于**哪一格做得更深**。
所以你学 harness 的正确姿势不是"读遍所有项目"，而是：

1. 用本教程把五个格子跑通（每个格子 20 行代码）；
2. 选**一个**高星项目精读它的 agent loop + compaction + 权限三处；
3. 把它的做法回填进你的 `harness.py`。

---

## 4. 推荐阅读路线（3 小时版）

| 时间 | 读什么 | 目标 |
|---|---|---|
| 0:00-0:20 | 本仓库 `harness.py` + README | 五子系统的心智模型 |
| 0:20-0:50 | `shareAI-lab/learn-claude-code` 的 `s01`~`s03` | 看同一个循环的另一种写法 |
| 0:50-1:20 | `walkinglabs/learn-harness-engineering` 的五子系统 + Claude Code 拆解 | 建立"体检表" |
| 1:20-1:50 | `openai/codex` 的 `codex-rs/core/src/{codex_thread.rs,compact.rs,agents_md.rs}` | 看生产级实现长什么样 |
| 1:50-2:20 | `openai/openai-agents-python` 的 `_tool_invocation.py` + `guardrail/` | 看工程化接口怎么切分 |
| 2:20-2:40 | `gstack` 的 `SKILL.md` + destructive-command guard | 看方法论如何工程化 |
| 2:40-3:00 | 回到本仓库，写一个你自己的工具 | 闭环 |

---

## 5. 一句话记忆

> **模型是发动机，harness 是车的其余部分。**
> 想造更快的车，就去研究传动（循环）、方向盘（工具）、刹车（权限）、仪表盘（反馈）、后备箱（状态）——
> 而不是换一个更大的发动机。


