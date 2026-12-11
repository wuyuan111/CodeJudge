"""AI 智能导入：题目图片/文本 → 结构化题目 + 题解 + 测试用例

功能：
1. 上传题目截图，AI 识别并提取题目信息
2. AI 自动判断适合的编程语言
3. AI 自动生成测试用例
4. AI 自动撰写题解（思路 / 解题过程 / 关键代码 / 复杂度分析 / 注意事项）
5. 返回可直接填充后台表单的结构化数据
"""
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

import base64
import json
import logging
import re

from openai import OpenAI

from .config import AI_API_KEY, AI_BASE_URL, AI_MODEL

logger = logging.getLogger(__name__)

client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL) if AI_API_KEY else None

# 支持的图片类型
ALLOWED_IMAGE_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
}
MAX_IMAGE_SIZE = 5 * 1024 * 1024   # 5MB


# ============================================================
# 提示词
# ============================================================
_IMPORT_SPEC = """请严格按下面的 JSON 格式输出（不要输出任何解释文字，不要用 markdown 代码块包裹）：

{
  "title": "题目标题（简洁，不含题号）",
  "content": "题目描述的 Markdown，包含题目要求、数据范围、说明等",
  "inputFormat": "输入格式说明",
  "outputFormat": "输出格式说明",
  "sampleInput": "样例输入（多行用 \\n）",
  "sampleOutput": "样例输出（多行用 \\n）",
  "hint": "给学生的提示或思路引导（1-2 句）",
  "difficulty": "难度，只能是 简单 / 中等 / 困难 之一",
  "tags": ["标签1", "标签2"],
  "language": "最适合的编程语言，只能是 python / c / cpp / java 之一",
  "codeTemplate": "该语言的代码模板，包含必要的头文件/导入和一个 solve 函数骨架，函数体留 TODO 注释",
  "testcases": [
    {"input": "测试输入（多行用 \\n）", "expected": "期望输出（多行用 \\n）", "isSample": 1 或 0}
  ],
  "solutionTitle": "题解标题（体现题目名 + 核心思路）",
  "solutionContent": "题解正文（Markdown 字符串）",
  "solutionCode": "完整可运行的参考代码",
  "solutionLanguage": "与 language 字段一致"
}

题解正文 solutionContent 必须使用 Markdown，并包含以下五个小节（顺序固定，标题用 ## ）：

## 思路
说明这道题在考什么、核心解法是什么。要有推导过程，不能只给结论。

## 解题过程
用题目的样例数据逐步走一遍，说明每一步变量和状态的变化。

## 关键代码
给出 3-8 行核心代码片段即可，不要贴完整代码。

## 复杂度分析
明确写出时间复杂度与空间复杂度，并说明为什么。

## 注意事项
说明本题的边界情况与容易踩的坑。"""

_IMPORT_RULES = """要求：
1. testcases 至少 2 个，其中第一个 isSample 设为 1，其余为 0
2. 测试用例的输入输出必须与题目描述严格一致，且必须真实可运行
3. language 判断依据：C/C++ 类题目选 c 或 cpp，Java 专属特性选 java，其余选 python
4. tags 使用中文算法标签，如 数组 / 哈希表 / 动态规划 / 字符串 / 数学 / 排序 / 递归 / 二分 / 贪心 / 图论
5. solutionCode 必须是完整可运行的程序，输出与样例一致，语言与 language 一致
   （Python 用 input()/print()；C 用 #include <stdio.h> 与 scanf/printf；
     C++ 用 #include <bits/stdc++.h>、using namespace std; 与 cin/cout）
6. 题解正文不少于 600 字，要讲透原理
7. 如果图片中有多个题目，只提取第一个"""

IMPORT_PROMPT = (
    "你是编程刷题平台的题目录入助手。用户会提供一道编程题的图片或文字描述，"
    "请把它整理成结构化的题目数据，并同时撰写一篇配套的题解。\n\n"
    + _IMPORT_SPEC + "\n\n" + _IMPORT_RULES
)

TEXT_IMPORT_PROMPT = (
    "你是编程刷题平台的题目录入助手。用户会提供一道编程题的文字描述，"
    "请把它整理成结构化的题目数据，并同时撰写一篇配套的题解。\n\n"
    + _IMPORT_SPEC + "\n\n" + _IMPORT_RULES
)


# ============================================================
# 调用
# ============================================================
def _call(messages: list, max_tokens: int = 4000) -> str:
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


def _parse_json(text: str) -> dict:
    """从模型输出中提取 JSON"""
    text = text.strip()

    # 去掉 markdown 代码块
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    # 直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 提取第一个 { ... } 块
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as e:
            raise ValueError(f"AI 返回的 JSON 解析失败：{e}")

    raise ValueError("AI 未返回有效 JSON")


# ============================================================
# 主函数
# ============================================================
def import_from_image(image_bytes: bytes, image_type: str = "image/png") -> dict:
    """从图片提取题目与题解"""
    if client is None:
        raise RuntimeError("未配置 MOONSHOT_API_KEY")

    if image_type not in ALLOWED_IMAGE_TYPES:
        raise ValueError(f"不支持的图片格式：{image_type}")
    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise ValueError("图片太大，请上传 5MB 以内的图片")

    b64 = base64.b64encode(image_bytes).decode()
    mime = image_type if image_type in ("image/png", "image/jpeg", "image/webp", "image/gif") else "image/jpeg"

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": IMPORT_PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
            ],
        }
    ]

    raw = _call(messages)
    data = _parse_json(raw)
    return _normalize(data, raw)


def import_from_text(text: str) -> dict:
    """从纯文本提取题目与题解"""
    if client is None:
        raise RuntimeError("未配置 MOONSHOT_API_KEY")
    if not text.strip():
        raise ValueError("题目内容不能为空")

    messages = [
        {"role": "system", "content": "你是编程题目录入助手，会同时产出题目与题解。"},
        {"role": "user", "content": TEXT_IMPORT_PROMPT + "\n\n题目内容：\n" + text},
    ]

    raw = _call(messages)
    data = _parse_json(raw)
    return _normalize(data, raw)


# ============================================================
# 规范化
# ============================================================
DIFFICULTY_MAP = {
    "简单": "简单", "容易": "简单", "easy": "简单", "简单题": "简单",
    "中等": "中等", "中等题": "中等", "medium": "中等", "普通": "中等",
    "困难": "困难", "难": "困难", "hard": "困难", "困难题": "困难",
}

LANG_MAP = {
    "python": "python", "py": "python", "python3": "python",
    "c": "c", "c语言": "c",
    "cpp": "cpp", "c++": "cpp", "cplusplus": "cpp", "cplusplus11": "cpp",
    "java": "java",
}


def _normalize(data: dict, raw: str = "") -> dict:
    """把 AI 返回的数据整理成后台表单可直接使用的结构"""

    # 难度
    diff_raw = str(data.get("difficulty", "简单")).strip()
    diff = DIFFICULTY_MAP.get(diff_raw.lower(), DIFFICULTY_MAP.get(diff_raw, "简单"))

    # 语言
    lang_raw = str(data.get("language", "python")).strip().lower()
    lang = LANG_MAP.get(lang_raw, "python")

    # 标签
    tags = data.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.replace("，", ",").split(",") if t.strip()]
    tags = [str(t).strip() for t in tags if str(t).strip()][:5]

    # 测试用例
    raw_cases = data.get("testcases") or data.get("testCases") or []
    cases = []
    for i, tc in enumerate(raw_cases):
        if not isinstance(tc, dict):
            continue
        inp = str(tc.get("input", tc.get("inputData", ""))).strip()
        exp = str(tc.get("expected", tc.get("output", ""))).strip()
        if not inp and not exp:
            continue
        try:
            is_sample = int(tc.get("isSample", 1 if i == 0 else 0))
        except (TypeError, ValueError):
            is_sample = 1 if i == 0 else 0
        cases.append({
            "inputData": inp,
            "expected": exp,
            "isSample": is_sample,
            "sortOrder": i,
        })

    # ---- 题解 ----
    sol_title = str(data.get("solutionTitle", "")).strip()
    sol_content = str(data.get("solutionContent", "")).strip()
    sol_code = str(data.get("solutionCode", "")).strip()
    sol_lang = LANG_MAP.get(str(data.get("solutionLanguage", lang)).strip().lower(), lang)

    # 题解标题缺省时用题目名兜底
    if not sol_title:
        title = str(data.get("title", "")).strip()
        sol_title = f"{title} · 解题思路与参考实现" if title else "解题思路与参考实现"

    # 题解正文缺省时给一个最小骨架，避免出现空白题解
    if not sol_content:
        sol_content = (
            "## 思路\n\n待补充。\n\n"
            "## 解题过程\n\n待补充。\n\n"
            "## 关键代码\n\n待补充。\n\n"
            "## 复杂度分析\n\n待补充。\n\n"
            "## 注意事项\n\n待补充。"
        )

    # 题解参考代码缺省时回落到代码模板
    if not sol_code:
        sol_code = str(data.get("codeTemplate", "")).strip()

    return {
        # 题目字段
        "title": str(data.get("title", "")).strip(),
        "content": str(data.get("content", "")).strip(),
        "inputFormat": str(data.get("inputFormat", data.get("input", ""))).strip(),
        "outputFormat": str(data.get("outputFormat", data.get("output", ""))).strip(),
        "sampleInput": str(data.get("sampleInput", "")).strip(),
        "sampleOutput": str(data.get("sampleOutput", "")).strip(),
        "hint": str(data.get("hint", "")).strip(),
        "difficulty": diff,
        "tags": ",".join(tags),
        "language": lang,
        "codeTemplate": str(data.get("codeTemplate", "")).strip(),
        "timeLimit": int(data.get("timeLimit", 3000) or 3000),
        "memoryLimit": int(data.get("memoryLimit", 256) or 256),
        "testcases": cases,
        # 题解字段
        "solutionTitle": sol_title,
        "solutionContent": sol_content,
        "solutionCode": sol_code,
        "solutionLanguage": sol_lang,
        # 标记：本次导入是否包含题解
        "hasSolution": bool(sol_content and len(sol_content) > 50),
    }

