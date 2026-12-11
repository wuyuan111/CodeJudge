/* ============ 首页逻辑 ============ */

document.addEventListener("DOMContentLoaded", () => {
  renderNav("home");
  loadProblems();
  loadLeaderboard();
});

async function loadProblems() {
  const box = document.getElementById("problemList");
  const res = await http.get("/api/problems?page=1&size=8", Auth.isLogin());

  if (res.code !== 200) {
    box.innerHTML = `<div class="empty-box"><div class="ico">⚠️</div><div class="txt">加载失败</div></div>`;
    return;
  }

  const list = res.data.list || [];
  document.getElementById("statProblems").textContent = res.data.total;

  // 统计提交数（用题目提交数之和近似）
  const totalSub = list.reduce((s, p) => s + (p.submitCount || 0), 0);
  document.getElementById("statSubmissions").textContent = totalSub;

  if (!list.length) {
    box.innerHTML = `<div class="empty-box"><div class="ico">📝</div><div class="txt">暂无题目</div></div>`;
    return;
  }

  box.innerHTML = list.map(p => `
    <div class="problem-item" onclick="location.href='/assets/user/problem.html?id=${p.id}'">
      <span class="pi-status">${p.solved ? "✅" : "⚪"}</span>
      <span class="pi-title">${p.id}. ${escapeHtml(p.title)}</span>
      <span class="pi-meta">
        <span class="diff ${diffClass(p.difficulty)}">${p.difficulty}</span>
        <span>${p.submitCount > 0 ? "通过率 " + p.acceptRate + "%" : "暂无提交"}</span>
      </span>
    </div>
  `).join("");
}

async function loadLeaderboard() {
  const box = document.getElementById("rankList");
  const res = await http.get("/api/leaderboard?limit=5");

  if (res.code !== 200 || !res.data.length) {
    box.innerHTML = `<div style="font-size:12.5px;color:var(--text-muted)">暂无数据</div>`;
    return;
  }

  document.getElementById("statUsers").textContent = res.data.length >= 5 ? "4+" : res.data.length;

  box.innerHTML = res.data.map((u, i) => {
    const rankCls = i === 0 ? "top1" : i === 1 ? "top2" : i === 2 ? "top3" : "";
    return `
      <div class="rank-item">
        <span class="rank-num ${rankCls}">${i + 1}</span>
        <span class="rank-avatar">${u.avatar || "😀"}</span>
        <span class="rank-name">${escapeHtml(u.nickname)}</span>
        <span class="rank-score">${u.solvedCount}</span>
      </div>
    `;
  }).join("");
}
