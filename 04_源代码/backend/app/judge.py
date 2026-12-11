"""多语言判题引擎

支持语言：Python / C / C++ / Java

安全机制（与 Python 版一致）：
1. 独立子进程执行，与应用进程隔离
2. 超时强制终止，防止死循环
3. 静态检查拦截危险操作
4. 清空环境变量，避免信息泄露
5. 输出长度限制，防止大量输出撑爆内存
6. 编译产物放在临时目录，判完即删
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

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from .config import JUDGE_MAX_OUTPUT, JUDGE_TIMEOUT_MS

# ============================================================
# 语言配置
# ============================================================
LANGUAGES = {
    "python": {
        "name": "Python 3.12",
        "ext": ".py",
        "version": "3.12",
    },
    "c": {
        "name": "C (GCC 14)",
        "ext": ".c",
        "version": "C11",
        "compile": ["gcc", "-O2", "-std=c11", "-w", "-o", "{exe}", "{src}"],
    },
    "cpp": {
        "name": "C++ (GCC 14)",
        "ext": ".cpp",
        "version": "C++17",
        "compile": ["g++", "-O2", "-std=c++17", "-w", "-o", "{exe}", "{src}"],
    },
    "java": {
        "name": "Java 21",
        "ext": ".java",
        "version": "21",
        "compile": ["javac", "-encoding", "UTF-8", "-d", "{out}", "{src}"],
    },
}


def language_list():
    """返回可选语言列表（给前端用）"""
    return [
        {"key": k, "name": v["name"], "version": v["version"], "ext": v["ext"]}
        for k, v in LANGUAGES.items()
    ]


# ============================================================
# 安全：危险模式静态检查
# ============================================================
FORBIDDEN = {
    "python": [
        (r"\bimport\s+os\b", "禁止导入 os 模块"),
        (r"\bfrom\s+os\s+import\b", "禁止导入 os 模块"),
        (r"\bimport\s+subprocess\b", "禁止导入 subprocess 模块"),
        (r"\bfrom\s+subprocess\s+import\b", "禁止导入 subprocess 模块"),
        (r"\bimport\s+socket\b", "禁止导入 socket 模块"),
        (r"\bfrom\s+socket\s+import\b", "禁止导入 socket 模块"),
        (r"\bimport\s+shutil\b", "禁止导入 shutil 模块"),
        (r"\bimport\s+pathlib\b", "禁止导入 pathlib 模块"),
        (r"\bimport\s+ctypes\b", "禁止导入 ctypes 模块"),
        (r"\bimport\s+threading\b", "禁止导入 threading 模块"),
        (r"\bimport\s+multiprocessing\b", "禁止导入 multiprocessing 模块"),
        (r"\b__import__\s*\(", "禁止使用 __import__"),
        (r"\bopen\s*\(", "禁止文件操作"),
        (r"\bexec\s*\(", "禁止使用 exec"),
        (r"\beval\s*\(", "禁止使用 eval"),
        (r"\bcompile\s*\(", "禁止使用 compile"),
        (r"\bglobals\s*\(", "禁止使用 globals"),
        (r"\blocals\s*\(", "禁止使用 locals"),
        (r"\bgetattr\s*\(\s*__builtins__", "禁止访问内置对象"),
        # sys 允许导入（读取标准输入是常见写法），但禁止其危险成员
        (r"\bsys\s*\.\s*exit\s*\(", "禁止调用 sys.exit"),
        (r"\bsys\s*\.\s*setrecursionlimit\b", "禁止修改递归深度限制"),
        (r"\bsys\s*\.\s*modules\b", "禁止访问 sys.modules"),
        (r"\bsys\s*\.\s*path\b", "禁止访问 sys.path"),
        (r"\bsys\s*\.\s*exec\b", "禁止使用 sys.exec"),
        (r"\bsys\s*\.\s*loader\b", "禁止访问模块加载器"),
        (r"\bsys\s*\.\s*_getframe\b", "禁止使用栈帧反射"),
        (r"\bsys\s*\.\s*breakpoint\b", "禁止使用 breakpoint"),
    ],
    "c": [
        (r"\bfopen\s*\(", "禁止文件操作"),
        (r"\bsystem\s*\(", "禁止调用 system"),
        (r"\bpopen\s*\(", "禁止调用 popen"),
        (r"\bremove\s*\(", "禁止删除文件"),
        (r"\bexecl?p?\s*\(", "禁止执行外部程序"),
        (r"#\s*include\s*<(\w+\.)?sys", "禁止引用系统头文件"),
    ],
    "cpp": [
        (r"\bfopen\s*\(", "禁止文件操作"),
        (r"\bsystem\s*\(", "禁止调用 system"),
        (r"\bpopen\s*\(", "禁止调用 popen"),
        (r"\bremove\s*\(", "禁止删除文件"),
        (r"#\s*include\s*<(\w+\.)?sys", "禁止引用系统头文件"),
        (r"#\s*include\s*<cstdlib>", "禁止引用 cstdlib"),
    ],
    "java": [
        (r"\bRuntime\s*\.\s*getRuntime\s*\(", "禁止调用 Runtime"),
        (r"\bProcessBuilder\b", "禁止使用 ProcessBuilder"),
        (r"\bnew\s+File\s*\(", "禁止文件操作"),
        (r"\bFileReader\b", "禁止文件操作"),
        (r"\bFileInputStream\b", "禁止文件操作"),
        (r"\bClassLoader\b", "禁止使用 ClassLoader"),
    ],
}


def check_safety(code: str, language: str) -> str | None:
    """静态检查代码安全性，返回错误信息或 None"""
    patterns = FORBIDDEN.get(language, [])
    for pattern, msg in patterns:
        if re.search(pattern, code):
            return msg
    return None


# ============================================================
# 编译
# ============================================================
def compile_code(code: str, language: str, workdir: str) -> tuple[bool, str]:
    """编译代码，返回 (是否成功, 错误信息)"""
    lang = LANGUAGES.get(language)
    if not lang:
        return False, f"不支持的语言：{language}"
    if "compile" not in lang:
        return True, ""   # Python 免编译

    src = os.path.join(workdir, f"main{lang['ext']}")
    with open(src, "w", encoding="utf-8") as f:
        f.write(code)

    outdir = os.path.join(workdir, "out")
    os.makedirs(outdir, exist_ok=True)

    exe = os.path.join(outdir, "main.exe" if language != "java" else "Main.class")

    cmd = [t.format(src=src, exe=exe, out=outdir) for t in lang["compile"]]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=15,
            cwd=workdir,
        )
    except FileNotFoundError:
        return False, f"找不到编译器：{lang['compile'][0]}"
    except subprocess.TimeoutExpired:
        return False, "编译超时"
    except Exception as e:
        return False, f"编译异常：{e}"

    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace")
        return False, _clean_stderr(stderr)

    return True, ""


def _clean_stderr(stderr: str) -> str:
    """清理编译错误信息"""
    if not stderr:
        return ""
    lines = stderr.strip().split("\n")
    if len(lines) > 14:
        lines = lines[-14:]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"[A-Za-z]:\\[^\s\"']*", "<路径>", cleaned)
    cleaned = re.sub(r"/[^\s\"']*/site-packages/", "<site-packages>/", cleaned)
    return cleaned[:900]


# ============================================================
# 执行
# ============================================================
def build_command(language: str, workdir: str) -> list[str]:
    """构造运行命令"""
    outdir = os.path.join(workdir, "out")
    if language == "python":
        return [sys.executable, "-c", "__CODE__"]
    if language == "c":
        return [os.path.join(outdir, "main.exe")]
    if language == "cpp":
        return [os.path.join(outdir, "main.exe")]
    if language == "java":
        return ["java", "-cp", outdir, "Main"]
    return []


def run_code(code: str, input_data: str, language: str = "python",
             timeout_ms: int = JUDGE_TIMEOUT_MS) -> dict:
    """编译并执行代码

    返回：
        {"status": "OK|TLE|RE|SE|CE", "stdout", "stderr", "runtime", "compileMsg"}
    """
    lang = LANGUAGES.get(language)
    if not lang:
        return {"status": "SE", "stdout": "", "stderr": f"不支持的语言：{language}", "runtime": 0}

    # 安全检查
    danger = check_safety(code, language)
    if danger:
        return {
            "status": "CE",
            "stdout": "",
            "stderr": f"安全检查未通过：{danger}",
            "runtime": 0,
            "compileMsg": "",
        }

    timeout_sec = timeout_ms / 1000.0
    start = time.time()

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            # 1) 编译
            ok, msg = compile_code(code, language, tmpdir)
            if not ok:
                return {
                    "status": "CE",
                    "stdout": "",
                    "stderr": msg,
                    "runtime": int((time.time() - start) * 1000),
                    "compileMsg": msg,
                }

            # 2) 运行
            cmd = build_command(language, tmpdir)
            if language == "python":
                # Python 直接传代码
                cmd = [sys.executable, "-c", code]
            elif language == "java":
                # Java 要求类名与文件名一致，改写源码
                src = os.path.join(tmpdir, "main.java")
                with open(src, "r", encoding="utf-8") as f:
                    content = f.read()
                with open(src, "w", encoding="utf-8") as f:
                    f.write(_rename_java_class(content))
                ok2, msg2 = compile_code(
                    _rename_java_class(content), "java", tmpdir
                )
                if not ok2:
                    return {
                        "status": "CE",
                        "stdout": "",
                        "stderr": msg2,
                        "runtime": int((time.time() - start) * 1000),
                        "compileMsg": msg2,
                    }
                cmd = ["java", "-cp", os.path.join(tmpdir, "out"), "Main"]

            env = {
                "PATH": os.environ.get("PATH", ""),
                "PYTHONIOENCODING": "utf-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONHASHSEED": "0",
            }
            # Java 需要 JAVA_HOME
            java_home = os.environ.get("JAVA_HOME")
            if java_home:
                env["JAVA_HOME"] = java_home

            proc = subprocess.run(
                cmd,
                input=input_data.encode("utf-8"),
                capture_output=True,
                timeout=timeout_sec,
                cwd=tmpdir,
                env=env,
            )

            runtime = int((time.time() - start) * 1000)
            stdout = proc.stdout.decode("utf-8", errors="replace")
            stderr = proc.stderr.decode("utf-8", errors="replace")

            if len(stdout) > JUDGE_MAX_OUTPUT:
                stdout = stdout[:JUDGE_MAX_OUTPUT] + "\n...[输出过长已截断]"

            if proc.returncode != 0:
                return {
                    "status": "RE",
                    "stdout": stdout,
                    "stderr": _clean_stderr(stderr),
                    "runtime": runtime,
                    "compileMsg": "",
                }

            return {
                "status": "OK",
                "stdout": stdout,
                "stderr": "",
                "runtime": runtime,
                "compileMsg": "",
            }

    except subprocess.TimeoutExpired:
        runtime = int((time.time() - start) * 1000)
        return {
            "status": "TLE",
            "stdout": "",
            "stderr": f"运行超时（超过 {timeout_ms} ms）",
            "runtime": runtime,
            "compileMsg": "",
        }
    except Exception as e:
        runtime = int((time.time() - start) * 1000)
        return {
            "status": "SE",
            "stdout": "",
            "stderr": f"系统错误：{e}",
            "runtime": runtime,
            "compileMsg": "",
        }


def _rename_java_class(code: str) -> str:
    """把 Java 公开类名统一改成 Main"""
    code = re.sub(r"\bpublic\s+class\s+\w+", "public class Main", code)
    code = re.sub(r"\bclass\s+\w+\s*(?=\{|extends|implements)", "class Main ", code)
    return code


# ============================================================
# 判题
# ============================================================
def normalize(text: str) -> str:
    """标准化输出：去尾部空白、统一换行"""
    if text is None:
        return ""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").rstrip().split("\n")]
    return "\n".join(lines)


def judge(code: str, testcases: list, language: str = "python",
          timeout_ms: int = JUDGE_TIMEOUT_MS) -> dict:
    """对一组测试用例判题"""
    total = len(testcases)
    last_runtime = 0
    detail = []
    compile_msg = ""

    # 安全检查
    danger = check_safety(code, language)
    if danger:
        return {
            "status": "CE",
            "passCount": 0,
            "totalCount": total,
            "runtime": 0,
            "errorMsg": f"安全检查未通过：{danger}",
            "detail": [],
            "compileMsg": "",
        }

    for idx, tc in enumerate(testcases):
        result = run_code(code, tc["input"], language, timeout_ms)
        last_runtime = max(last_runtime, result["runtime"])
        compile_msg = result.get("compileMsg", "")

        item = {
            "index": idx + 1,
            "isSample": bool(tc.get("isSample")),
            "status": "AC",
            "runtime": result["runtime"],
        }

        if result["status"] == "CE":
            item["status"] = "CE"
            item["message"] = result["stderr"][:300]
            detail.append(item)
            return {
                "status": "CE",
                "passCount": idx,
                "totalCount": total,
                "runtime": last_runtime,
                "errorMsg": result["stderr"][:600],
                "detail": detail,
                "compileMsg": compile_msg,
            }

        if result["status"] == "TLE":
            item["status"] = "TLE"
            item["message"] = result["stderr"]
            detail.append(item)
            return {
                "status": "TLE",
                "passCount": idx,
                "totalCount": total,
                "runtime": last_runtime,
                "errorMsg": f"第 {idx + 1} 个测试点运行超时",
                "detail": detail,
                "compileMsg": compile_msg,
            }

        if result["status"] in ("RE", "SE"):
            item["status"] = "RE"
            item["message"] = result["stderr"][:300]
            detail.append(item)
            return {
                "status": "RE",
                "passCount": idx,
                "totalCount": total,
                "runtime": last_runtime,
                "errorMsg": result["stderr"][:500],
                "detail": detail,
                "compileMsg": compile_msg,
            }

        # 比对输出
        actual = normalize(result["stdout"])
        expected = normalize(tc["expected"])

        if actual != expected:
            item["status"] = "WA"
            if tc.get("isSample"):
                item["input"] = tc["input"][:200]
                item["expected"] = expected[:300]
                item["actual"] = actual[:300]
            detail.append(item)
            return {
                "status": "WA",
                "passCount": idx,
                "totalCount": total,
                "runtime": last_runtime,
                "errorMsg": f"第 {idx + 1} 个测试点答案错误",
                "detail": detail,
                "compileMsg": compile_msg,
            }

        detail.append(item)

    return {
        "status": "AC",
        "passCount": total,
        "totalCount": total,
        "runtime": last_runtime,
        "errorMsg": "",
        "detail": detail,
        "compileMsg": compile_msg,
    }

