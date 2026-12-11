r"""测试脚本统一入口说明

运行前请先启动后端服务：
    cd D:\python\codejudge\04_源代码\backend
    uv run run.py

运行测试：
    uv run python tests\test_admin_add.py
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

from test_common import BASE, check_service, record, req, require_service, results, safe_print


def check(name, cond, extra=""):
    s = "PASS" if cond else "FAIL"
    record(s, name, extra)
    safe_print(f"[{s}] {name} {extra}")


# 检查后端服务是否已启动
require_service()

print("=" * 66)
print("管理员新增题目流程测试")
print("=" * 66)

# 登录
r = req("POST", "/api/auth/login", {"username": "admin", "password": "admin123", "scope": "admin"})
check("管理员登录", r.get("code") == 200)
token = r["data"]["token"]

# 新增题目
new_problem = {
    "title": "【演示题】字符串反转",
    "language": "python",
    "difficulty": "简单",
    "content": "## 题目描述\n\n给定一个字符串 `s`，返回反转后的字符串。\n\n**示例**：\n- 输入 `hello`，输出 `olleh`",
    "inputFormat": "一个字符串（不含空格）",
    "outputFormat": "反转后的字符串",
    "sampleInput": "hello",
    "sampleOutput": "olleh",
    "hint": "可以用切片 s[::-1]",
    "tags": "字符串,演示",
    "timeLimit": 3000,
    "memoryLimit": 256,
    "codeTemplate": "# 在这里写代码\ns = input().strip()\nprint(s[::-1])",
    "status": 1,
}
r = req("POST", "/api/admin/problems", new_problem, token)
check("新增题目", r.get("code") == 200, r.get("message", ""))
pid = r["data"]["id"] if r.get("data") else None
print(f"       新题目 ID = {pid}")

# 添加测试用例
cases = [
    {"inputData": "hello", "expected": "olleh", "isSample": 1, "sortOrder": 0},
    {"inputData": "Python", "expected": "nohtyP", "isSample": 0, "sortOrder": 1},
    {"inputData": "abc", "expected": "cba", "isSample": 0, "sortOrder": 2},
]
for c in cases:
    rr = req("POST", f"/api/admin/problems/{pid}/testcases", c, token)
    check(f"添加测试用例 ({c['inputData'][:10]})", rr.get("code") == 200)

r = req("GET", f"/api/admin/problems/{pid}/testcases", token=token)
check("查询测试用例", r.get("code") == 200 and len(r.get("data", [])) == 3, f"{len(r.get('data', []))} 个")

# 前台可见
r = req("GET", f"/api/problems/{pid}")
check("前台能查到新题", r.get("code") == 200 and r["data"]["title"] == new_problem["title"])
check("新题含模板", "print(s[::-1])" in (r["data"].get("codeTemplate") or ""))

# 用新题判题
code = "s = input().strip()\nprint(s[::-1])\n"
r = req("POST", "/api/submit", {"code": code, "problem_id": pid, "language": "python"}, token)
check("新题判题 AC", r.get("data", {}).get("status") == "AC",
      f"{r.get('data', {}).get('passCount')}/{r.get('data', {}).get('totalCount')}")

# 错误答案
r = req("POST", "/api/submit", {"code": "print('x')\n", "problem_id": pid, "language": "python"}, token)
check("新题判题 WA", r.get("data", {}).get("status") == "WA")

# 修改题目
r = req("PUT", f"/api/admin/problems/{pid}", {**new_problem, "title": "【演示题】字符串反转(改)", "difficulty": "中等"}, token)
check("修改题目", r.get("code") == 200 and r["data"]["title"].endswith("(改)"))

r = req("GET", f"/api/problems/{pid}")
check("修改已生效", r["data"]["difficulty"] == "中等")

# 删除测试用例
tcs = req("GET", f"/api/admin/problems/{pid}/testcases", token=token).get("data", [])
if tcs:
    r = req("DELETE", f"/api/admin/testcases/{tcs[0]['id']}", token=token)
    check("删除测试用例", r.get("code") == 200)
r = req("GET", f"/api/admin/problems/{pid}/testcases", token=token)
check("用例数减一", len(r.get("data", [])) == 2)

# 排行榜不含管理员
r = req("GET", "/api/leaderboard?limit=20")
roles = [u.get("role") for u in r.get("data", [])]
check("排行榜不含管理员", "admin" not in roles, f"{len(r.get('data', []))} 人")

# 删除题目（清理演示痕迹）
r = req("DELETE", f"/api/admin/problems/{pid}", token=token)
check("删除题目", r.get("code") == 200)

r = req("GET", f"/api/problems/{pid}")
check("删除后前台404", r.get("code") == 404)

print("\n" + "=" * 66)
passed = sum(1 for s, _, _ in results if s == "PASS")
failed = sum(1 for s, _, _ in results if s == "FAIL")
print(f"结果：共 {len(results)} 项，通过 {passed} 项，失败 {failed} 项")
print("=" * 66)
for s, n, e in results:
    if s == "FAIL":
        print(f"  ✗ {n} {e}")
