# mini-harness —— 最简 harness 新人教程

> 一句话：**Agent = 模型（大脑）+ Harness（身体）**。
> 模型负责"想"，harness 负责"看、动、记、安全"。这个仓库用 **1 个脚本、6 个关卡**，把 harness 的骨架讲透。

读完你应该能：
- 说清 harness 到底由哪几块组成，为什么"一个 while 循环 + 一个工具"就是 agent 的全部；
- 手写出一个能跑的工具调用闭环（不用任何框架）；
- 知道真实项目里（Claude Code / Codex / opencode / deepagents…）每块能力对应什么代码；
- 看懂高星 harness 项目的架构差异，并挑一个抄。

---

## 0. 目录

```
mini-harness/
├─ harness.py        # 唯一的核心脚本，--level 0..5 逐层加能力
├─ README.md         # 本教程
├─ COMPARISON.md     # 与 GitHub 高星 harness 项目的逐项对比
├─ BEST_PRACTICES.md # 最佳实践速查（12 条）
└─ .gitignore
```

零第三方依赖，Python 3.9+ 即可运行。

---

## 1. 5 分钟跑通（不需要 API Key）

```bash
git clone https://github.com/yimiller/mini-harness.git
cd mini-harness

# 关卡 0：只有模型，没有工具 —— 看清楚"没有闭环"的 agent 长什么样
python harness.py --level 0 --mock --task "你好"

# 关卡 1：加上工具，闭环成立
python harness.py --level 1 --mock --task "列出当前目录的文件"

# 关卡 2：加上权限，看模型被安全层拦截
python harness.py --level 2 --mock --task "删除所有文件"
```

`--mock` 用的是一个"离线假模型"（`MockLLM`），它按规则演出
「调用工具 → 看到结果 → 收尾」这三拍。**先看懂 harness 的骨架，再花钱调真模型。**

---

## 2. 一张图看懂 harness

```
        ┌──────────────────────── harness ────────────────────────┐
        │                                                        │
 用户 ──►│  instructions（system prompt / AGENTS.md / 技能）      │
        │            ↓                                           │
        │  messages（对话历史 + 工具结果）──► 模型 ──► tool_calls  │
        │            ▲                           │                │
        │            │        执行结果 ◄─────────┘                │
        │  tools（schema）→ dispatcher → environment（shell/文件） │
        │            ↓                                           │
        │  permissions（黑名单 / 路径围栏 / 人工确认）            │
        │            ↓                                           │
        │  feedback（校验、测试、日志）→ 回到 messages             │
        └────────────────────────────────────────────────────────┘
```

**循环只有三件事**：

```python
while True:
    resp = model.chat(messages, tools)          # 1. 模型看着历史和工具表，输出"想调什么"
    messages.append(assistant(resp))             # 2. 模型说的话进历史
    if not resp.tool_calls: break                # 3. 不调工具 = 干完了；调工具就执行后继续
    for call in resp.tool_calls:
        messages.append(tool_msg(execute(call))) #    执行结果也进历史 -> 下一轮模型能看到
```

这 6 行就是 harness 的心脏。**Claude Code、Codex、opencode、deepagents 剥掉外壳后，核心都是它。**

---

## 3. harness 的六大子系统

| 子系统 | 干什么 | 本教程对应 | 真实项目里的样子 |
|---|---|---|---|
| **指令** instructions | 告诉模型"你是谁、怎么做事" | `SYSTEM_PROMPT` | Claude Code 的 CLAUDE.md、Codex 的 AGENTS.md、ECC 的 skills |
| **工具** tools | 模型的"手脚"，schema + 执行器 | `TOOLS` / `DISPATCH` | OpenAI function calling、MCP 工具、Claude Code 的 Bash/Edit |
| **环境** environment | 事情真正发生的地方 | `run_cmd` / `read_file` / `--root` | 终端、沙箱容器、worktree 隔离 |
| **状态** state | 历史、摘要、审计、长期记忆 | `messages` / `compact()` / `audit()` | 四层记忆、compaction、transcript |
| **反馈** feedback | 让模型知道"做成没有" | `verify_file()` | 跑测试、lint、review agent |
| **边界** permissions | 不许做的事 | `check_permission()` | 危险命令拦截、人工确认、sandbox |

**新手最容易犯的错：以为 agent = 一串 prompt 技巧。**
agent 的能力几乎全部来自上表的后五行，也就是 harness；prompt 只占"指令"那一格。

---

## 4. 六关课程

每一关都是同一个 `harness.py`，只是多了一小块。用 `--level N` 切换：

### 关卡 0 · 裸循环（只有模型）
```bash
python harness.py --level 0 --mock --task "你好"
```
**看什么**：模型说完就结束，因为没有任何"下一步"可以走。
**要记住**：harness 的第一个职责是**把模型的意图变成一次动作**；没有工具，模型就只是个聊天机器人。

### 关卡 1 · 工具闭环（harness 成立）
```bash
python harness.py --level 1 --mock --task "列出当前目录的文件"
```
**加了什么**：`TOOLS`（JSON Schema，给模型看）+ `DISPATCH`（Python 函数，给机器执行）。
**看什么**：`[tool] run_cmd({"cmd": "dir"}) -> [exit=0]`，然后模型在**下一轮**才拿到结果。
**要记住**：模型**从不**直接执行任何东西，它只是"请求"；执行权 100% 在 harness 手里。

### 关卡 2 · 权限（安全边界）
```bash
python harness.py --level 2 --mock --task "删除所有文件"
```
**看什么**：模型请求 `rm -rf /`，harness 拦截并把 `[denied] ...` 当作工具结果喂回去，模型看到失败后自行改口。
**要记住**：被拒绝也要**返回结果**，而不是静默丢弃——模型需要知道"这条路走不通"。
安全三件套：黑名单正则、路径围栏（`_safe_path`）、人工确认（`--approve`）。

### 关卡 3 · 状态（上下文工程）
```bash
python harness.py --level 3 --mock --task "列出当前目录的文件"
```
**加了什么**：`compact()` 把老消息压成一条摘要；`audit()` 把每一步落盘到 `.harness/transcript.jsonl`。
**要记住**：上下文窗口是**预算**。真实项目里的 compaction 往往比 prompt 调优更影响效果
（参见 `walkinglabs/learn-harness-engineering` 的 Claude Code 拆解、`headroomlabs-ai/headroom`）。

### 关卡 4 · 反馈（闭环收口）
```bash
python harness.py --level 4 --mock --task "写一个 hello.py"
```
**加了什么**：写完文件自动 `py_compile` 校验，把结果作为一条工具消息喂回模型。
**要记住**：**没有反馈的 agent 只会自我感觉良好**。让 harness 去跑测试/lint，
模型才有资格说"做完了"。这是"能交付"和"看起来能"的分界线。

### 关卡 5 · 子代理（上下文隔离）
```bash
python harness.py --level 5 --mock --task "列出当前目录的文件"
```
**加了什么**：`delegate_task` 工具 → 子代理用**全新消息列表**干活，只把结论带回主上下文。
**要记住**：脏活（翻日志、大范围搜索）交给子代理，主上下文只留结论——省 token，也防上下文污染。
Claude Code 的 sub-agent、Codex 的 worktree 隔离、deepagents 的 subagent 机制，都是这一层。

---

## 5. 接入真实模型

`harness.py` 用的是 **OpenAI 兼容协议**，DashScope 兼容模式 / OpenAI / vLLM / Ollama 都能接：

```bash
export HARNESS_API_KEY=sk-xxxx                     # 或在 PowerShell: $env:HARNESS_API_KEY="sk-xxxx"
python harness.py --level 3 \
  --base-url https://dashscope.aliyuncs.com/compatible-mode/v1 \
  --model qwen-plus \
  --task "读一下 README.md 的前 20 行并总结"
```

Windows CMD 示例：

```bat
set HARNESS_API_KEY=sk-xxxx
python harness.py --level 3 --model qwen-plus --task "列出当前目录的文件"
```

**安全提醒**：API Key 只走环境变量，**不要写进代码、不要提交进 git**。本仓库的 `.gitignore` 已忽略 `.env` 与 `.harness/`。

---

## 6. 和 GitHub 高星项目怎么比？（快照：2026-12-17）

用 GitHub Search API 抓 `agent harness` / `coding agent` 相关仓库按 star 排序的前若干名，
每个项目对照本教程的六层：

| 项目 | Star | 语言 | 它的 harness 特色 | 对应本教程 |
|---|---|---|---|---|
| affaan-m/ECC | 323.9k | JS/TS | 把 harness 当"操作系统"做性能优化：skills / instincts / memory / 安全 | 关卡 2、3 |
| anomalyco/opencode | 233.6k | Rust | 终端编码 agent，TUI 优先、极快 | 关卡 1、2 |
| anthropics/claude-code | 159.5k | TypeScript | 四层记忆 + 五级 compaction + hooks + sub-agent 隔离 | 关卡 3、5 |
| garrytan/gstack | 144.4k | TypeScript | "agent 写的代码要能信"：review / QA / 破坏性命令守卫 | 关卡 2、4 |
| openai/codex | 138.8k | Rust | 仓库即真相、AGENTS.md 当目录页、worktree 隔离 | 关卡 3、5 |
| bytedance/deer-flow | 86.5k | Python | 长周期 SuperAgent：沙箱 + 记忆 + 子代理 | 关卡 2、3、5 |
| shareAI-lab/learn-claude-code | 81.8k | Python | "Bash 就够了"：从 0 到 1 的 nano harness，17 个小节 | 整体对照 |
| headroomlabs-ai/headroom | 82.2k | Python | 压缩工具输出/日志/文件，省 token | 关卡 3 |
| langchain-ai/deepagents | 32.0k | Python | "全家桶式" harness：规划 + 文件系统 + 子代理 | 关卡 3、5 |
| openai/openai-agents-python | 31.3k | Python | 轻量多 agent 框架，handoff / guardrail / tracing | 关卡 2、5 |
| walkinglabs/learn-harness-engineering | 27.2k | TypeScript | 五子系统框架 + Claude Code/Codex/Pi/DeepSeek 逆向拆解 | 整体对照 |

逐项分析（每个项目"最值得抄的一点"、五个子系统的实现位置）见 **[COMPARISON.md](COMPARISON.md)**。

**给你的选型建议**：
- 只想**搞懂原理** → `shareAI-lab/learn-claude-code`（最贴近本教程）
- 想学**工程化/最佳实践** → `walkinglabs/learn-harness-engineering` + `garrytan/gstack`
- 想学**上下文与记忆** → `headroom`、Claude Code 的 compaction 拆解
- 想学**规模化多 agent** → `bytedance/deer-flow`、`langchain-ai/deepagents`、`openai/openai-agents-python`

---

## 7. 最佳实践（速查版，完整 12 条见 [BEST_PRACTICES.md](BEST_PRACTICES.md)）

1. **模型只提议，harness 才执行**——执行权永远在确定性代码里。
2. **工具少而清晰**——工具数量超过 ~15 个，模型选择准确率会明显下降。
3. **工具描述写给模型看**——description 就是 prompt，别写"调用此函数"。
4. **失败也要返回内容**——把错误当工具结果回传，模型才能自我修正。
5. **权限默认拒绝**——黑名单 + 路径围栏 + 必要时人工确认，三层一起上。
6. **上下文是预算**——超过窗口就压缩，压缩时保留"结论"而不是"流水账"。
7. **每一步可审计**——落盘 transcript，出了问题能复盘。
8. **给模型可验证的信号**——测试/lint/校验跑完再让它说"完成"。
9. **脏活交给子代理**——独立上下文，只回结论。
10. **给模型 max_steps 上限**——防止死循环烧钱。
11. **工具输出要截断**——一次几千行日志会挤爆上下文。
12. **prompt 别堆技巧**——90% 的效果来自 harness 的工程细节，而不是咒语。

---

## 8. 新手最常踩的 5 个坑

| 坑 | 症状 | 解法 |
|---|---|---|
| 把 agent 当 prompt 工程 | 换个模型就崩 | 先补 harness（工具/权限/反馈），再调 prompt |
| 工具太多 | 模型乱调、不调、连环调 | 收敛到 5-8 个高频工具，其余走子代理或 MCP |
| 工具结果直接塞满上下文 | 几十轮后模型开始失忆 | 截断 + 摘要 + 只把相关片段给模型 |
| 没有反馈闭环 | 模型说"已修复"，实际没跑通 | harness 里强制跑校验，失败就回喂 |
| 权限靠 prompt 约束 | 模型偶尔越界就出事 | 权限必须在代码层（工具调用前拦截），不能靠说教 |

---

## 9. 7 天练习路线

- **Day 1**：跑通关卡 0-2；手抄一遍 `harness()` 主循环，闭眼讲出流程。
- **Day 2**：加一个自己的工具（比如 `grep_code`），改 schema + dispatcher。
- **Day 3**：把权限规则改成"白名单"（只允许 `ls/cat/grep/python` 等），对比效果。
- **Day 4**：把 `compact()` 换成真摘要（调用模型总结），观察长任务表现变化。
- **Day 5**：实现"任务清单"状态（todo 文件），让模型自己维护进度。
- **Day 6**：实现子代理 + 并行调用两个子代理，比较 token 消耗。
- **Day 7**：通读 [COMPARISON.md](COMPARISON.md)，挑一个高星项目读它的 harness 源码，画出你的对照图。

---

## 10. 参考

- `shareAI-lab/learn-claude-code` — "Bash is all you need"，nano harness 教程
- `walkinglabs/learn-harness-engineering` — 指令/工具/环境/状态/反馈 五子系统框架
- `anthropics/claude-code`、`openai/codex`、`anomalyco/opencode` — 生产级 harness 参考
- `langchain-ai/deepagents`、`openai/openai-agents-python` — 框架化 harness 参考
- `headroomlabs-ai/headroom` — 上下文压缩

> 本仓库的星标对比数据取自 GitHub Search API，快照时间 2026-12-17，星数会变，看 [COMPARISON.md](COMPARISON.md) 里的取数方法。




