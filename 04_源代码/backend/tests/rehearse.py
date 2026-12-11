r"""测试脚本统一入口说明

运行前请先启动后端服务：
    cd D:\python\codejudge\04_源代码\backend
    uv run run.py

运行测试：
    uv run python tests\rehearse.py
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
import sys
import time
import urllib.error
import urllib.request

from test_common import BASE, check_service, record, req, require_service, results, safe_print

warns = []


def step(name, ok, detail=""):
    mark = "PASS" if ok else "FAIL"
    record(mark, name, detail)
    safe_print(f"  [{mark}] {name} {detail}")
    return ok


def warn(name, detail):
    safe_print(f"  [WARN] {name} {detail}")
    warns.append(f"{name} {detail}")


print("=" * 72)
print("CodeJudge 演示彩排")
print("=" * 72)

# ============ 阶段1：服务与数据 ============
print("\n【阶段 1】服务与数据准备")

r = req("GET", "/api/health", timeout=10)
step("服务健康检查", r.get("code") == 200)

r = req("GET", "/api/problems?size=1", timeout=10)
total = r.get("data", {}).get("total", 0)
step("题库加载", total >= 25, f"{total} 题")

r = req("GET", "/api/languages", timeout=10)
langs = r.get("data", [])
step("语言列表", len(langs) >= 3, f"{len(langs)} 种")

r = req("GET", "/api/categories", timeout=10)
step("分类列表", r.get("code") == 200 and len(r.get("data", [])) > 0, f"{len(r.get('data', []))} 个难度分类")
r2 = req("GET", "/api/tags", timeout=10)
step("标签列表", r2.get("code") == 200 and len(r2.get("data", [])) > 0, f"{len(r2.get('data', []))} 个标签")

# 通过率合理性
r = req("GET", "/api/problems?size=50", timeout=10)
bad = [p for p in r.get("data", {}).get("list", []) if not (0 <= float(p["acceptRate"]) <= 100)]
step("通过率数据合理", len(bad) == 0, f"异常 {len(bad)} 个")

# ============ 阶段2：用户端演示 ============
print("\n【阶段 2】用户端演示流程")

r = req("POST", "/api/auth/login", {"username": "coder01", "password": "123456", "scope": "user"}, timeout=10)
step("用户登录", r.get("code") == 200, r.get("message", ""))
token = r.get("data", {}).get("token")

r = req("GET", "/api/problems?page=1&size=8&sort=hot", timeout=10)
step("热门排序", r.get("code") == 200)

r = req("GET", "/api/problems?page=1&size=8&difficulty=" + urllib.parse.quote("中等"), timeout=10)
step("难度筛选", r.get("code") == 200, f"{r.get('data', {}).get('total', 0)} 道")

r = req("GET", "/api/problems?page=1&size=8&keyword=" + urllib.parse.quote("排序"), timeout=10)
step("关键词搜索", r.get("code") == 200, f"{r.get('data', {}).get('total', 0)} 条")

r = req("GET", "/api/leaderboard?limit=10", timeout=10)
step("排行榜", r.get("code") == 200 and len(r.get("data", [])) > 0, f"{len(r.get('data', []))} 人")

# ============ 阶段3：判题演示（核心） ============
print("\n【阶段 3】判题演示")

# Python
py = """nums = list(map(int, input().split()))
target = int(input())
seen = {}
for i, n in enumerate(nums):
    need = target - n
    if need in seen:
        print(seen[need], i)
        break
    seen[n] = i
"""
r = req("POST", "/api/submit", {"code": py, "problem_id": 1, "language": "python"}, token)
step("Python 判题 AC", r.get("data", {}).get("status") == "AC",
      f"{r.get('data', {}).get('passCount')}/{r.get('data', {}).get('totalCount')} {r.get('data', {}).get('runtime')}ms")

# 错误答案
r = req("POST", "/api/submit", {"code": "print(0, 0)\n", "problem_id": 1, "language": "python"}, token)
step("Python 判题 WA", r.get("data", {}).get("status") == "WA")

# C
c_code = """#include <stdio.h>
int main() {
    int a, b;
    scanf("%d %d", &a, &b);
    printf("%d\\n", a + b);
    return 0;
}
"""
r = req("POST", "/api/submit", {"code": c_code, "problem_id": 13, "language": "c"}, token)
step("C 判题 AC", r.get("data", {}).get("status") == "AC",
      f"{r.get('data', {}).get('passCount')}/{r.get('data', {}).get('totalCount')}")

# C++
cpp_code = """#include <bits/stdc++.h>
using namespace std;
int main() {
    int n; cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    sort(a.begin(), a.end());
    for (int i = 0; i < n; i++) { if (i) cout << " "; cout << a[i]; }
    cout << endl;
    return 0;
}
"""
r = req("POST", "/api/submit", {"code": cpp_code, "problem_id": 17, "language": "cpp"}, token)
step("C++ 判题 AC", r.get("data", {}).get("status") == "AC",
      f"{r.get('data', {}).get('passCount')}/{r.get('data', {}).get('totalCount')}")

# ============ 阶段4：AI 演示 ============
print("\n【阶段 4】AI 演示（较慢，多等）")

t0 = time.time()
r = req("POST", "/api/ai/explain", {"problem_id": 1, "question": "这题怎么想？"}, token, timeout=180)
step("AI 题目讲解", r.get("code") == 200, f"{time.time()-t0:.1f}s")
if r.get("code") == 200:
    print(f"         {r['data']['answer'][:80]}...")

t0 = time.time()
r = req("POST", "/api/ai/debug", {"submission_id": 1}, token, timeout=180)
if r.get("code") == 200:
    step("AI Debug", True, f"{time.time()-t0:.1f}s")
else:
    warn("AI Debug", f"返回 {r.get('code')} - {r.get('message','')[:60]}")

# ============ 阶段5：题解与后台 ============
print("\n【阶段 5】题解与后台管理")

r = req("GET", "/api/problems/1/solutions", timeout=10)
step("题解列表", r.get("code") == 200, f"{len(r.get('data', []))} 篇")

r = req("GET", "/api/solutions?limit=5", timeout=10)
step("最新题解", r.get("code") == 200)

r = req("POST", "/api/auth/login", {"username": "admin", "password": "admin123", "scope": "admin"}, timeout=10)
step("管理员登录", r.get("code") == 200)
admin_token = r.get("data", {}).get("token")

for path, label in [
    ("/api/admin/dashboard", "数据看板"),
    ("/api/admin/problems", "题目管理"),
    ("/api/admin/submissions", "提交记录"),
    ("/api/admin/users", "用户管理"),
    ("/api/admin/ai-logs", "AI调用记录"),
]:
    r = req("GET", path, token=admin_token, timeout=15)
    step(f"后台-{label}", r.get("code") == 200)

# ============ 汇总 ============
failed = [f"{n} {e}" for s, n, e in results if s == "FAIL"]
print("\n" + "=" * 72)
print(f"彩排结果：失败 {len(failed)} 项，警告 {len(warns)} 项")
if failed:
    print("\n失败项（必须修）：")
    for f in failed:
        safe_print(f"  x {f}")
if warns:
    print("\n警告项（建议检查）：")
    for w in warns:
        safe_print(f"  ! {w}")
if not failed and not warns:
    print("\n全部通过，演示可以放心进行")
print("=" * 72)
sys.exit(1 if failed else 0)
