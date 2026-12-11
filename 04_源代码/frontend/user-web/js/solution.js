/* ============ 题解详情页 ============ */

const solId = parseInt(new URLSearchParams(location.search).get("id") || "0");
let solution = null;

document.addEventListener("DOMContentLoaded", () => {
  renderNav("problems");
  if (!solId) {
    document.getElementById("solWrap").innerHTML =
      `<div class="empty-box"><div class="txt">题解不存在</div></div>`;
    return;
  }
  loadSolution();
});

async function loadSolution() {
  const res = await http.get(`/api/solutions/${solId}`, Auth.isLogin());
  if (res.code !== 200) {
    document.getElementById("solWrap").innerHTML =
      `<div class="empty-box"><div class="ico">⚠️</div><div class="txt">${escapeHtml(res.message || "题解不存在")}</div></div>`;
    return;
  }

  solution = res.data;
  const s = solution;
  const user = Auth.getUser();
  const isOwner = user && (user.id === s.userId || user.role === "admin");

  document.title = `${s.title} · CodeJudge`;

  const problemBadge = s.problem
    ? `<a class="sol-badge" href="/assets/user/problem.html?id=${s.problem.id}">
         📝 ${escapeHtml(s.problem.title)} · ${s.problem.difficulty}
       </a>`
    : "";

  document.getElementById("solWrap").innerHTML = `
    <article class="sol-card">
      ${problemBadge}
      <h1 class="sol-title">${escapeHtml(s.title)}</h1>

      <div class="sol-meta">
        <div class="sol-avatar">${s.author?.avatar || "😀"}</div>
        <div class="sol-author">
          <div class="sol-author-name">${escapeHtml(s.author?.nickname || "匿名")}</div>
          <div class="sol-time">发布于 ${formatTime(s.createTime)}</div>
        </div>
        <div class="sol-stats">
          <span>👁 ${s.viewCount}</span>
          <span>❤️ ${s.likeCount}</span>
        </div>
        ${isOwner ? `<button class="btn btn-outline btn-sm" style="color:var(--danger)" onclick="delSolution()">删除</button>` : ""}
      </div>

      <div class="sol-body md-body">${renderMarkdown(s.content || "")}</div>

      ${s.code ? `
        <div class="code-label">参考代码（${s.language}）</div>
        <div class="code-block"><pre>${escapeHtml(s.code)}</pre></div>
      ` : ""}

      <div class="sol-actions">
        <button class="like-btn ${s.liked ? "liked" : ""}" id="likeBtn" onclick="toggleLike()">
          <span class="ico">${s.liked ? "❤️" : "🤍"}</span>
          <span id="likeText">${s.liked ? "已赞" : "点赞"} ${s.likeCount}</span>
        </button>
      </div>
    </article>

    <section class="cm-section">
      <div class="cm-title">💬 评论</div>
      ${Auth.isLogin() ? `
        <div class="cm-form">
          <textarea id="commentInput" placeholder="说点什么…"></textarea>
          <div style="display:flex;justify-content:flex-end;margin-top:10px">
            <button class="btn btn-primary btn-sm" onclick="submitComment()">发表评论</button>
          </div>
        </div>
      ` : `<div style="padding:16px;background:var(--brand-50);border-radius:9px;text-align:center;font-size:13.5px;color:var(--text-secondary);margin-bottom:16px">
        <a href="/assets/user/login.html" style="color:var(--brand-700);font-weight:600">登录</a> 后参与评论
      </div>`}
      <div id="commentList" style="margin-top:18px">
        <div class="cm-loading">评论加载中…</div>
      </div>
    </section>
  `;

  // DOM 渲染完成后再加载评论（否则容器会被上面的 innerHTML 冲掉）
  bindCommentInput();
  loadComments();
}

async function toggleLike() {
  if (!Auth.isLogin()) {
    toast("请先登录", "error");
    setTimeout(() => (location.href = "/assets/user/login.html"), 900);
    return;
  }
  const res = await http.post(`/api/solutions/${solId}/like`, null, true);
  if (res.code === 200) {
    const btn = document.getElementById("likeBtn");
    const txt = document.getElementById("likeText");
    btn.classList.toggle("liked", res.data.liked);
    btn.querySelector(".ico").textContent = res.data.liked ? "❤️" : "🤍";
    txt.textContent = `${res.data.liked ? "已赞" : "点赞"} ${res.data.likeCount}`;
  }
}

async function delSolution() {
  if (!confirm("确定删除这篇题解吗？")) return;
  const res = await http.del(`/api/solutions/${solId}`, true);
  if (res.code === 200) {
    toast("删除成功", "success");
    setTimeout(() => (location.href = "/assets/user/solutions.html"), 600);
  } else {
    toast(res.message || "删除失败", "error");
  }
}

/**
 * 绑定评论输入框的快捷键
 * Ctrl+Enter / Cmd+Enter 快速发表
 */
function bindCommentInput() {
  const input = document.getElementById("commentInput");
  if (!input || input.dataset.bound) return;
  input.dataset.bound = "1";
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      submitComment();
    }
  });
}

async function loadComments() {
  const box = document.getElementById("commentList");
  if (!box) return;

  try {
    const res = await http.get(`/api/solutions/${solId}/comments`);
    if (res.code !== 200) {
      box.innerHTML = `<div class="cm-loading">评论加载失败</div>`;
      return;
    }

    if (!res.data || !res.data.length) {
      box.innerHTML = `<div class="cm-empty">
          <div class="ico">💭</div>
          <div class="txt">还没有评论，来抢沙发吧</div>
        </div>`;
      return;
    }

    const user = Auth.getUser();
    box.innerHTML = `<div class="cm-count">${res.data.length} 条评论</div>` + res.data.map(c => {
      const isOwner = user && (user.id === c.userId || user.role === "admin");
      return `
        <div class="cm-item">
          <div class="cm-avatar">${c.author?.avatar || "😀"}</div>
          <div class="cm-body">
            <div class="cm-head">
              <span class="cm-name">${escapeHtml(c.author?.nickname || "匿名")}</span>
              <span class="cm-time">${formatTime(c.createTime)}</span>
              ${isOwner ? `<span class="cm-del" onclick="delComment(${c.id})">删除</span>` : ""}
            </div>
            <div class="cm-content">${escapeHtml(c.content)}</div>
          </div>
        </div>
      `;
    }).join("");
  } catch (e) {
    box.innerHTML = `<div class="cm-loading">评论加载异常：${escapeHtml(e.message || "")}</div>`;
  }
}

async function submitComment() {
  const input = document.getElementById("commentInput");
  const content = input.value.trim();
  if (!content) { toast("请输入内容", "error"); return; }

  const btn = document.querySelector(".cm-form button");
  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>发表中'; }

  const res = await http.post(`/api/solutions/${solId}/comments`, { content }, true);

  if (btn) { btn.disabled = false; btn.textContent = "发表评论"; }

  if (res.code === 200) {
    input.value = "";
    toast("评论成功", "success");
    await loadComments();
    // 滚动到新评论
    const box = document.getElementById("commentList");
    if (box) box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else {
    toast(res.message || "评论失败", "error");
  }
}

async function delComment(id) {
  if (!confirm("确定删除这条评论吗？")) return;
  const res = await http.del(`/api/solution-comments/${id}`, true);
  if (res.code === 200) {
    toast("删除成功", "success");
    loadComments();
  }
}
