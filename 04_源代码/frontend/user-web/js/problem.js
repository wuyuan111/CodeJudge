/* ============ 题目详情页：编辑器 + 判题 + AI ============ */

// 从本地打包的 CodeMirror 取用（无需 CDN）
const {
  EditorView, EditorState, keymap, lineNumbers,
  highlightActiveLine, highlightActiveLineGutter,
  python, cpp, java,
  defaultKeymap, history, historyKeymap, indentWithTab,
  bracketMatching, foldGutter, indentOnInput, syntaxHighlighting, HighlightStyle,
  autocompletion, closeBrackets, closeBracketsKeymap, completionKeymap,
  searchKeymap, highlightSelectionMatches, tags,
} = window.CM;

// ============ 状态 ============
const problemId = parseInt(new URLSearchParams(location.search).get("id") || "0");
let problem = null;
let languages = [];          // 可用语言列表
let currentLang = "python";  // 当前语言
let editorView = null;
let lastSubmissionId = null;
let lastStatus = null;
let aiBusy = false;
let aiHistory = [];      // AI 对话历史（让 AI 记得上文）
let aiHistoryUser = null; // 当前对话历史归属的用户，换人时自动清空

/** 确保 AI 对话历史属于当前用户（换用户自动重置记忆） */
function ensureAiHistoryOwner() {
  const u = Auth.getUser();
  const uid = u ? (u.id || u.username || null) : null;
  if (aiHistoryUser !== uid) {
    aiHistory = [];
    aiHistoryUser = uid;
  }
}

// ============ 主题（暖色纸张风） ============
const warmTheme = EditorView.theme({
  "&": {
    backgroundColor: "#fffdfa",
    color: "#2b241d",
    height: "100%",
  },
  ".cm-content": {
    caretColor: "#b45309",
    padding: "14px 0",
  },
  ".cm-cursor, .cm-dropCursor": { borderLeftColor: "#b45309", borderLeftWidth: "2px" },
  "&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection": {
    backgroundColor: "#f3e0c7",
  },
  ".cm-gutters": {
    backgroundColor: "#faf7f1",
    color: "#a89880",
    border: "none",
    borderRight: "1px solid #ece3d6",
  },
  ".cm-activeLineGutter": { backgroundColor: "#f3e0c7" },
  ".cm-activeLine": { backgroundColor: "rgba(243, 224, 199, .35)" },
  ".cm-foldPlaceholder": { backgroundColor: "#f3e0c7", border: "none", color: "#b45309" },
}, { dark: false });

// 高亮样式：逐项容错，避免个别 tag 缺失导致整体失败
function buildHighlight() {
  const rules = [
    [tags.keyword, "#b45309", "600"],
    [tags.string, "#15803d", null],
    [tags.number, "#7e22ce", null],
    [tags.comment, "#a89880", "italic"],
    [tags.variableName, "#2b241d", null],
    [tags.operator, "#c96a13", null],
    [tags.bool, "#7e22ce", "600"],
    [tags.builtin, "#0e7490", null],
  ];

  const specs = [];
  for (const [tag, color, weight] of rules) {
    if (!tag) continue;
    const style = { color };
    if (weight === "600") style.fontWeight = "600";
    else if (weight === "italic") style.fontStyle = "italic";
    specs.push({ tag, ...style });
  }
  try {
    return syntaxHighlighting(HighlightStyle.define(specs));
  } catch (e) {
    console.warn("高亮样式构建失败，使用默认样式", e);
    return [];
  }
}

const warmHighlight = buildHighlight();

// ============ 初始化 ============
// 直接执行（脚本位于 body 末尾，DOM 已就绪），
// 同时兼容 DOMContentLoaded 尚未触发的情况
function initPage() {
  if (window.__cjPageInit) return;
  window.__cjPageInit = true;

  renderNav("problems");
  if (!problemId) {
    document.getElementById("descPanel").innerHTML =
      `<div class="empty-box"><div class="ico">❓</div><div class="txt">题目不存在</div></div>`;
    return;
  }

  loadLanguages();
  loadProblem().then(() => {
    initEditor();
    updateLangUI();
    const aiInput = document.getElementById("aiInput");
    if (aiInput) {
      aiInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") aiSend();
      });
    }
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => {
    try { initPage(); } catch (e) { console.error("页面初始化失败", e); }
  });
} else {
  try { initPage(); } catch (e) { console.error("页面初始化失败", e); }
}

// ============ 加载题目 ============
async function loadProblem() {
  const res = await http.get(`/api/problems/${problemId}`, Auth.isLogin());

  if (res.code !== 200) {
    document.getElementById("descPanel").innerHTML =
      `<div class="empty-box"><div class="ico">⚠️</div><div class="txt">${escapeHtml(res.message || "加载失败")}</div></div>`;
    return;
  }

  problem = res.data;
  currentLang = problem.language || "python";
  document.title = `${problem.title} · CodeJudge`;

  const samples = problem.sampleCases || [];
  const sampleHtml = samples.map((tc, i) => `
    <div class="info-block">
      <h4>📋 示例 ${i + 1}</h4>
      <div class="sample-label">输入</div>
      <div class="sample-box">${escapeHtml(tc.inputData)}</div>
      <div class="sample-label">输出</div>
      <div class="sample-box">${escapeHtml(tc.expected)}</div>
    </div>
  `).join("");

  document.getElementById("descPanel").innerHTML = `
    <div class="desc-head">
      <div class="desc-title">
        <span>${problem.id}. ${escapeHtml(problem.title)}</span>
        <span class="diff ${diffClass(problem.difficulty)}">${problem.difficulty}</span>
        ${problem.solved ? '<span class="tag" style="background:#f0fdf4;color:#15803d;padding:2px 10px;border-radius:20px;font-size:11.5px;font-weight:700">已通过</span>' : ""}
      </div>
      <div class="desc-meta">
        <span>时间限制 ${problem.timeLimit} ms</span>
        <span>·</span>
        <span>${problem.submitCount > 0 ? "通过率 " + problem.acceptRate + "%" : "暂无提交"}</span>
        <span>·</span>
        <span>${problem.submitCount} 次提交</span>
        ${problem.tags.length ? `<span>·</span><span>${problem.tags.map(t => escapeHtml(t)).join(" / ")}</span>` : ""}
      </div>
    </div>

    <div class="desc-content md-body">${renderMarkdown(problem.content)}</div>

    ${problem.inputFormat ? `<div class="info-block">
      <h4>⌨️ 输入格式</h4>
      <div style="font-size:13.5px;line-height:1.8">${escapeHtml(problem.inputFormat)}</div>
    </div>` : ""}

    ${problem.outputFormat ? `<div class="info-block">
      <h4>📤 输出格式</h4>
      <div style="font-size:13.5px;line-height:1.8">${escapeHtml(problem.outputFormat)}</div>
    </div>` : ""}

    ${sampleHtml}

    ${problem.hint ? `<div class="info-block" style="background:#fef3e2;border-color:#fde68a">
      <h4>💡 提示</h4>
      <div style="font-size:13.5px;line-height:1.8">${escapeHtml(problem.hint)}</div>
    </div>` : ""}

    <div style="margin-top:24px;padding-top:18px;border-top:1px solid var(--border)">
      <a href="/assets/user/solutions.html?problemId=${problem.id}" class="btn btn-outline btn-sm">📖 查看题解</a>
    </div>
  `;
}

// ============ 编辑器 ============
// ============ 代码模板 ============
const CODE_TEMPLATES = {
  python: `# 在这里写你的 Python 代码
# 使用 input() 读取输入，print() 输出结果

def solve():
    pass

if __name__ == "__main__":
    solve()
`,
  c: `#include <stdio.h>

int main() {
    // 在这里写你的 C 代码
    return 0;
}
`,
  cpp: `#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    // 在这里写你的 C++ 代码
    return 0;
}
`,
  java: `import java.util.*;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);

        // 在这里写你的 Java 代码
    }
}
`,
};

function getDefaultCode(lang) {
  return CODE_TEMPLATES[lang] || CODE_TEMPLATES.python;
}

// CodeMirror 语言扩展
function langExtension(lang) {
  if (lang === "c" || lang === "cpp") return cpp();
  if (lang === "java") return java();
  return python();
}

// ============ 编辑器 ============
// 代码缓存统一由 common.js 的 CodeCache 管理，按用户隔离
function codeKey(pid, lang) {
  return CodeCache.key(pid, lang);
}

function initEditor() {
  const mount = document.getElementById("editorMount");
  const saved = localStorage.getItem(codeKey(problemId, currentLang));
  const code = saved || (problem && problem.codeTemplate) || getDefaultCode(currentLang);

  const state = EditorState.create({
    doc: code,
    extensions: [
      lineNumbers(),
      highlightActiveLineGutter(),
      highlightActiveLine(),
      history(),
      foldGutter(),
      indentOnInput(),
      bracketMatching(),
      closeBrackets(),
      autocompletion(),
      highlightSelectionMatches(),
      langExtension(currentLang),
      syntaxHighlighting(warmHighlight),
      warmTheme,
      EditorView.lineWrapping,
      keymap.of([
        ...closeBracketsKeymap,
        ...defaultKeymap,
        ...searchKeymap,
        ...historyKeymap,
        ...completionKeymap,
        indentWithTab,
        { key: "Ctrl-Enter", run: () => { submitCode(); return true; } },
      ]),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) {
          localStorage.setItem(codeKey(problemId, currentLang), update.state.doc.toString());
        }
      }),
    ],
  });

  editorView = new EditorView({ state, parent: mount });
  window.__cjEditorView = editorView;   // 暴露实例，便于调试
}

// ============ 切换语言 ============
async function switchLanguage(lang) {
  if (lang === currentLang) return;

  // 保存当前语言的代码
  localStorage.setItem(codeKey(problemId, currentLang), getCode());

  currentLang = lang;

  // 切换题目时重置 AI 记忆
  aiHistory = [];

  // 重新初始化编辑器（切换语法高亮）
  const mount = document.getElementById("editorMount");
  mount.innerHTML = "";
  if (editorView) editorView.destroy();

  const saved = localStorage.getItem(codeKey(problemId, lang));
  const code = saved || getDefaultCode(lang);

  const state = EditorState.create({
    doc: code,
    extensions: [
      lineNumbers(),
      highlightActiveLineGutter(),
      highlightActiveLine(),
      history(),
      foldGutter(),
      indentOnInput(),
      bracketMatching(),
      closeBrackets(),
      autocompletion(),
      highlightSelectionMatches(),
      langExtension(lang),
      syntaxHighlighting(warmHighlight),
      warmTheme,
      EditorView.lineWrapping,
      keymap.of([
        ...closeBracketsKeymap,
        ...defaultKeymap,
        ...searchKeymap,
        ...historyKeymap,
        ...completionKeymap,
        indentWithTab,
        { key: "Ctrl-Enter", run: () => { submitCode(); return true; } },
      ]),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) {
          localStorage.setItem(codeKey(problemId, lang), update.state.doc.toString());
        }
      }),
    ],
  });

  editorView = new EditorView({ state, parent: mount });
  window.__cjEditorView = editorView;

  updateLangUI();
  toast(`已切换到 ${langName(lang)}`, "success");
}

function langName(key) {
  const found = languages.find((l) => l.key === key);
  return found ? found.name : key;
}

function updateLangUI() {
  // 更新工具栏显示
  const badge = document.getElementById("langBadge");
  if (badge) badge.textContent = langName(currentLang);

  // 更新按钮选中态
  document.querySelectorAll(".lang-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.lang === currentLang);
  });
}

// ============ 加载语言列表 ============
async function loadLanguages() {
  const res = await http.get("/api/languages");
  if (res.code !== 200) return;
  languages = res.data || [];
  renderLangSwitcher();
}

function renderLangSwitcher() {
  const box = document.getElementById("langSwitcher");
  if (!box) return;

  box.innerHTML = languages.map((l) => `
    <button class="lang-btn ${l.key === currentLang ? "active" : ""}" data-lang="${l.key}" type="button"
      title="${l.name} ${l.version}">${l.name.split(" ")[0]}</button>
  `).join("");

  box.querySelectorAll(".lang-btn").forEach((b) => {
    b.addEventListener("click", () => switchLanguage(b.dataset.lang));
  });
}

function getCode() {
  return editorView ? editorView.state.doc.toString() : "";
}

function setCode(code) {
  if (!editorView) return;
  editorView.dispatch({
    changes: { from: 0, to: editorView.state.doc.length, insert: code },
  });
}

function resetCode() {
  if (!confirm("确定要重置代码吗？当前代码会丢失。")) return;
  setCode(getDefaultCode(currentLang));
  localStorage.removeItem(codeKey(problemId, currentLang));
  toast("已重置", "success");
}

// ============ 运行样例 ============
async function runCode() {
  if (!requireLogin()) return;

  const code = getCode();
  if (!code.trim()) { toast("请先写代码", "error"); return; }

  const btn = document.getElementById("runBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner spinner-dark"></span>运行中';

  showResult('<div class="loading-box" style="padding:30px 0"><div class="spinner spinner-dark"></div><span>正在运行…</span></div>');

  const res = await http.post("/api/run", { code, problem_id: problemId, language: currentLang }, true);

  btn.disabled = false;
  btn.textContent = "▶ 运行样例";

  if (res.code !== 200) {
    showResult(`<div class="empty-box"><div class="txt">${escapeHtml(res.message || "运行失败")}</div></div>`);
    return;
  }

  renderResult(res.data, true);
}

// ============ 提交判题 ============
async function submitCode() {
  if (!requireLogin()) return;

  const code = getCode();
  if (!code.trim()) { toast("请先写代码", "error"); return; }

  const btn = document.getElementById("submitBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>判题中';

  showResult('<div class="loading-box" style="padding:30px 0"><div class="spinner spinner-dark"></div><span>正在判题…</span></div>');

  const res = await http.post("/api/submit", { code, problem_id: problemId, language: currentLang }, true);

  btn.disabled = false;
  btn.textContent = "提交判题";

  if (res.code !== 200) {
    showResult(`<div class="empty-box"><div class="txt">${escapeHtml(res.message || "提交失败")}</div></div>`);
    return;
  }

  lastSubmissionId = res.data.submissionId;
  lastStatus = res.data.status;

  renderResult(res.data, false);

  // 更新题目状态
  if (res.data.status === "AC") {
    toast("🎉 通过！", "success");
    const u = Auth.getUser();
    if (u && problem && !problem.solved) {
      problem.solved = true;
    }
  }
}

// ============ 渲染结果 ============
function showResult(html) {
  document.getElementById("resultBody").innerHTML = html;
  document.getElementById("resultPanel").classList.add("show");
}

function closeResult() {
  document.getElementById("resultPanel").classList.remove("show");
}

function renderResult(data, isRun) {
  const status = data.status;
  const statusCls = `res-${status}`;
  const statusTextMap = {
    AC: "✅ 通过", WA: "❌ 答案错误", TLE: "⏱ 运行超时",
    RE: "💥 运行错误", CE: "🚫 编译错误", SE: "⚠️ 系统错误",
  };
  const statusText = statusTextMap[status] || status;

  let html = `
    <div class="res-status ${statusCls}">
      <span>${statusText}</span>
      <span style="font-weight:400;font-size:12.5px;opacity:.85">
        ${data.passCount}/${data.totalCount} 测试点 · ${data.runtime} ms
      </span>
    </div>
  `;

  // 错误信息
  if (data.errorMsg) {
    html += `<div class="io-label">详细信息</div>
      <div class="io-block" style="color:#fca5a5">${escapeHtml(data.errorMsg)}</div>`;
  }

  // 测试点详情
  if (data.detail && data.detail.length) {
    html += `<div class="io-label">测试点</div>`;
    html += data.detail.map(d => {
      const cls = d.status === "AC" ? "ok" : "fail";
      const icon = d.status === "AC" ? "✓" : "✕";
      let extra = "";
      if (d.input !== undefined) {
        extra = `
          <div class="io-label">输入</div><div class="io-block">${escapeHtml(d.input)}</div>
          <div class="io-label">期望输出</div><div class="io-block">${escapeHtml(d.expected)}</div>
          <div class="io-label">实际输出</div><div class="io-block" style="color:#fca5a5">${escapeHtml(d.actual)}</div>
        `;
      }
      if (d.message && d.status !== "AC") {
        extra = `<div class="io-block" style="color:#fca5a5">${escapeHtml(d.message)}</div>`;
      }
      return `
        <div class="case-item ${cls}">
          <span>${icon}</span>
          <span>测试点 ${d.index}${d.isSample ? "（样例）" : ""}</span>
          <span style="margin-left:auto;font-family:var(--mono)">${d.runtime} ms</span>
        </div>
        ${extra}
      `;
    }).join("");
  }

  // AI 提示
  if (!isRun && status !== "AC" && lastSubmissionId) {
    html += `<div style="margin-top:14px;padding:12px;background:#fdf6ec;border-radius:8px;border:1px solid #f3e0c7">
      <div style="font-size:12.5px;color:#92400e;margin-bottom:8px">💡 需要帮忙？让 AI 帮你分析哪里错了</div>
      <button class="btn btn-outline btn-sm" onclick="aiDebug()">🐛 让 AI 找 bug</button>
    </div>`;
  }

  if (!isRun && status === "AC" && lastSubmissionId) {
    html += `<div style="margin-top:14px;padding:12px;background:#f0fdf4;border-radius:8px;border:1px solid #bbf7d0">
      <div style="font-size:12.5px;color:#15803d;margin-bottom:8px">🎉 恭喜通过！想看看代码能怎么优化吗？</div>
      <button class="btn btn-outline btn-sm" onclick="aiReview()">⭐ AI 代码点评</button>
    </div>`;
  }

  showResult(html);
}

// ============ AI 助手 ============
function toggleAi(force) {
  const panel = document.getElementById("aiPanel");
  const show = typeof force === "boolean" ? force : !panel.classList.contains("show");
  panel.classList.toggle("show", show);
  if (show) document.getElementById("aiInput").focus();
}

function aiAppend(role, text) {
  const body = document.getElementById("aiBody");
  const hint = body.querySelector(".ai-hint");
  if (hint) hint.remove();

  const div = document.createElement("div");
  div.className = role === "user" ? "ai-msg-user" : "ai-msg-ai";
  div.innerHTML = role === "ai" ? renderMarkdown(text) : escapeHtml(text);
  body.appendChild(div);
  body.scrollTop = body.scrollHeight;

  // 记录到会话历史，供 AI 记忆上下文
  if (role === "user" || role === "ai") {
    // 后端约定 assistant 表示 AI 回复
    aiHistory.push({ role: role === "ai" ? "assistant" : "user", content: text });
    // 只保留最近 10 条，避免请求体过大
    if (aiHistory.length > 10) aiHistory = aiHistory.slice(-10);
  }
}

function aiAppendTyping() {
  const body = document.getElementById("aiBody");
  const div = document.createElement("div");
  div.className = "ai-msg-ai";
  div.innerHTML = `<span class="typing"><span></span><span></span><span></span></span>`;
  body.appendChild(div);
  body.scrollTop = body.scrollHeight;
  return div;
}

async function aiAction(fn, userText) {
  if (aiBusy) return;
  if (!requireLogin()) return;

  // 换用户时自动清空 AI 记忆
  ensureAiHistoryOwner();

  toggleAi(true);
  if (userText) aiAppend("user", userText);

  aiBusy = true;
  const typing = aiAppendTyping();

  try {
    await fn();
  } catch (e) {
    typing.remove();
    aiAppend("ai", "请求失败：" + e.message);
  } finally {
    aiBusy = false;
    const t = document.querySelector("#aiBody .typing");
    if (t) t.parentElement.remove();
  }
}

// ============ 清空对话（重置 AI 记忆） ============
function aiClear() {
  aiHistory = [];
  ensureAiHistoryOwner();
  document.getElementById("aiBody").innerHTML = `
    <div class="ai-hint">
      对话已清空，AI 忘记上文了。<br><br>
      · 点「讲思路」听解题方向<br>
      · 判题失败后点「找 bug」<br>
      · 通过后点「代码点评」
    </div>`;
  toast("已清空对话", "success");
}

async function aiExplain() {
  await aiAction(async () => {
    const res = await http.post("/api/ai/explain", {
      problem_id: problemId,
      question: "",
      history: aiHistory.slice(),
    }, true);
    const typing = document.querySelector("#aiBody .typing");
    if (typing) typing.parentElement.remove();
    if (res.code === 200) aiAppend("ai", res.data.answer);
    else aiAppend("ai", res.message || "AI 暂时无法回答");
  }, "请讲讲这道题的思路");
}

async function aiDebug() {
  if (!lastSubmissionId) {
    toast("请先提交一次代码", "error");
    return;
  }
  await aiAction(async () => {
    const res = await http.post("/api/ai/debug", {
      submission_id: lastSubmissionId,
    }, true);
    const typing = document.querySelector("#aiBody .typing");
    if (typing) typing.parentElement.remove();
    if (res.code === 200) aiAppend("ai", res.data.answer);
    else aiAppend("ai", res.message || "AI 暂时无法分析");
  }, "我的代码哪里错了？");
}

async function aiReview() {
  if (!lastSubmissionId) {
    toast("请先提交一次代码", "error");
    return;
  }
  await aiAction(async () => {
    const res = await http.post("/api/ai/review", {
      submission_id: lastSubmissionId,
    }, true);
    const typing = document.querySelector("#aiBody .typing");
    if (typing) typing.parentElement.remove();
    if (res.code === 200) aiAppend("ai", res.data.review);
    else aiAppend("ai", res.message || "AI 暂时无法点评");
  }, "帮我点评一下这段代码");
}

async function aiSend() {
  const input = document.getElementById("aiInput");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";

  await aiAction(async () => {
    const res = await http.post("/api/ai/explain", {
      problem_id: problemId,
      question: text,
      history: aiHistory.slice(),
    }, true);
    const typing = document.querySelector("#aiBody .typing");
    if (typing) typing.parentElement.remove();
    if (res.code === 200) aiAppend("ai", res.data.answer);
    else aiAppend("ai", res.message || "AI 暂时无法回答");
  }, text);
}

// 全局暴露给 HTML
window.toggleAi = toggleAi;
window.runCode = runCode;
window.submitCode = submitCode;
window.resetCode = resetCode;
window.closeResult = closeResult;
window.aiExplain = aiExplain;
window.aiDebug = aiDebug;
window.aiReview = aiReview;
window.aiSend = aiSend;
window.aiClear = aiClear;
window.switchLanguage = switchLanguage;
