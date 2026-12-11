r"""测试脚本统一入口说明

运行前请先启动后端服务：
    cd D:\python\codejudge\04_源代码\backend
    uv run run.py

运行测试：
    uv run python tests\test_multilang.py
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


print("=" * 70)
print("CodeJudge 多语言判题测试")
print("=" * 70)

login = req("POST", "/api/auth/login", {"username": "coder01", "password": "123456", "scope": "user"})
token = login["data"]["token"]
check("登录", login.get("code") == 200)

# ---------- Python ----------
print("\n【1】Python 判题")
py_code = """nums = list(map(int, input().split()))
target = int(input())
seen = {}
for i, n in enumerate(nums):
    need = target - n
    if need in seen:
        print(seen[need], i)
        break
    seen[n] = i
"""
r = req("POST", "/api/submit", {"code": py_code, "problem_id": 1, "language": "python"}, token)
check("Python AC", r["data"]["status"] == "AC", f"{r['data']['passCount']}/{r['data']['totalCount']} {r['data']['runtime']}ms")

# ---------- C ----------
print("\n【2】C 判题")
c_code = """#include <stdio.h>

int main() {
    int a, b;
    scanf("%d %d", &a, &b);
    printf("%d\\n", a + b);
    return 0;
}
"""
r = req("POST", "/api/submit", {"code": c_code, "problem_id": 13, "language": "c"}, token, retry=2)
check("C AC", r["data"]["status"] == "AC", f"{r['data']['passCount']}/{r['data']['totalCount']} {r['data']['runtime']}ms")
if r["data"]["status"] != "AC":
    print("   ", r["data"].get("errorMsg", "")[:200])

# C 编译错误
c_bad = """#include <stdio.h>
int main() { printf("hello" return 0; }
"""
r = req("POST", "/api/submit", {"code": c_bad, "problem_id": 13, "language": "c"}, token, retry=2)
check("C 编译错误 CE", r["data"]["status"] == "CE", r["data"].get("errorMsg", "")[:60].replace("\n", " "))

# C 危险代码
c_danger = """#include <stdio.h>
int main() { system("echo hacked"); return 0; }
"""
r = req("POST", "/api/submit", {"code": c_danger, "problem_id": 13, "language": "c"}, token, retry=2)
check("C 危险代码拦截", r["data"]["status"] == "CE", r["data"].get("errorMsg", "")[:60])

# ---------- C++ ----------
print("\n【3】C++ 判题")
cpp_code = """#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    sort(a.begin(), a.end());
    for (int i = 0; i < n; i++) {
        if (i) cout << " ";
        cout << a[i];
    }
    cout << endl;
    return 0;
}
"""
r = req("POST", "/api/submit", {"code": cpp_code, "problem_id": 17, "language": "cpp"}, token, retry=2)
check("C++ AC", r["data"]["status"] == "AC", f"{r['data']['passCount']}/{r['data']['totalCount']} {r['data']['runtime']}ms")
if r["data"]["status"] != "AC":
    print("   ", r["data"].get("errorMsg", "")[:300])

# C++ 面向对象
cpp_oop = """#include <bits/stdc++.h>
using namespace std;

class Stack {
    vector<int> data;
public:
    void push(int x) { data.push_back(x); }
    int pop() { int x = data.back(); data.pop_back(); return x; }
    int top() { return data.back(); }
};

int main() {
    int n; cin >> n;
    Stack s;
    while (n--) {
        string op; cin >> op;
        if (op == "push") { int x; cin >> x; s.push(x); }
        else if (op == "pop") cout << s.pop() << endl;
        else if (op == "top") cout << s.top() << endl;
    }
    return 0;
}
"""
r = req("POST", "/api/submit", {"code": cpp_oop, "problem_id": 18, "language": "cpp"}, token, retry=2)
check("C++ 面向对象题", r["data"]["status"] == "AC", f"{r['data']['passCount']}/{r['data']['totalCount']}")
if r["data"]["status"] != "AC":
    print("   ", r["data"].get("errorMsg", "")[:300])

# ---------- 题库 ----------
print("\n【4】题库")
r = req("GET", "/api/problems")
check("全部题目", r["data"]["total"] >= 25, f"{r['data']['total']} 题")

r = req("GET", "/api/languages")
check("语言列表", r.get("code") == 200 and len(r["data"]) >= 3, f"{len(r.get('data', []))} 种语言")

for lang in ["python", "c", "cpp"]:
    r = req("GET", f"/api/problems?language={lang}")
    check(f"{lang} 筛选", r.get("code") == 200 and r["data"]["total"] > 0, f"{r['data']['total']} 题")

# ---------- AI ----------
print("\n【5】AI 多语言讲解")
r = req("POST", "/api/ai/explain", {"problem_id": 13, "question": "C 语言怎么写这个题？"}, token, retry=2)
check("AI 讲解 C 题", r.get("code") == 200, r.get("message", "")[:40])
if r.get("code") == 200:
    print("   ", r["data"]["answer"][:150].replace("\n", " "))

# ---------- 汇总 ----------
print("\n" + "=" * 70)
passed = sum(1 for s, _, _ in results if s == "PASS")
failed = sum(1 for s, _, _ in results if s == "FAIL")
print(f"测试结果：共 {len(results)} 项，通过 {passed} 项，失败 {failed} 项")
print("=" * 70)
if failed:
    for s, n, e in results:
        if s == "FAIL":
            print(f"  - {n} {e}")
