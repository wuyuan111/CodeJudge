"""测试脚本公共工具：服务可用性检查

所有接口测试脚本在开始前先检查后端服务是否已启动，
避免因服务未启动导致的 KeyError 等难以理解的报错。
"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"

# 全局测试结果收集器：(状态, 名称, 附加信息)
results = []

# 禁用系统代理，否则本地请求可能被代理拦截返回 404
urllib.request.install_opener(
    urllib.request.build_opener(urllib.request.ProxyHandler({}))
)


def check_service(base=BASE):
    """检查后端服务是否已启动

    返回 True 表示服务可用
    """
    try:
        req = urllib.request.Request(f"{base}/api/health")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("code") == 200
    except urllib.error.HTTPError:
        return False
    except Exception:
        return False


def require_service(base=BASE):
    """服务未启动时打印友好提示并退出"""
    if check_service(base):
        return True

    print("=" * 66)
    print("✗ 后端服务未启动，测试无法进行")
    print("=" * 66)
    print()
    print("请先在另一个终端启动服务：")
    print()
    print("    cd D:\\python\\codejudge\\04_源代码\\backend")
    print("    uv run run.py")
    print()
    print("或使用 PyCharm 运行配置「启动 CodeJudge」")
    print()
    raise SystemExit(1)


def req(method, path, data=None, token=None, base=BASE, timeout=180, retry=0):
    """统一的接口请求方法"""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data, ensure_ascii=False).encode("utf-8") if data else None

    for attempt in range(retry + 1):
        try:
            r = urllib.request.Request(base + path, data=body, headers=headers, method=method)
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                return json.loads(e.read().decode("utf-8"))
            except Exception:
                return {"code": e.code, "message": str(e)}
        except Exception as e:
            if attempt >= retry:
                return {"code": 500, "message": f"网络异常: {e}"}


def safe_print(text):
    """安全打印，避免 GBK 编码错误"""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))


def record(status, name, extra=""):
    """记录一条测试结果"""
    results.append((status, name, extra))


def summary(title="测试结果"):
    """打印测试汇总"""
    passed = sum(1 for s, _, _ in results if s == "PASS")
    failed = sum(1 for s, _, _ in results if s == "FAIL")
    print()
    print("=" * 66)
    print(f"{title}：共 {len(results)} 项，通过 {passed} 项，失败 {failed} 项")
    print("=" * 66)
    if failed:
        print("\n失败项：")
        for s, n, e in results:
            if s == "FAIL":
                safe_print(f"  x {n} {e}")
    return failed
