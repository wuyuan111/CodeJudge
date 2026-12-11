/* ============ CodeJudge 公共工具 ============ */

/**
 * 本地代码缓存管理
 * 缓存 key 格式：cj_code_{用户ID}_{题目ID}_{语言}
 *
 * 按用户隔离是核心设计：不同用户登录同一浏览器时，各自的代码草稿
 * 存放在不同的 key 下，互不可见。退出登录时不清除缓存，用户重新
 * 登录后仍可恢复自己的草稿。
 */
const CodeCache = {
  key(pid, lang) {
    const u = Auth.getUser();
    const uid = u ? (u.id || u.username || "guest") : "guest";
    return `cj_code_${uid}_${pid}_${lang}`;
  },

  get(pid, lang) { return localStorage.getItem(this.key(pid, lang)); },
  set(pid, lang, code) { localStorage.setItem(this.key(pid, lang), code); },
  remove(pid, lang) { localStorage.removeItem(this.key(pid, lang)); },

  /** 删除当前用户的全部代码缓存（用户主动清理草稿时用） */
  clearMine() {
    const u = Auth.getUser();
    const uid = u ? (u.id || u.username || "guest") : "guest";
    const prefix = `cj_code_${uid}_`;
    Object.keys(localStorage)
      .filter(k => k.startsWith(prefix))
      .forEach(k => localStorage.removeItem(k));
  },

  /** 删除所有用户的代码缓存（仅在需要彻底清理时使用） */
  clearAll() {
    Object.keys(localStorage)
      .filter(k => k.startsWith("cj_code_"))
      .forEach(k => localStorage.removeItem(k));
  },
};

const Auth = {
  getToken() { return localStorage.getItem("cj_token") || ""; },
  setToken(t) { localStorage.setItem("cj_token", t); },
  getUser() {
    try { return JSON.parse(localStorage.getItem("cj_user") || "null"); }
    catch { return null; }
  },
  setUser(u) {
    // 不清理代码缓存：缓存 key 已按用户隔离，各用户草稿互不可见，
    // 且同一用户重新登录后可恢复自己的草稿。
    localStorage.setItem("cj_user", JSON.stringify(u));
  },
  clear() {
    localStorage.removeItem("cj_token");
    localStorage.removeItem("cj_user");
  },
  isLogin() { return !!this.getToken(); },
};

async function api(path, options = {}) {
  const { method = "GET", data = null, auth = false } = options;
  const headers = { "Content-Type": "application/json" };
  if (auth) {
    const t = Auth.getToken();
    if (t) headers["Authorization"] = `Bearer ${t}`;
  }
  const config = { method, headers };
  if (data) config.body = JSON.stringify(data);

  try {
    const res = await fetch(path, config);
    const json = await res.json().catch(() => ({}));
    if (res.status === 401) {
      Auth.clear();
      toast("登录已过期", "error");
      setTimeout(() => (location.href = "/assets/user/login.html"), 900);
      return { code: 401 };
    }
    return json;
  } catch (e) {
    console.error(e);
    return { code: 500, message: "网络异常" };
  }
}

const http = {
  get: (p, auth = false) => api(p, { auth }),
  post: (p, d, auth = false) => api(p, { method: "POST", data: d, auth }),
  put: (p, d, auth = false) => api(p, { method: "PUT", data: d, auth }),
  del: (p, auth = false) => api(p, { method: "DELETE", auth }),
};

function toast(msg, type = "info", duration = 2400) {
  const box = document.getElementById("toastContainer");
  if (!box) return;
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; setTimeout(() => el.remove(), 300); }, duration);
}

function escapeHtml(s) {
  if (s === null || s === undefined) return "";
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function formatTime(str) {
  if (!str) return "";
  const d = new Date(str.replace(/-/g, "/"));
  if (isNaN(d)) return str;
  const now = new Date();
  const diff = (now - d) / 1000;
  if (diff < 60) return "刚刚";
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
  if (diff < 604800) return `${Math.floor(diff / 86400)} 天前`;
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/* Markdown 渲染 */
function renderMarkdown(text) {
  if (!text) return "";
  let html = escapeHtml(text);

  // 代码块
  html = html.replace(/(?:```|~~~)(\w*)\n?([\s\S]*?)(?:```|~~~)/g, (m, lang, code) =>
    `<pre class="md-pre"><code>${code.trim()}</code></pre>`);

  // 标题
  html = html.replace(/^### (.+)$/gm, "<h4>$1</h4>");
  html = html.replace(/^## (.+)$/gm, "<h3>$1</h3>");
  html = html.replace(/^# (.+)$/gm, "<h2>$1</h2>");

  // 引用
  html = html.replace(/^&gt; (.+)$/gm, "<blockquote>$1</blockquote>");

  // 加粗、斜体、行内代码
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, "<em>$1</em>");
  html = html.replace(/`([^`\n]+)`/g, "<code>$1</code>");

  // 列表
  html = html.replace(/^[-*] (.+)$/gm, "<li>$1</li>");
  html = html.replace(/^\d+\. (.+)$/gm, "<li>$1</li>");
  html = html.replace(/(<li>[\s\S]*?<\/li>)/g, m => `<ul>${m}</ul>`);
  html = html.replace(/<\/ul>\s*<ul>/g, "");

  // 段落
  html = html.split(/\n{2,}/).map(block => {
    const t = block.trim();
    if (/^<(h[2-4]|ul|ol|pre|blockquote)/.test(t)) return t;
    return `<p>${t.replace(/\n/g, "<br>")}</p>`;
  }).join("\n");

  return html;
}

/* 导航渲染 */
function renderNav(active = "home") {
  const box = document.getElementById("navRight");
  if (box) {
    if (Auth.isLogin()) {
      const u = Auth.getUser() || {};
      // 管理员：显示后台入口，不显示「开始刷题」
      const isAdmin = u.role === "admin";
      box.innerHTML = `
        ${isAdmin
          ? `<a href="/admin" class="btn btn-primary btn-sm">⚙️ 进入后台</a>`
          : `<a href="/assets/user/problems.html" class="btn btn-primary btn-sm">开始刷题</a>`}
        <div class="user-chip" onclick="location.href='/assets/user/profile.html'">
          <span class="user-avatar">${u.avatar || "😀"}</span>
          <span>${escapeHtml(u.nickname || u.username)}</span>
        </div>
        <button class="btn btn-ghost btn-sm" onclick="doLogout()">退出</button>
      `;
    } else {
      box.innerHTML = `
        <a href="/assets/user/login.html" class="btn btn-ghost btn-sm">登录</a>
        <a href="/assets/user/register.html" class="btn btn-primary btn-sm">注册</a>
      `;
    }
  }
  document.querySelectorAll(".nav-tab").forEach(t => {
    t.classList.toggle("active", t.dataset.nav === active);
  });
}

function doLogout() {
  if (!confirm("确定退出登录吗？")) return;
  Auth.clear();
  toast("已退出", "success");
  setTimeout(() => (location.href = "/assets/user/index.html"), 500);
}

function requireLogin() {
  if (!Auth.isLogin()) {
    toast("请先登录", "error");
    setTimeout(() => {
      location.href = `/assets/user/login.html?redirect=${encodeURIComponent(location.pathname + location.search)}`;
    }, 900);
    return false;
  }
  return true;
}

/* 难度样式 */
function diffClass(d) {
  return d === "简单" ? "diff-简单" : d === "中等" ? "diff-中等" : "diff-困难";
}

function statusText(s) {
  const map = {
    AC: "通过", WA: "答案错误", TLE: "运行超时", RE: "运行错误", CE: "编译错误",
  };
  return map[s] || s;
}
