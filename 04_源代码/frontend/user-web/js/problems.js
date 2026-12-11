/* ============ 题库列表 ============ */

const state = {
  page: 1,
  size: 20,
  difficulty: "",
  tag: "",
  keyword: "",
  total: 0,
};

document.addEventListener("DOMContentLoaded", () => {
  renderNav("problems");
  loadTags();
  loadProblems();
  bindEvents();
});

function bindEvents() {
  // 搜索
  let timer = null;
  document.getElementById("searchInput").addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.keyword = e.target.value.trim();
      state.page = 1;
      loadProblems();
    }, 350);
  });

  // 难度
  document.querySelectorAll("[data-diff]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.difficulty = btn.dataset.diff;
      state.page = 1;
      document.querySelectorAll("[data-diff]").forEach(b => b.classList.toggle("active", b === btn));
      loadProblems();
    });
  });
}

async function loadTags() {
  const res = await http.get("/api/tags");
  if (res.code !== 200) return;

  const bar = document.getElementById("tagBar");
  bar.innerHTML = `<button class="filter-chip active" data-tag="">全部</button>` +
    res.data.map(t => `<button class="filter-chip" data-tag="${escapeHtml(t.name)}">${escapeHtml(t.name)}</button>`).join("");

  bar.querySelectorAll("[data-tag]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.tag = btn.dataset.tag;
      state.page = 1;
      bar.querySelectorAll("[data-tag]").forEach(b => b.classList.toggle("active", b === btn));
      loadProblems();
    });
  });
}

async function loadProblems() {
  const box = document.getElementById("problemList");
  box.innerHTML = `<div class="loading-box"><div class="spinner spinner-dark"></div><span>加载中…</span></div>`;

  const qs = new URLSearchParams({ page: state.page, size: state.size });
  if (state.difficulty) qs.set("difficulty", state.difficulty);
  if (state.tag) qs.set("tag", state.tag);
  if (state.keyword) qs.set("keyword", state.keyword);

  const res = await http.get(`/api/problems?${qs}`, Auth.isLogin());

  if (res.code !== 200) {
    box.innerHTML = `<div class="empty-box"><div class="ico">⚠️</div><div class="txt">加载失败</div></div>`;
    return;
  }

  state.total = res.data.total;
  const list = res.data.list || [];

  if (!list.length) {
    box.innerHTML = `<div class="empty-box"><div class="ico">🔍</div><div class="txt">没有找到匹配的题目</div></div>`;
    document.getElementById("pager").innerHTML = "";
    return;
  }

  box.innerHTML = list.map(p => `
    <div class="pt-row" onclick="location.href='/assets/user/problem.html?id=${p.id}'">
      <span class="pt-solved">${p.solved ? "✅" : "⚪"}</span>
      <div>
        <div class="pt-title">${p.id}. ${escapeHtml(p.title)}</div>
        ${p.tags.length ? `<div class="pt-tags">${p.tags.slice(0, 3).map(t => `<span class="pt-tag">${escapeHtml(t)}</span>`).join("")}</div>` : ""}
      </div>
      <span><span class="diff ${diffClass(p.difficulty)}">${p.difficulty}</span></span>
      <span class="pt-rate">${p.submitCount > 0 ? p.acceptRate + "%" : "-"}</span>
      <span class="pt-rate">${p.submitCount || 0}</span>
    </div>
  `).join("");

  renderPager();
}

function renderPager() {
  const pages = Math.ceil(state.total / state.size);
  const box = document.getElementById("pager");
  if (pages <= 1) { box.innerHTML = ""; return; }

  let html = `<button ${state.page <= 1 ? "disabled" : ""} onclick="goPage(${state.page - 1})">上一页</button>`;
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - state.page) <= 1) {
      html += `<button class="${i === state.page ? "active" : ""}" onclick="goPage(${i})">${i}</button>`;
    } else if (Math.abs(i - state.page) === 2) {
      html += `<span style="color:var(--text-muted)">…</span>`;
    }
  }
  html += `<button ${state.page >= pages ? "disabled" : ""} onclick="goPage(${state.page + 1})">下一页</button>`;
  box.innerHTML = html;
}

function goPage(p) {
  state.page = p;
  loadProblems();
  window.scrollTo({ top: 0, behavior: "smooth" });
}
