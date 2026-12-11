"""测试 AI 智能导入

运行前请先启动后端服务：
    cd D:\\python\\codejudge\\04_源代码\\backend
    uv run run.py
"""

import json
import urllib.error
import urllib.request
import uuid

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
import urllib.error
import urllib.request
import uuid
import json

from test_common import BASE, record, require_service, safe_print

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
urllib.request.install_opener(opener)


def req_json(method, path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data, ensure_ascii=False).encode("utf-8") if data else None
    r = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"code": e.code, "message": str(e)}
    except Exception as e:
        return {"code": 500, "message": str(e)}


def req_multipart(path, fields, files, token):
    """手工构造 multipart/form-data"""
    boundary = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode()
        body += f"{v}\r\n".encode()
    for k, (filename, content, ctype) in files.items():
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{k}"; filename="{filename}"\r\n'.encode()
        body += f"Content-Type: {ctype}\r\n\r\n".encode()
        body += content + b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    req = urllib.request.Request(BASE + path, data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"code": e.code, "message": str(e)}
    except Exception as e:
        return {"code": 500, "message": str(e)}


print("=" * 66)
print("AI 智能导入测试")
print("=" * 66)

# 检查后端服务是否已启动
require_service()

# 生成测试图片
IMG_PATH = r"D:\python\codejudge\_ai_test_img.png"
try:
    import base64
    import struct
    import zlib

    def _png(width, height, rgb_rows):
        def chunk(tag, data):
            c = tag + data
            return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
        raw = b"".join(b"\x00" + bytes(row) for row in rgb_rows)
        return (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw))
                + chunk(b"IEND", b""))

    # 320x120 白底图（内容仅作占位，AI 会尽力识别）
    rows = [[255] * (320 * 3) for _ in range(120)]
    with open(IMG_PATH, "wb") as f:
        f.write(_png(320, 120, rows))
    print(f"[INFO] 测试图片已生成: {IMG_PATH}")
except Exception as e:
    print(f"[WARN] 图片生成失败: {e}")
    IMG_PATH = None

login = req_json("POST", "/api/auth/login",
                 {"username": "admin", "password": "admin123", "scope": "admin"})
token = login["data"]["token"]
print("[PASS] 管理员登录")

# ---------- 图片导入 ----------
print("\n【1】图片导入")
if IMG_PATH:
    with open(IMG_PATH, "rb") as f:
        img = f.read()

    r = req_multipart("/api/admin/import/image", {}, {"file": ("test.png", img, "image/png")}, token)
    if r.get("code") == 200:
        d = r["data"]
        print("[PASS] 图片识别成功")
        print(f"       标题    : {d['title']}")
        print(f"       语言    : {d['language']}")
        print(f"       难度    : {d['difficulty']}")
        print(f"       标签    : {d['tags']}")
        print(f"       测试用例: {len(d['testcases'])} 个")
        for tc in d["testcases"]:
            print(f"         [{'样例' if tc['isSample'] else '隐藏'}] {tc['inputData']!r} -> {tc['expected']!r}")
    else:
        print(f"[FAIL] {r.get('message')}")
else:
    print("[SKIP] 无测试图片")

# ---------- 文字导入 ----------
print("\n【2】文字导入")
text = """题目：统计字符串中每个字符出现的次数

给定一个只包含小写字母的字符串 s，统计每个字符出现了多少次。
按字符在字符串中首次出现的顺序输出，每行输出 "字符 次数"。

输入：
第一行：一个字符串 s（长度不超过 100）
输出：
每行输出一个字符及其出现次数

样例输入：
aabbb
样例输出：
a 2
b 3

数据范围：1 <= |s| <= 100
"""
r2 = req_multipart("/api/admin/import/text", {"text": text}, {}, token)
if r2.get("code") == 200:
    d2 = r2["data"]
    print("[PASS] 文字解析成功")
    print(f"       标题    : {d2['title']}")
    print(f"       语言    : {d2['language']}")
    print(f"       难度    : {d2['difficulty']}")
    print(f"       标签    : {d2['tags']}")
    print(f"       测试用例: {len(d2['testcases'])} 个")
    for tc in d2["testcases"]:
        print(f"         [{'样例' if tc['isSample'] else '隐藏'}] {tc['inputData']!r} -> {tc['expected']!r}")
else:
    print(f"[FAIL] {r2.get('message')}")

print("\n" + "=" * 66)
