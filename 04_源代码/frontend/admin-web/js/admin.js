
const AdminAuth = {
  getToken() { return localStorage.getItem("cj_admin_token") || ""; },
  setToken(t) { localStorage.setItem("cj_admin_token", t); },
  getInfo() { try { return JSON.parse(localStorage.getItem("cj_admin_info") || "null"); } catch { return null; } },
  setInfo(i) { localStorage.setItem("cj_admin_info", JSON.stringify(i)); },
  clear() { localStorage.removeItem("cj_admin_token"); localStorage.removeItem("cj_admin_info"); },
  isLogin() { return !!this.getToken(); },
};

async function request(path, options = {}) {
  const { method = "GET", data = null, auth = true } = options;
  const headers = { "Content-Type": "application/json" };
  if (auth) {
    const t = AdminAuth.getToken();
    if (t) headers["Authorization"] = `Bearer ${t}`;
  }
  const config = { method, headers };
  if (data) config.body = JSON.stringify(data);
  try {
    const res = await fetch(path, config);
    const json = await res.json().catch(() => ({}));
    if (res.status === 401) {
      AdminAuth.clear();
      toast("登录已过期", "error");
      setTimeout(() => (location.href = "/assets/admin/login.html"), 900);
      return { code: 401 };
    }
    return json;
  } catch (e) { return { code: 500, message: "网络异常" }; }
}

const http = {
  get: (p) => request(p),
  post: (p, d) => request(p, { method: "POST", data: d }),
  put: (p, d) => request(p, { method: "PUT", data: d }),
  del: (p) => request(p, { method: "DELETE" }),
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
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

/**
 * Markdown 渲染器（与用户端 common.js 保持一致）
 * 用于渲染 AI 生成的题解正文
 */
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
  html = html.replace(/(<li>[\s\S]*?<\/li>)/g, (m) => `<ul>${m}</ul>`);
  html = html.replace(/<\/ul>\s*<ul>/g, "");

  // 段落
  html = html.split(/\n{2,}/).map((block) => {
    const t = block.trim();
    if (/^<(h[2-4]|ul|ol|pre|blockquote)/.test(t)) return t;
    return `<p>${t.replace(/\n/g, "<br>")}</p>`;
  }).join("\n");

  return html;
}

function requireAdmin() {
  if (!AdminAuth.isLogin()) {
    toast("请先登录", "error");
    setTimeout(() => (location.href = "/assets/admin/login.html"), 800);
    return false;
  }
  return true;
}

function renderSidebar(active) {
  const box = document.getElementById("sidebar");
  if (!box) return;
  const info = AdminAuth.getInfo() || {};
  const menus = [
    { key: "dashboard", icon: "📊", label: "数据看板", href: "/assets/admin/index.html" },
    { key: "problems", icon: "📝", label: "题目管理", href: "/assets/admin/problems.html" },
    { key: "submissions", icon: "▶️", label: "提交记录", href: "/assets/admin/submissions.html" },
    { key: "users", icon: "👥", label: "用户管理", href: "/assets/admin/users.html" },
    { key: "ai", icon: "🤖", label: "AI 调用记录", href: "/assets/admin/ai-logs.html" },
  ];
  box.innerHTML = `
    <div class="sidebar-logo">
      <div class="ico">{"}</div>
      <span>CodeJudge 后台</span>
    </div>
    <nav class="sidebar-nav">
      ${menus.map(m => `<a href="${m.href}" class="${m.key === active ? "active" : ""}">
        <span>${m.icon}</span><span>${m.label}</span></a>`).join("")}
    </nav>
    <div class="sidebar-foot">
      <button onclick="logout()">⎋ 退出登录</button>
    </div>
  `;
}

function renderTopbar(title) {
  const box = document.getElementById("topbar");
  if (!box) return;
  const info = AdminAuth.getInfo() || {};
  box.innerHTML = `<h1>${escapeHtml(title)}</h1>
    <div class="um">👤 ${escapeHtml(info.nickname || info.username || "管理员")}</div>`;
}

function logout() {
  if (!confirm("确定退出登录吗？")) return;
  AdminAuth.clear();
  location.href = "/assets/admin/login.html";
}

function renderPager(total, cur, size, fn) {
  const pages = Math.ceil(total / size);
  const box = document.getElementById("pagination");
  if (!box || pages <= 1) { if (box) box.innerHTML = ""; return; }
  let html = `<button ${cur <= 1 ? "disabled" : ""} onclick="${fn}(${cur - 1})">上一页</button>`;
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - cur) <= 1) {
      html += `<button class="${i === cur ? "active" : ""}" onclick="${fn}(${i})">${i}</button>`;
    }
  }
  html += `<button ${cur >= pages ? "disabled" : ""} onclick="${fn}(${cur + 1})">下一页</button>`;
  box.innerHTML = html;
}
