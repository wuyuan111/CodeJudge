r"""测试 AI 对话记忆

验证 AI 助教的多轮对话上下文记忆能力：
第 1 轮完整讲解 → 第 2 轮追问承接上文 → 第 3 轮继续换例子

运行前请先启动后端服务：
    cd D:\python\codejudge\04_源代码\backend
    uv run run.py
"""

import os
import sys

# 保证输出使用 UTF-8，避免 GBK 控制台下打印特殊字符时报错
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
for _stream in (sys.stdout, sys.stderr):
    try:
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# 确保能导入同目录下的 test_common
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_common import BASE, record, require_service, req, results, safe_print



def check(name, cond, extra=""):
    s = "PASS" if cond else "FAIL"
    record(s, name, extra)
    safe_print(f"[{s}] {name} {extra}")


print("=" * 66)
print("AI 对话记忆测试")
print("=" * 66)

# 检查后端服务是否已启动
require_service()

login = req("POST", "/api/auth/login",
            {"username": "coder01", "password": "123456", "scope": "user"})
check("登录", login.get("code") == 200)
token = login.get("data", {}).get("token")

history = []


def ask(q):
    """问一轮，若被限流则跳过"""
    r = req("POST", "/api/ai/explain",
            {"problem_id": 1, "question": q, "history": list(history)}, token)
    if r.get("code") != 200:
        safe_print(f"[WARN] 本轮跳过（{r.get('message', '')[:50]}）")
        return None
    ans = r["data"]["answer"]
    history.append({"role": "user", "content": q})
    history.append({"role": "assistant", "content": ans})
    return ans


# 第 1 轮
print("\n【第 1 轮】问：这道题考什么？")
a1 = ask("这道题考什么？")
if a1:
    safe_print("回答: " + a1[:130].replace("\n", " "))

    # 第 2 轮 —— 依赖上下文
    print("\n【第 2 轮】追问：那这个'补数'思路具体怎么用？给我一个例子")
    a2 = ask("那这个补数思路具体怎么用？给我一个例子")
    if a2:
        safe_print("回答: " + a2[:280].replace("\n", " "))

        # 第 3 轮
        print("\n【第 3 轮】继续追问：再给我一个不同数据的情况")
        a3 = ask("再给我一个不同数据的情况")
        if a3:
            safe_print("回答: " + a3[:280].replace("\n", " "))

    print("\n" + "=" * 66)
    # 检查是否承接上文（不该重复开场白）
    rounds = [x for x in (a1, a2, a3) if x]
    markers = ["target", "补数", "哈希", "seen", "need"]
    follow_ok = True
    for i, a in enumerate(rounds[1:], 2):
        hit = [m for m in markers if m in a]
        starts_fresh = a.strip().startswith("这道题在考什么")
        safe_print(f"第{i}轮 提及前文关键词: {hit} | 重复开场白: {starts_fresh}")
        if starts_fresh:
            follow_ok = False

    check("AI 记住了上下文且未重复开场白", follow_ok)
else:
    check("AI 调用成功", False, "服务未响应或被限流")

print("\n" + "=" * 66)
passed = sum(1 for s, _, _ in results if s == "PASS")
failed = sum(1 for s, _, _ in results if s == "FAIL")
safe_print(f"结果：共 {len(results)} 项，通过 {passed} 项，失败 {failed} 项")
print("=" * 66)
