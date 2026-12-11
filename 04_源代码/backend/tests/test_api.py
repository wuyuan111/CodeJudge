r"""测试脚本统一入口说明

运行前请先启动后端服务：
    cd D:\python\codejudge\04_源代码\backend
    uv run run.py

运行测试：
    uv run python tests\test_api.py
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
import random
import urllib.error
import urllib.request

from test_common import BASE, check_service, record, req, require_service, results, safe_print


def check(name, cond, extra=""):
    s = "PASS" if cond else "FAIL"
    record(s, name, extra)
    safe_print(f"[{s}] {name} {extra}")


print("=" * 70)
print("CodeJudge 接口测试")
print("=" * 70)

# ---------- 1. 系统 ----------
print("\n【1】系统")
r = req("GET", "/api/health")
check("健康检查", r.get("code") == 200)

# ---------- 2. 认证 ----------
print("\n【2】用户认证")
uname = f"test{random.randint(10000, 99999)}"
r = req("POST", "/api/auth/register", {"username": uname, "password": "123456", "nickname": "测试"})
check("注册", r.get("code") == 200)
token = r["data"]["token"]

r = req("POST", "/api/auth/login", {"username": "coder01", "password": "123456", "scope": "user"})
check("登录（预置账号）", r.get("code") == 200)
coder_token = r["data"]["token"]

r = req("GET", "/api/auth/me", token=token)
check("当前用户", r.get("code") == 200)

# ---------- 3. 题库 ----------
print("\n【3】题库")
r = req("GET", "/api/problems")
check("题目列表", r.get("code") == 200 and r["data"]["total"] >= 12, f"{r.get('data', {}).get('total', 0)} 题")

r = req("GET", "/api/problems?difficulty=" + urllib.parse.quote("简单"))
check("难度筛选", r.get("code") == 200, f"{r.get('data', {}).get('total', 0)} 道简单题")

r = req("GET", "/api/problems?keyword=" + urllib.parse.quote("斐波那契"))
check("关键词搜索", r.get("code") == 200 and r["data"]["total"] >= 1)

r = req("GET", "/api/problems?tag=" + urllib.parse.quote("动态规划"))
check("标签筛选", r.get("code") == 200)

r = req("GET", "/api/problems/1", token=token)
check("题目详情", r.get("code") == 200 and r["data"]["title"] == "两数之和")
check("详情含样例", len(r.get("data", {}).get("sampleCases", [])) >= 1)

r = req("GET", "/api/tags")
check("标签列表", r.get("code") == 200 and len(r.get("data", [])) >= 8)

# ---------- 4. 判题（核心） ----------
print("\n【4】判题引擎")

# 4.1 正确答案 - 两数之和
correct_code = """nums = list(map(int, input().split()))
target = int(input())
seen = {}
for i, n in enumerate(nums):
    need = target - n
    if need in seen:
        print(seen[need], i)
        break
    seen[n] = i
"""
r = req("POST", "/api/submit", {"code": correct_code, "problem_id": 1}, token=token, retry=2)
check("AC 正确解答", r.get("code") == 200 and r["data"]["status"] == "AC",
      f"通过 {r.get('data', {}).get('passCount')}/{r.get('data', {}).get('totalCount')}")
ac_sub_id = r.get("data", {}).get("submissionId")

# 4.2 错误答案
wrong_code = """nums = list(map(int, input().split()))
target = int(input())
print(0, 0)
"""
r = req("POST", "/api/submit", {"code": wrong_code, "problem_id": 1}, token=token, retry=2)
check("WA 错误解答", r["data"]["status"] == "WA", f"通过 {r['data']['passCount']}/{r['data']['totalCount']}")
wa_sub_id = r["data"]["submissionId"]

# 4.3 超时
tle_code = """while True:
    pass
"""
r = req("POST", "/api/submit", {"code": tle_code, "problem_id": 1}, token=token, retry=2)
check("TLE 超时检测", r["data"]["status"] == "TLE", r["data"]["errorMsg"][:40])

# 4.4 运行时错误
re_code = """print(1/0)
"""
r = req("POST", "/api/submit", {"code": re_code, "problem_id": 1}, token=token, retry=2)
check("RE 运行时错误", r["data"]["status"] == "RE", r["data"]["errorMsg"][:40])

# 4.5 危险代码拦截
danger_code = """import os
os.system('echo hacked')
"""
r = req("POST", "/api/submit", {"code": danger_code, "problem_id": 1}, token=token, retry=2)
check("CE 危险代码拦截", r["data"]["status"] == "CE", r["data"]["errorMsg"][:40])

# 4.6 文件操作拦截
danger2 = """f = open('/etc/passwd')
print(f.read())
"""
r = req("POST", "/api/submit", {"code": danger2, "problem_id": 1}, token=token, retry=2)
check("CE 文件操作拦截", r["data"]["status"] == "CE", r["data"]["errorMsg"][:40])

# 4.7 样例运行
r = req("POST", "/api/run", {"code": correct_code, "problem_id": 1}, token=token, retry=2)
check("样例运行", r.get("code") == 200 and r["data"]["status"] == "AC")

# ---------- 5. 提交记录 ----------
print("\n【5】提交记录")
r = req("GET", "/api/submissions", token=token)
check("我的提交", r.get("code") == 200 and r["data"]["total"] >= 5, f"{r.get('data', {}).get('total', 0)} 条")

if ac_sub_id:
    r = req("GET", f"/api/submissions/{ac_sub_id}", token=token)
    check("提交详情", r.get("code") == 200 and r["data"]["status"] == "AC")

# ---------- 6. 排行榜 ----------
print("\n【6】排行榜")
r = req("GET", "/api/leaderboard")
check("排行榜", r.get("code") == 200 and len(r.get("data", [])) >= 3, f"{len(r.get('data', []))} 人")
if r.get("data"):
    print(f"  第一名: {r['data'][0]['nickname']} (AC {r['data'][0]['solvedCount']} 题)")

# ---------- 7. 题解 ----------
print("\n【7】题解（博客式）")
r = req("GET", "/api/problems/1/solutions")
check("题解列表", r.get("code") == 200 and len(r.get("data", [])) >= 1, f"{len(r.get('data', []))} 篇")

r = req("POST", "/api/solutions", {
    "problem_id": 1,
    "title": "测试题解：哈希表入门",
    "content": "## 思路\n\n用哈希表记录访问过的元素。\n\n## 代码\n\n```python\nseen = {}\n```",
    "code": correct_code,
}, token=token)
check("发布题解", r.get("code") == 200)
sol_id = r["data"]["id"] if r.get("data") else None

if sol_id:
    r = req("GET", f"/api/solutions/{sol_id}", token=token)
    check("题解详情", r.get("code") == 200)

    r = req("POST", f"/api/solutions/{sol_id}/like", token=token)
    check("题解点赞", r.get("code") == 200 and r["data"]["liked"] is True)

    r = req("POST", f"/api/solutions/{sol_id}/comments", {"content": "写得好！"}, token=token)
    check("题解评论", r.get("code") == 200)

    r = req("GET", f"/api/solutions/{sol_id}/comments")
    check("评论列表", r.get("code") == 200 and len(r.get("data", [])) >= 1)

r = req("GET", "/api/solutions")
check("最新题解", r.get("code") == 200)

# ---------- 8. AI 功能 ----------
print("\n【8】AI 功能")
r = req("POST", "/api/ai/explain", {"problem_id": 1, "question": "这道题应该怎么想？"}, token=token, retry=2)
check("AI 题目讲解", r.get("code") == 200, r.get("message", "")[:50])
if r.get("code") == 200:
    safe_print("  讲解: " + r["data"]["answer"][:100])

if wa_sub_id:
    r = req("POST", "/api/ai/debug", {"submission_id": wa_sub_id}, token=token, retry=2)
    check("AI Debug", r.get("code") == 200, r.get("message", "")[:50])
    if r.get("code") == 200:
        safe_print("  Debug: " + r["data"]["answer"][:100])

if ac_sub_id:
    r = req("POST", "/api/ai/review", {"submission_id": ac_sub_id}, token=token, retry=2)
    check("AI 代码点评", r.get("code") == 200, r.get("message", "")[:50])
    if r.get("code") == 200:
        safe_print("  点评: " + r["data"]["review"][:100])

# ---------- 9. 后台管理 ----------
print("\n【9】后台管理")
r = req("POST", "/api/auth/login", {"username": "admin", "password": "admin123", "scope": "admin"})
check("管理员登录", r.get("code") == 200)
admin_token = r["data"]["token"]

r = req("GET", "/api/admin/dashboard", token=admin_token)
check("数据看板", r.get("code") == 200 and "problemCount" in r.get("data", {}))
if r.get("code") == 200:
    d = r["data"]
    print(f"  用户 {d['userCount']} | 题目 {d['problemCount']} | 提交 {d['submissionCount']} | AC率 {d['acRate']}% | AI调用 {d['aiCount']}")

r = req("GET", "/api/admin/problems", token=admin_token)
check("题目管理", r.get("code") == 200 and "total" in r.get("data", {}))

r = req("GET", "/api/admin/problems/1/testcases", token=admin_token)
check("测试用例管理", r.get("code") == 200 and len(r.get("data", [])) >= 2)

r = req("GET", "/api/admin/submissions", token=admin_token)
check("提交记录管理", r.get("code") == 200 and "total" in r.get("data", {}))

r = req("GET", "/api/admin/users", token=admin_token)
check("用户管理", r.get("code") == 200 and "total" in r.get("data", {}))

r = req("GET", "/api/admin/ai-logs", token=admin_token)
check("AI 调用记录", r.get("code") == 200 and "total" in r.get("data", {}))

r = req("GET", "/api/admin/dashboard", token=token)
check("普通用户访问后台被拒", r.get("code") == 403 or "detail" in r)

# ---------- 汇总 ----------
print("\n" + "=" * 70)
passed = sum(1 for s, _, _ in results if s == "PASS")
failed = sum(1 for s, _, _ in results if s == "FAIL")
print(f"测试结果：共 {len(results)} 项，通过 {passed} 项，失败 {failed} 项")
print("=" * 70)
if failed:
    print("\n失败项：")
    for s, n, e in results:
        if s == "FAIL":
            print(f"  - {n} {e}")
