// 사이트가 하위 경로에 있을 때의 접두어 (build.py의 SITE_BASE)
const BASE = document.body.dataset.base || "";

// 공통 도우미: 같은 그룹 버튼 중 하나만 눌린 상태로
function pressOnly(container, selector, btn) {
  container.querySelectorAll(selector).forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
}

// 브리핑 화면: 날짜 선택, 키보드 ←/→ 이동
(function () {
  const pick = document.querySelector("[data-date-pick]");
  if (pick) {
    pick.addEventListener("change", async () => {
      const want = pick.value;
      if (!want) return;
      try {
        const dates = await (await fetch(BASE + "/dates.json")).json();
        // 고른 날짜에 브리핑이 없으면 그 이전 가장 가까운 날짜로
        let target = dates[0];
        for (const d of dates) { if (d <= want) target = d; else break; }
        location.href = `${BASE}/d/${target}/`;
      } catch (e) {
        location.href = `${BASE}/d/${want}/`;
      }
    });
  }
  const prev = document.querySelector("[data-prev]");
  const next = document.querySelector("[data-next]");
  if (prev || next) {
    document.addEventListener("keydown", (e) => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.target.closest("input, textarea, select")) return;
      if (e.key === "ArrowLeft" && prev) location.href = prev.href;
      if (e.key === "ArrowRight" && next) location.href = next.href;
    });
  }
})();

// 분야별 화면: 지역·영향경로 필터
(function () {
  const bar = document.querySelector("[data-filters]");
  const list = document.querySelector("[data-rows]");
  if (!bar || !list) return;
  const state = { region: "", path: "" };
  const rows = Array.from(list.querySelectorAll(".row"));
  const groups = Array.from(list.querySelectorAll("[data-group]"));
  const months = Array.from(list.querySelectorAll("[data-month]"));
  const countEl = bar.querySelector("[data-count]");
  const emptyEl = document.querySelector("[data-empty]");

  function apply() {
    let n = 0;
    rows.forEach((r) => {
      const ok = (!state.region || r.dataset.region === state.region) &&
                 (!state.path || r.dataset.path === state.path);
      r.hidden = !ok;
      if (ok) n++;
    });
    groups.forEach((g) => { g.hidden = !g.querySelector(".row:not([hidden])"); });
    // 월 구분선: 다음 월 구분선 전까지 보이는 묶음이 없으면 숨김
    months.forEach((m) => {
      let el = m.nextElementSibling, any = false;
      while (el && !el.hasAttribute("data-month")) { if (!el.hidden) { any = true; break; } el = el.nextElementSibling; }
      m.hidden = !any;
    });
    countEl.textContent = n;
    if (emptyEl) emptyEl.hidden = n > 0;
  }

  bar.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-filter]");
    if (!btn) return;
    const key = btn.dataset.filter;
    state[key] = btn.dataset.value;
    pressOnly(bar, `button[data-filter="${key}"]`, btn);
    apply();
  });
})();

// 이슈 흐름 화면: 이름 찾기, 분야 필터, 정렬
(function () {
  const input = document.querySelector("[data-issue-search]");
  const list = document.querySelector("[data-issue-list]");
  const bar = document.querySelector("[data-issue-filters]");
  if (!input || !list) return;
  const items = Array.from(list.children);
  const emptyEl = document.querySelector("[data-empty]");
  const state = { q: "", field: "" };
  const norm = (s) => s.toLowerCase().replace(/\s+/g, "");

  function apply() {
    let n = 0;
    items.forEach((li) => {
      const ok = (!state.q || norm(li.dataset.text).includes(state.q)) &&
                 (!state.field || li.dataset.field === state.field);
      li.hidden = !ok;
      if (ok) n++;
    });
    if (emptyEl) emptyEl.hidden = n > 0;
  }

  input.addEventListener("input", () => { state.q = norm(input.value.trim()); apply(); });

  if (bar) {
    bar.addEventListener("click", (e) => {
      const f = e.target.closest("button[data-filter]");
      if (f) {
        state.field = f.dataset.value;
        pressOnly(bar, "button[data-filter]", f);
        apply();
        return;
      }
      const s = e.target.closest("button[data-sort]");
      if (s) {
        pressOnly(bar, "button[data-sort]", s);
        const key = s.dataset.sort;
        const sorted = items.slice().sort((a, b) =>
          key === "n"
            ? (b.dataset.n - a.dataset.n) || b.dataset.last.localeCompare(a.dataset.last)
            : b.dataset.last.localeCompare(a.dataset.last) || (b.dataset.n - a.dataset.n));
        sorted.forEach((li) => list.appendChild(li));
      }
    });
  }
})();

// 맨 위로 버튼
(function () {
  const btn = document.querySelector("[data-to-top]");
  if (!btn) return;
  const onScroll = () => { btn.hidden = window.scrollY < 700; };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
  btn.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
})();

// 막대그래프 툴팁 (마우스·키보드 포커스)
(function () {
  const targets = document.querySelectorAll("[data-tip]");
  if (!targets.length) return;
  const tip = document.createElement("div");
  tip.className = "tooltip";
  tip.hidden = true;
  document.body.appendChild(tip);
  function show(el, x, y) {
    tip.textContent = el.dataset.tip;
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    const left = Math.min(Math.max(8, x - r.width / 2), window.innerWidth - r.width - 8);
    tip.style.left = left + "px";
    tip.style.top = Math.max(8, y - r.height - 10) + "px";
  }
  targets.forEach((el) => {
    el.addEventListener("mousemove", (e) => show(el, e.clientX, e.clientY));
    el.addEventListener("mouseleave", () => { tip.hidden = true; });
    el.addEventListener("focus", () => { const r = el.getBoundingClientRect(); show(el, r.left + r.width / 2, r.top); });
    el.addEventListener("blur", () => { tip.hidden = true; });
  });
})();