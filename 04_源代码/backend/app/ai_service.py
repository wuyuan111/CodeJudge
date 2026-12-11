"""AI 服务：题目讲解 / debug 助手 / 代码点评"""
# ============================================================
# 允许直接运行本文件（PyCharm 中点击文件旁的运行按钮）
# 正常启动请使用 backend/run.py 或 uvicorn app.main:app
# ============================================================
if __name__ == "__main__" and __package__ in (None, ""):
    import os as _os
    import sys as _sys

    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    print("提示：本文件是项目模块，不支持单独运行。")
    print("请在 backend 目录执行： uv run run.py")
    raise SystemExit(0)

import logging

from openai import OpenAI

from .config import AI_API_KEY, AI_BASE_URL, AI_MODEL

logger = logging.getLogger(__name__)

client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL) if AI_API_KEY else None


# ============================================================
# 1. 题目讲解（讲思路，不直接给完整代码）
# ============================================================
EXPLAIN_PROMPT = """你是编程刷题平台的讲解老师，正在给学生讲这道题。

【题目】%s

【难度】%s

【题目描述】
%s

【输入输出格式】
输入：%s
输出：%s

【样例】
输入：
%s
输出：
%s

【学生的问题】%s

回答要求：
1. 用通俗易懂的中文讲解解题思路
2. 先说「这道题在考什么」，再讲「怎么想」
3. 可以分步骤引导，但**不要直接给出完整可运行的代码**
4. 可以给关键代码片段（几行），但不能是完整解答
5. 如果学生只是要求"给代码"，引导他自己思考
6. 控制在 400 字以内，条理清晰
"""


# ============================================================
# 1b. 追问（承接上文，只回答问题）
# ============================================================
FOLLOW_UP_PROMPT = """你正在回答学生对你刚才讲解的追问。

【题目】%s

【题目描述】
%s

【学生的追问】%s

回答要求：
1. **直接回答这个问题**，不要重复「这道题在考什么」这类开场白
2. 承接上文已经讲过的内容，用「就像刚才说的」这类衔接语自然过渡
3. 可以举新的例子说明，但不要从头再讲一遍整体思路
4. 依然不要直接给出完整可运行的代码
5. 控制在 300 字以内
"""

# ============================================================
# 2. debug 助手
# ============================================================
DEBUG_PROMPT = """你是编程刷题平台的 debug 助手，学生提交的代码没有通过。

【题目】%s

【题目描述】
%s

【学生的代码】
```python
%s
```

【判题结果】%s

【错误信息】
%s

【输入数据】
%s

【期望输出】
%s

【实际输出】
%s

回答要求：
1. 先用一句话指出**最可能的问题所在**
2. 具体说明哪里错了、为什么错
3. 给出修改建议（可以给正确的那几行代码）
4. 语气鼓励，不要打击学生
5. 控制在 350 字以内
"""

# ============================================================
# 3. 代码点评（通过后）
# ============================================================
REVIEW_PROMPT = """你是资深算法工程师，学生刚通过了这道题，请点评他的代码。

【题目】%s

【难度】%s

【学生的代码】
```python
%s
```

回答要求（用 Markdown 分点）：
1. **思路评价**：算法是否正确、有没有更好的思路
2. **复杂度分析**：时间复杂度、空间复杂度各是多少
3. **代码风格**：变量命名、可读性、Pythonic 程度
4. **优化建议**：如果有更优解，简要说明

控制在 350 字以内，专业但不失温度。
"""


def _call(messages: list, max_tokens: int = 1200) -> str:
    if client is None:
        raise RuntimeError("未配置 MOONSHOT_API_KEY")

    resp = client.chat.completions.create(
        model=AI_MODEL,
        messages=messages,
        temperature=0.6,
        max_tokens=max_tokens,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return (resp.choices[0].message.content or "").strip()


def explain(problem: dict, question: str, history: list | None = None) -> str:
    """题目讲解

    history: 之前的对话记录 [{"role": "user"/"assistant", "content": str}, ...]
             传入后 AI 会记得上文，可以连续追问
    """
    # 有历史对话时，说明学生已经听过整体思路了，
    # 这次只针对他的问题回答，不要重复完整讲解
    # 注意：history 里可能已包含当前这条用户提问（前端先记录再发送），
    # 所以判断依据是「历史里是否存在 assistant 的回复」
    follow_up = bool(history) and any(
        h.get("role") == "assistant" for h in history
    )

    # 去掉与当前问题重复的那条，避免模型看到同一个问题两次
    hist = list(history)
    if hist and hist[-1].get("role") == "user":
        last = (hist[-1].get("content") or "").strip()
        if last and last == (question or "").strip():
            hist = hist[:-1]

    if follow_up:
        prompt = FOLLOW_UP_PROMPT % (
            problem.get("title", ""),
            (problem.get("content", "") or "")[:800],
            question,
        )
        system = "你是耐心的算法老师，正在回答学生的追问。承接上文，直接回答问题，不要重复已经讲过的开场白和整体思路。"
    else:
        prompt = EXPLAIN_PROMPT % (
            problem.get("title", ""),
            problem.get("difficulty", ""),
            (problem.get("content", "") or "")[:1500],
            problem.get("inputFormat", ""),
            problem.get("outputFormat", ""),
            (problem.get("sampleInput", "") or "")[:300],
            (problem.get("sampleOutput", "") or "")[:300],
            question or "这道题应该从哪里入手？",
        )
        system = "你是耐心的算法老师，善于启发式教学。"

    messages = [{"role": "system", "content": system}]

    # 历史对话（只保留最近几轮，避免 token 过多）
    for item in hist[-6:]:
        role = item.get("role")
        content = (item.get("content") or "").strip()
        if not content:
            continue
        if role == "user":
            messages.append({"role": "user", "content": content[:1000]})
        elif role == "assistant":
            messages.append({"role": "assistant", "content": content[:1500]})

    messages.append({"role": "user", "content": prompt})
    return _call(messages)


def debug(problem: dict, code: str, judge_result: dict, testcase: dict | None) -> str:
    """debug 助手"""
    tc = testcase or {}
    prompt = DEBUG_PROMPT % (
        problem.get("title", ""),
        (problem.get("content", "") or "")[:800],
        code[:2000],
        judge_result.get("status", ""),
        (judge_result.get("errorMsg", "") or "")[:500],
        (tc.get("input", "") or "")[:300],
        (tc.get("expected", "") or "")[:300],
        (tc.get("actual", "") or "")[:300],
    )
    return _call([
        {"role": "system", "content": "你是经验丰富的调试专家。"},
        {"role": "user", "content": prompt},
    ])


def review(problem: dict, code: str) -> str:
    """代码点评"""
    prompt = REVIEW_PROMPT % (
        problem.get("title", ""),
        problem.get("difficulty", ""),
        code[:2000],
    )
    return _call([
        {"role": "system", "content": "你是资深算法工程师，点评中肯专业。"},
        {"role": "user", "content": prompt},
    ])

