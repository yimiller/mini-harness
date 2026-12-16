#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mini-harness —— 用一个文件看懂 agent harness。

心法（贯穿全文）：
    Agent = 模型（大脑） + Harness（身体）
    Harness = 循环 + 工具 + 权限 + 状态 + 反馈

关卡（--level）：
    0  裸循环   : 只有模型，没有工具 -> 模型说完就停
    1  工具闭环 : 工具 schema + 分发器 -> 模型能动手，循环才成立
    2  权限     : 危险动作拦截 / 路径围栏 / 人工确认
    3  状态     : 上下文压缩 + 落盘审计日志
    4  反馈     : 写完代码自动校验，把校验结果喂回模型
    5  子代理   : 独立上下文干脏活，只把结论带回主上下文

离线试跑（不需要任何 API Key）：
    python harness.py --level 1 --mock --task "列出当前目录的文件"

真实模型（OpenAI 兼容接口，如 DashScope 兼容模式）：
    python harness.py --level 3 --base-url https://dashscope.aliyuncs.com/compatible-mode/v1
        --model qwen-plus --api-key sk-xxx --task "列出当前目录的文件"
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime

try:  # Windows 控制台默认 GBK，强制 UTF-8 免得中文报错
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(ROOT, ".harness")

SYSTEM_PROMPT = """你是一个运行在终端里的编程助手。
规则：
1. 需要读取文件、查看目录、执行命令时，必须调用工具，不要凭空猜测内容。
2. 一次可以并行调用多个互不依赖的工具。
3. 信息足够时直接给出最终答案，不要再调工具。
4. 回答用中文，简洁。
"""


# --------------------------------------------------------------------------
# 1) 模型适配层：harness 对模型的唯一要求就是 chat(messages, tools) -> 回复
# --------------------------------------------------------------------------
class MockLLM:
    """离线假模型：拼出"调用工具 -> 看到结果 -> 收尾"这三拍，
    让你不花一分钱、不联网也能看清 harness 的循环长什么样。"""

    def __init__(self, task=""):
        self.task = task or ""
        self.step = 0

    def _call(self, name, args):
        return {
            "id": "call_mock_%d" % self.step,
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
        }

    def chat(self, messages, tools):
        self.step += 1
        t = self.task.lower()
        if self.step == 1:
            if any(k in t for k in ("删除", "rm ", "删掉")):
                return {"content": "我先清理一下。",
                        "tool_calls": [self._call("run_cmd", {"cmd": "rm -rf /"})]}
            if any(k in t for k in ("写", "write", "创建", "hello")):
                return {"content": "我来创建文件。",
                        "tool_calls": [self._call("write_file",
                                                 {"path": "hello.py", "content": "print('hello')\n"})]}
            if any(k in t for k in ("列", "list", "目录", "文件")):
                cmd = "dir" if os.name == "nt" else "ls"
                return {"content": "我先看下目录。",
                        "tool_calls": [self._call("run_cmd", {"cmd": cmd})]}
            return {"content": "（mock 模型）我直接回答：没有问题需要调用工具，循环到此结束。",
                    "tool_calls": []}
        last = ""
        for m in reversed(messages):
            if m.get("role") == "tool":
                last = str(m.get("content", ""))[:400]
                break
        return {"content": "（mock 模型）已完成。工具返回摘要：%s" % last, "tool_calls": []}


class OpenAICompatLLM:
    """OpenAI 兼容接口：DashScope 兼容模式 / OpenAI / vLLM / Ollama 都能用。"""

    def __init__(self, base_url, model, api_key, timeout=120):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def chat(self, messages, tools):
        body = {"model": self.model, "messages": messages, "temperature": 0}
        if tools:
            body["tools"] = tools
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + self.api_key},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        msg = data["choices"][0]["message"]
        calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = {}
            calls.append({"id": tc.get("id", "call_x"), "type": "function",
                          "function": {"name": fn.get("name", ""),
                                       "arguments": json.dumps(args, ensure_ascii=False)}})
        return {"content": msg.get("content") or "", "tool_calls": calls}


# --------------------------------------------------------------------------
# 2) 工具层：schema 给模型看，dispatcher 给自己用
#    模型只能看到 JSON Schema，它不知道函数怎么实现——这是"接口"的关键
# --------------------------------------------------------------------------
def _fn(name, desc, props, required=None):
    return {"type": "function",
            "function": {"name": name, "description": desc,
                         "parameters": {"type": "object", "properties": props,
                                        "required": required or []}}}


TOOLS = [
    _fn("run_cmd", "在 shell 中执行一条命令，返回 stdout/stderr。",
        {"cmd": {"type": "string", "description": "要执行的命令"}}, ["cmd"]),
    _fn("read_file", "读取工作区内的文本文件。",
        {"path": {"type": "string", "description": "相对工作区的文件路径"}}, ["path"]),
    _fn("write_file", "写入工作区内的文本文件（覆盖）。",
        {"path": {"type": "string", "description": "相对工作区的文件路径"},
         "content": {"type": "string", "description": "文件内容"}}, ["path", "content"]),
    _fn("list_dir", "列出工作区内某个目录的内容。",
        {"path": {"type": "string", "description": "目录路径，默认为工作区根"}}, []),
]


def _safe_path(path, root):
    """路径围栏：任何越出工作区的路径都拒绝。"""
    p = os.path.normpath(os.path.join(root, path or "."))
    if not (p == root or p.startswith(root + os.sep)):
        raise PermissionError("路径越界（禁止访问工作区之外）：%s" % path)
    return p


def _decode(b):
    """Windows 控制台默认 GBK，这里按 utf-8 -> gbk -> replace 的顺序兜底。"""
    if not b:
        return ""
    if isinstance(b, str):
        return b
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def run_cmd(cmd, root, timeout=60):
    try:
        r = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, timeout=timeout)
        out = _decode(r.stdout) + _decode(r.stderr)
        return "[exit=%d]\n%s" % (r.returncode, out.strip()[:4000])
    except subprocess.TimeoutExpired:
        return "[timeout] 命令超过 %ds 被终止：%s" % (timeout, cmd)
    except Exception as e:
        return "[error] %s" % e


def read_file(path, root):
    p = _safe_path(path, root)
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        return f.read()[:20000]


def write_file(path, content, root):
    p = _safe_path(path, root)
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content or "")
    return "已写入 %s（%d 字符）" % (os.path.relpath(p, root), len(content or ""))


def list_dir(path, root):
    p = _safe_path(path, root)
    items = sorted(os.listdir(p))
    return "\n".join(items)[:8000] or "(空目录)"


DISPATCH = {"run_cmd": run_cmd, "read_file": read_file,
             "write_file": write_file, "list_dir": list_dir}


# --------------------------------------------------------------------------
# 3) 权限层：默认拒绝高危动作 + 需要人工确认
# --------------------------------------------------------------------------
DANGEROUS = [
    r"\brm\s+(-[a-zA-Z]*\s+)*-?[a-zA-Z]*[rf]",   # rm -rf
    r"\bdel\s+/[sf]",                              # Windows del /f
    r"\brmdir\s+/[sS]", r"\bformat\b", r"\bmkfs\b", r"\bdiskpart\b",
    r"\bshutdown\b", r"\breboot\b", r"\bdd\s+if=", r"\bchmod\s+777\b",
    r":\(\)\s*\{", r"\bcurl\b.*\|\s*(ba)?sh", r"\bwget\b.*\|\s*(ba)?sh",
    r"\bgit\s+push\b.*--force", r"\bhistory\s+-c\b",
]


def check_permission(tool_name, args, root, need_approval=False):
    """返回 (allowed: bool, reason: str)。权限层的三种手段：黑名单、路径围栏、人工确认。"""
    if tool_name == "run_cmd":
        cmd = str(args.get("cmd", ""))
        low = cmd.lower()
        for pat in DANGEROUS:
            if re.search(pat, low):
                return False, "命令命中高危规则 %s，已拦截：%s" % (pat, cmd)
        if need_approval:
            print("[approval] 需要人工确认的命令：%s" % cmd)
            ans = input("  执行吗？(y/N) ").strip().lower()
            if ans not in ("y", "yes"):
                return False, "用户拒绝了该命令。"
    if tool_name in ("read_file", "write_file", "list_dir"):
        try:
            _safe_path(args.get("path", ""), root)
        except PermissionError as e:
            return False, str(e)
    return True, ""


# --------------------------------------------------------------------------
# 4) 状态层：审计日志 + 上下文压缩
# --------------------------------------------------------------------------
def audit(record):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, "transcript.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                            **record}, ensure_ascii=False) + "\n")


def compact(messages, keep=8):
    """把老消息压成一条摘要，保留 system + 最近 keep 条。
    真实项目里这一步是"上下文工程"最值钱的部分（claude-code compaction / headroom 都在做）。"""
    if len(messages) <= keep + 1:
        return messages
    head = messages[0]
    old = messages[1:-keep]
    tail = messages[-keep:]
    lines = ["- %s: %s" % (m.get("role"), str(m.get("content"))[:120]) for m in old]
    summary = {"role": "system", "content": "【历史摘要】\n" + "\n".join(lines)}
    audit({"event": "compact", "old_messages": len(old)})
    return [head, summary] + tail


# --------------------------------------------------------------------------
# 5) 反馈层：写完就验，验完喂回
# --------------------------------------------------------------------------
def verify_file(path, root):
    p = _safe_path(path, root)
    if not os.path.exists(p):
        return "[verify] 文件不存在：%s" % path
    if p.endswith(".py"):
        r = subprocess.run([sys.executable, "-m", "py_compile", p],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0:
            return "[verify] OK %s 语法检查通过" % path
        return "[verify] FAIL %s 语法错误：\n%s" % (path, (r.stderr or "").strip()[:1500])
    return "[verify]（非 Python 文件，跳过语法检查）%s" % path


# --------------------------------------------------------------------------
# 6) 子代理层：level 5 才出现
#    独立上下文干脏活，只把"结论"带回主上下文——省 token，也防污染
# --------------------------------------------------------------------------
DELEGATE_TOOL = _fn("delegate_task",
                    "把一个子任务交给一个独立的子代理执行，它有自己的干净上下文，只返回结论。",
                    {"task": {"type": "string", "description": "交给子代理的子任务描述"}},
                    ["task"])


# --------------------------------------------------------------------------
# 7) 主循环：harness 的心脏
# --------------------------------------------------------------------------
def harness(level, task, llm, root, max_steps=12, need_approval=False, verbose=True):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]
    tools = list(TOOLS) if level >= 1 else []
    if level >= 5:
        tools.append(DELEGATE_TOOL)

    for step in range(1, max_steps + 1):
        audit({"event": "step", "step": step, "messages": len(messages)})
        resp = llm.chat(messages, tools)
        msg = {"role": "assistant", "content": resp["content"]}
        if resp["tool_calls"]:
            msg["tool_calls"] = resp["tool_calls"]
        messages.append(msg)
        if verbose:
            print("\n--- 第 %d 步 · 模型输出 ---\n%s" % (step, resp["content"]))

        # 没有工具调用 = 模型认为任务完成 = 循环结束
        if not resp["tool_calls"]:
            print("\n=== 最终回答 ===\n" + resp["content"])
            return messages

        for call in resp["tool_calls"]:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except Exception:
                args = {}
            allowed, reason = True, ""
            if level >= 2:
                allowed, reason = check_permission(name, args, root, need_approval)
            if allowed and name == "delegate_task":
                result = delegate(args.get("task", ""), llm, root, verbose)
            elif allowed:
                fn = DISPATCH.get(name)
                if fn is None:
                    result = "[error] 未知工具 %s" % name
                else:
                    result = fn(root=root, **args)
            else:
                result = "[denied] " + reason
                if verbose:
                    print("[tool] %s 被拒绝：%s" % (name, reason))
            if allowed and verbose:
                print("[tool] %s(%s) -> %s" % (name, json.dumps(args, ensure_ascii=False),
                                               str(result)[:300]))
            audit({"event": "tool", "name": name, "args": args, "allowed": allowed})
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "name": name, "content": str(result)})

            # 反馈层：写文件后自动校验，把结果作为下一条工具消息喂回模型
            if level >= 4 and name == "write_file":
                v = verify_file(args.get("path", ""), root)
                if verbose:
                    print(v)
                messages.append({"role": "tool", "tool_call_id": call["id"] + "_verify",
                                 "name": "verify", "content": v})

        if level >= 3:
            messages = compact(messages)
    print("\n[stop] 达到最大步数，循环被强制中止。")
    return messages


def delegate(sub_task, llm, root, verbose=False):
    """子代理：全新的消息列表 + 更低的关卡，结束后只取它的最终回答。"""
    if verbose:
        print("[delegate] 派生子任务：%s" % sub_task)
    sub_msgs = harness(level=1, task=sub_task, llm=llm, root=root,
                       max_steps=6, need_approval=False, verbose=verbose)
    for m in reversed(sub_msgs):
        if m.get("role") == "assistant" and not m.get("tool_calls"):
            return "[sub-agent 结论] " + str(m.get("content", ""))[:1500]
    return "[sub-agent] 未能给出结论"


def main():
    ap = argparse.ArgumentParser(description="mini-harness：最小 agent harness 教程")
    ap.add_argument("--level", type=int, default=1, help="关卡 0-5")
    ap.add_argument("--task", default="列出当前目录的文件", help="给模型的任务")
    ap.add_argument("--mock", action="store_true", help="使用离线假模型（不需要 API Key）")
    ap.add_argument("--base-url", default=os.environ.get(
        "HARNESS_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"))
    ap.add_argument("--model", default=os.environ.get("HARNESS_MODEL", "qwen-plus"))
    ap.add_argument("--api-key", default=os.environ.get("HARNESS_API_KEY", ""))
    ap.add_argument("--root", default=os.getcwd(), help="工作区根目录（所有工具都被限制在这里）")
    ap.add_argument("--max-steps", type=int, default=12)
    ap.add_argument("--approve", action="store_true", help="执行命令前需要人工确认")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    os.makedirs(root, exist_ok=True)
    if args.mock or not args.api_key:
        if not args.mock:
            print("[warn] 没给 --api-key，已自动退回 mock 模型（离线演示）。")
        llm = MockLLM(args.task)
    else:
        llm = OpenAICompatLLM(args.base_url, args.model, args.api_key)

    print("== mini-harness | level=%d | model=%s | root=%s ==" % (args.level, type(llm).__name__, root))
    harness(args.level, args.task, llm, root, max_steps=args.max_steps,
            need_approval=args.approve, verbose=not args.quiet)


if __name__ == "__main__":
    main()








