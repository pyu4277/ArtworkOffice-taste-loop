/* 발표자료 편집 화면 — 나타나는 효과(E_anim): 쪽이 열리면 무대의 덩어리가 시간에 따라 차례로 은은하게 나타난다(PPT 의 나타내기 애니메이션)
   붙는 곳: 화면 틀의 창구 window.DeckApp(app/README.md) — 나무 마디 all.anim · 저장소 store("anim") · 이벤트 keys · show · step · replay · beforeprint · afterprint
   모듈끼리의 약속(화면틀수정 지시 V002 0절)
     움직임은 opacity · transform · clip-path 의 Web Animations 만 씀 — translate 속성 · left · top 은 건드리지 않음
     꺼진 정보 항목(hidden) · 보이지 않는 요소는 차례에 넣지 않음 · 쪽 파일은 고치지 않음
   흔적: 움직이는 동안만 요소에 data-an-u(인쇄 때 다 나타난 모습으로 되돌릴 속성) · data-an-b(덩어리 번호) · --an-o(원래 불투명도가 1 이 아닐 때)를 붙이고 끝나면 지움
   차례 정하기 — 무대에 그려진 자리로 정함(쪽 파일에 data-step 이 있으면 그 값이 먼저)
     0 틀(위 띠 · 교시 탭 · 번호 상자 · 쪽 제목 · 쪽 번호 · 위 띠 정보)과 바탕(장식 그림 · 쪽의 큰 면)은 쪽이 열릴 때 함께 보임
     1 상자 안에 든 요소는 그 상자와 한 묶음 · 맞닿아 쌓인 같은 폭의 상자와 서로 겹친 상자도 한 묶음
     2 작은 장식(점 · 고리 · 화살 · 가는 선)은 곁에 있는 묶음 가운데 뒤의 것과 함께 · 무대 전체를 덮는 연결선 그림은 곁의 뒤 덩어리 맨 앞
     3 띠(과정 이름 띠 · 목차 띠 · 요지 띠) → 제목(표지 제목 · 교시 제목 · 목차 제목 · 그림판 막대) → 나머지는 읽는 순서(위에서 아래, 같은 높이면 왼쪽부터)
     4 무대가 세로로 둘로 갈리면 왼쪽 단을 다 읽고 오른쪽 단 · 같은 줄에 나란한 상자는 한 덩어리로 왼쪽부터 짧은 틈 · 짧은 줄이 이어진 목록도 한 덩어리
     5 표 머리와 그 머리가 덮는 열은 한 덩어리 · 큰 덩어리 하나가 안에 상자 여럿을 품으면 그 상자들을 왼쪽부터 짧은 틈으로 · 덩어리가 8개를 넘으면 이웃한 작은 덩어리끼리 묶음
     6 data-step="n": 값이 같은 묶음끼리 한 덩어리 · 값이 없는 묶음은 앞 묶음의 값을 이음 · 0 은 틀과 함께 */
(function () {
  "use strict";
  var A = window.DeckApp, doc = document;
  if (!A || !A.tree || typeof A.tree.add !== "function" || typeof A.store !== "function" || typeof A.on !== "function") return;
  var CAN = typeof Element !== "undefined" && typeof Element.prototype.animate === "function";   // Web Animations 가 없는 브라우저는 효과 없이 모두 보임

  /* ── 값 ─────────────────────────────────────────── */
  var VALS = {
    on: [{ v: "on", label: "켬" }, { v: "off", label: "끔" }],
    kind: [{ v: "fade", label: "은은하게 나타남", short: "은은하게" },
           { v: "rise", label: "아래에서 떠오름", short: "떠오름" },
           { v: "wipe", label: "옆에서 닦아 냄", short: "닦아 냄" },
           { v: "zoom", label: "조금 커지며 나타남", short: "커지며" }],
    speed: [{ v: "fast", label: "빠르게", hint: "0.4초" }, { v: "normal", label: "보통", hint: "0.55초" }, { v: "slow", label: "천천히", hint: "0.7초" }],
    gap: [{ v: "short", label: "짧게", hint: "0.15초" }, { v: "normal", label: "보통", hint: "0.25초" }, { v: "long", label: "길게", hint: "0.35초" }],
    mode: [{ v: "auto", label: "시간에 따라 스스로" }, { v: "step", label: "누를 때마다" }],
    motion: [{ v: "pc", label: "PC 설정 따름" }, { v: "always", label: "늘 움직임" }]
  };
  var NAMES = { on: "켜고 끄기", kind: "효과 꼴", speed: "빠르기", gap: "덩어리 사이 틈", mode: "나아가는 방식", motion: "움직임" };
  var ORDER = ["on", "kind", "speed", "gap", "mode", "motion"];
  var DEF = { on: "on", kind: "fade", speed: "normal", gap: "normal", mode: "auto", motion: "pc" };
  var PAGE_KEYS = ["on", "kind", "speed", "gap", "mode"];          // 「이 쪽만」으로 달리할 수 있는 값(움직임은 PC 에 따른 값이라 모든 쪽에 같게)
  var DUR = { fast: 400, normal: 550, slow: 700 }, GAP = { short: 150, normal: 250, long: 350 }, LIMIT = { fast: 3200, normal: 4000, slow: 4000 };
  var EASE = "cubic-bezier(.25,.6,.3,1)", SAFE = 3000, RISE = 18, ZOOM = 0.97, MAXB = 8, WIPE_PAD = 40;

  function ok(k, v) { return Boolean(VALS[k]) && VALS[k].some(function (x) { return x.v === v; }); }
  function clean(o) {
    var out = { g: {}, p: {} };
    if (o && typeof o.g === "object" && o.g) ORDER.forEach(function (k) { if (ok(k, o.g[k]) && o.g[k] !== DEF[k]) out.g[k] = o.g[k]; });
    if (o && typeof o.p === "object" && o.p) Object.keys(o.p).forEach(function (id) {
      var src = o.p[id];
      if (!A.data.pages[id] || !src || typeof src !== "object") return;
      var t = {};
      PAGE_KEYS.forEach(function (k) { if (ok(k, src[k])) t[k] = src[k]; });
      if (Object.keys(t).length) out.p[id] = t;
    });
    return out;
  }
  var st = A.store("anim", { initial: { g: {}, p: {} }, clean: clean });
  var pv = null;           // 값 목록에 마우스를 올린 동안의 미리 보기 {key, v, scope, page} — 저장하지 않음
  function val(k, id, c) {
    if (pv && pv.key === k && (k === "motion" || pv.scope === "global" || pv.page === id)) return pv.v;
    c = c || st.get();
    if (k !== "motion" && c.p[id] && c.p[id][k] !== undefined) return c.p[id][k];
    return c.g[k] !== undefined ? c.g[k] : DEF[k];
  }
  function reduced() { try { return typeof A.reduced === "function" ? A.reduced() : window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } }

  /* ── 차례 정하기 ──────────────────────────────────── */
  var FRAME_SEL = ".a-topband,.a-project-rule,.a-project,.a-tabs,.a-tab,.a-numbox,.a-title,.e-slot,.a-pageno-tab,.a-pageno";
  var BAND_SEL = ".a-cover-band,.a-index-band,.a-pill";
  var TITLE_SEL = ".a-cover-title,.a-part-title,.a-index-title,.a-titlebar";
  var SKIP_SEL = ".e-glow,script,style,template";
  var SW = 1920, SH = 1080, SA = SW * SH;

  function box(l, t, w, h) { w = Math.max(1, w); h = Math.max(1, h); return { l: l, t: t, w: w, h: h, r: l + w, b: t + h, a: w * h }; }
  function union(list) {
    var l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    list.forEach(function (g) { l = Math.min(l, g.l); t = Math.min(t, g.t); r = Math.max(r, g.r); b = Math.max(b, g.b); });
    return box(l, t, r - l, b - t);
  }
  function inter(a, b) { var w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t); return w > 0 && h > 0 ? w * h : 0; }
  function dist(a, b) { var dx = Math.max(0, a.l - b.r, b.l - a.r), dy = Math.max(0, a.t - b.b, b.t - a.b); return Math.max(dx, dy); }
  function vOver(a, b) { return Math.max(0, Math.min(a.b, b.b) - Math.max(a.t, b.t)); }
  function hOver(a, b) { return Math.max(0, Math.min(a.r, b.r) - Math.max(a.l, b.l)); }
  function shown(el) {
    if (el.hidden) return false;
    var cs = getComputedStyle(el);
    return cs.display !== "none" && cs.visibility !== "hidden" && parseFloat(cs.opacity) > 0;
  }
  function sig(el) { return String(el.getAttribute("class") || "").split(/\s+/).filter(function (c) { return c && !/^(abs|v|vv|vl|vr|g)$/.test(c); }).join(" "); }

  function plan(id) {
    var stage = A.stage(id);
    if (!stage) return null;
    var sr = stage.getBoundingClientRect(), k = sr.width / SW;
    if (!k) return null;
    function geo(el) {
      var r = el.getBoundingClientRect();
      if (el instanceof SVGSVGElement && r.width * r.height > 0.5 * sr.width * sr.height) {     // 무대 전체를 덮는 연결선 그림 — 그린 선의 자리로
        try { var bb = el.getBBox(); if (bb.width || bb.height) return box(bb.x, bb.y, bb.width, bb.height); } catch (e) { /* 아래로 */ }
      }
      return box((r.left - sr.left) / k, (r.top - sr.top) / k, r.width / k, r.height / k);
    }
    /* 무대 바로 아래의 요소(양식 B 구간의 그릇은 열어서) */
    var items = [], idx = 0;
    (function take(list) {
      Array.prototype.forEach.call(list, function (el) {
        if (el.matches(SKIP_SEL)) return;
        if (el.classList.contains("fB--in")) { take(el.children); return; }
        if (!el.classList.contains("abs") && /(^|\s)pk-/.test(el.getAttribute("class") || "")) return;     // 고른 항목 모듈의 손잡이 · 테두리
        items.push({ el: el, i: idx++ });
      });
    })(stage.children);
    var frame = [], bg = [], live = [];
    items.forEach(function (it) {
      if (it.el.matches(FRAME_SEL)) { frame.push(it); return; }
      if (!shown(it.el)) return;
      it.g = geo(it.el);
      it.text = Boolean(it.el.textContent.trim());
      it.overlay = it.el instanceof SVGSVGElement && it.el.getBoundingClientRect().width * it.el.getBoundingClientRect().height > 0.5 * sr.width * sr.height;
      if (it.el.matches(".a-art") || (!it.text && !it.overlay && it.g.a >= 0.4 * SA)) { it.bg = true; bg.push(it); return; }
      live.push(it);
    });
    /* 바탕과 같은 자리의 면 · 바탕에 붙은 가는 선도 바탕 */
    var grew = true;
    while (grew) {
      grew = false;
      live = live.filter(function (it) {
        if (it.text || it.overlay) return true;
        var twin = bg.some(function (b) { var x = inter(it.g, b.g); return x >= 0.85 * it.g.a && x >= 0.85 * b.g.a; });
        var edge = Math.min(it.g.w, it.g.h) <= 16 && bg.some(function (b) { return dist(it.g, b.g) <= 6 && inter(it.g, b.g) <= 0.5 * it.g.a; });   // 바탕 둘레의 선(바탕 안쪽의 선 · 화살은 제 묶음으로)
        if (twin || edge) { it.bg = true; bg.push(it); grew = true; return false; }
        return true;
      });
    }
    /* 상자 안에 든 요소 → 그 상자의 아래 */
    var solid = live.filter(function (it) { return !it.overlay; });
    solid.forEach(function (e) {
      var best = null;
      solid.forEach(function (c) {
        if (c === e) return;
        var x = inter(e.g, c.g);
        var inside = c.g.a > e.g.a * 1.02 && x >= 0.8 * e.g.a;
        var twin = Math.abs(c.g.a - e.g.a) <= 0.02 * e.g.a && x >= 0.9 * e.g.a && c.i < e.i;
        if ((inside || twin) && (!best || c.g.a < best.g.a)) best = c;
      });
      e.up = best;
    });
    solid.forEach(function (e) { e.kids = []; });
    solid.forEach(function (e) { if (e.up) e.up.kids.push(e); });
    function flat(n) { var out = [n]; n.kids.forEach(function (c) { out = out.concat(flat(c)); }); return out; }
    var roots = solid.filter(function (e) { return !e.up; });
    var conns = live.filter(function (it) { return it.overlay; });
    var units = [];
    roots.forEach(function (r) {
      var all = flat(r), g = union(all.map(function (x) { return x.g; })), text = all.some(function (x) { return x.text; });
      if (!text && (g.a < 0.008 * SA || Math.min(g.w, g.h) <= 16)) { conns.push({ el: r.el, g: g, small: true, els: all.map(function (x) { return x.el; }) }); return; }
      units.push(mkUnit([{ els: all.map(function (x) { return x.el; }), g: g, node: r }], r));
    });
    function mkUnit(parts, head) {
      var els = [];
      parts.forEach(function (p) { els = els.concat(p.els); });
      var rank = els.some(function (el) { return el.matches(BAND_SEL); }) ? 1 : els.some(function (el) { return el.matches(TITLE_SEL); }) ? 2 : 3;
      return { parts: parts, g: union(parts.map(function (p) { return p.g; })), rank: rank, sig: head ? sig(head.el || head) : sig(els[0]), th: els.every(function (el) { return el.matches(".a-th"); }) };
    }
    function joinAll(list) { var ps = []; list.forEach(function (u) { ps = ps.concat(u.parts); }); return ps; }
    function asOne(u) { var els = []; u.parts.forEach(function (p) { els = els.concat(p.els); }); return { els: els, g: u.g }; }

    /* 큰 덩어리 하나(무대의 35 % 이상)가 안쪽 구조로만 짜였으면 그 안쪽 칸들로 나눔(조작판 등) */
    function kidsOf(el) { return Array.prototype.filter.call(el.children, function (c) { return !c.matches(SKIP_SEL) && shown(c) && geo(c).a > 4; }); }
    function layout(el, depth) {
      var out = [], ga = geo(el).a;
      kidsOf(el).forEach(function (c) {
        if (depth < 3 && geo(c).a >= 0.6 * ga && kidsOf(c).length >= 2) out = out.concat(layout(c, depth + 1)); else out.push(c);
      });
      return out;
    }
    units = units.reduce(function (acc, u) {
      var p = u.parts[0], el = p.node && p.node.el;
      if (u.parts.length === 1 && p.node && !p.node.kids.length && u.g.a >= 0.35 * SA && u.rank === 3) {
        var ks = layout(el, 0);
        if (ks.length <= 8 && ks.filter(function (c) { return !/^(P|SPAN|B|I|EM|STRONG|BR|SMALL)$/.test(c.tagName); }).length >= 2) {   // 글 줄만 든 상자(목록) · 줄이 많은 표는 나누지 않음
          ks.forEach(function (c) { var nu = mkUnit([{ els: [c], g: geo(c) }], c); nu.ex = el; acc.push(nu); }); return acc;
        }
      }
      acc.push(u); return acc;
    }, []);

    /* 서로 겹친 상자(이름 탭과 상자 등)는 한 묶음 · 맞닿아 쌓인 같은 폭의 상자도 한 묶음 */
    function mergePass(test, how) {
      var changed = true;
      while (changed) {
        changed = false;
        for (var i = 0; i < units.length && !changed; i++) for (var j = 0; j < units.length && !changed; j++) {
          if (i === j || units[i].rank !== 3 || units[j].rank !== 3) continue;
          if (test(units[i], units[j])) {
            var a = units[i], b = units[j];
            var m = how(a, b);
            units = units.filter(function (x) { return x !== a && x !== b; });
            units.push(m); changed = true;
          }
        }
      }
    }
    mergePass(function (a, b) { return !(a.ex && a.ex === b.ex) && a.g.t <= b.g.t && inter(a.g, b.g) >= 0.3 * Math.min(a.g.a, b.g.a); },   // 한 상자에서 나눈 칸끼리는 빈 자리로만 겹치므로 묶지 않음
      function (a, b) { var one = asOne(a), two = asOne(b); return mkUnit([{ els: one.els.concat(two.els), g: union([a.g, b.g]) }]); });
    mergePass(function (a, b) { var gp = b.g.t - a.g.b; return gp >= -8 && gp <= 3 && Math.abs(a.g.l - b.g.l) <= 8 && Math.abs(a.g.r - b.g.r) <= 8; },
      function (a, b) { var u = mkUnit(a.parts.concat(b.parts)); u.sig = a.sig; return u; });

    /* 읽는 순서 — 첫 칸의 윗변(20 px 안이면 같은 줄로 보고 왼쪽부터) */
    function key(u) { return u.parts[0].g; }
    function byRead(a, b) { var ka = key(a), kb = key(b); return Math.abs(ka.t - kb.t) > 20 ? ka.t - kb.t : ka.l - kb.l; }
    function inLine(a, b) { var ka = key(a), kb = key(b); return Math.abs(ka.l - kb.l) <= 40 ? ka.h - kb.h : ka.l - kb.l; }    // 같은 줄 — 왼쪽부터, 왼쪽 끝이 같으면 낮은 것(머리 글)부터
    function sortRead(list) {    // 윗변 순으로 늘어놓은 뒤 20 px 안의 것끼리 왼쪽부터
      var s = list.slice().sort(function (a, b) { return key(a).t - key(b).t; }), out = [], line = [];
      s.forEach(function (u) {
        if (line.length && key(u).t - key(line[0]).t > 20) { out = out.concat(line.sort(inLine)); line = []; }
        line.push(u);
      });
      return out.concat(line.sort(inLine));
    }
    function rows(list) {   // 같은 줄에 나란한 상자 → 한 덩어리(칸 = 상자, 왼쪽부터) · 쌓인 묶음은 그 안의 칸 하나라도 같은 줄이면
      var groups = list.map(function (u) { return [u]; }), changed = true;
      function sameBox(a, b) { return vOver(a, b) >= 0.5 * Math.max(a.h, b.h); }
      function same(a, b) { return hOver(a.g, b.g) <= 0.3 * Math.min(a.g.w, b.g.w) && (sameBox(a.g, b.g) || a.parts.some(function (pa) { return b.parts.some(function (pb) { return sameBox(pa.g, pb.g); }); })); }
      while (changed) {
        changed = false;
        for (var i = 0; i < groups.length && !changed; i++) for (var j = i + 1; j < groups.length && !changed; j++) {
          if (groups[i].some(function (a) { return groups[j].some(function (b) { return same(a, b); }); })) { groups[i] = groups[i].concat(groups[j]); groups.splice(j, 1); changed = true; }
        }
      }
      return groups.map(function (g) {
        if (g.length === 1) return g[0];
        g.sort(function (a, b) { return a.g.l - b.g.l; });
        var u = mkUnit(g.map(asOne)); u.sig = g[0].sig; u.row = true; u.th = g.every(function (x) { return x.th; });
        return u;
      });
    }
    function lists(list) {   // 짧은 줄(70 px 아래)이 같은 왼쪽 선 · 같은 꼴로 이어지면 한 덩어리(칸 = 줄)
      var out = [];
      list.forEach(function (u) {
        var prev = out[out.length - 1], pl = prev && prev.last;
        var gp = pl ? u.g.t - pl.g.b : 999;
        if (pl && !prev.th && !u.th && u.g.h <= 70 && pl.g.h <= 70 && Math.abs(u.g.l - pl.g.l) <= 12 && gp >= -2 && gp <= 40 && u.sig === prev.sig) {
          var headParts = prev.list ? prev.parts : prev.row ? [asOne(prev)] : prev.parts;     // 목록의 칸 = 줄 하나(나란한 상자로 된 줄은 통째로)
          var m = mkUnit(headParts.concat(u.row ? [asOne(u)] : u.parts));
          m.sig = prev.sig; m.list = true; m.last = u; out[out.length - 1] = m; return;
        }
        u.last = u; out.push(u);
      });
      return out;
    }
    function heads(list) {   // 표 머리 줄 → 바로 아래에서 그 머리가 덮는 칸과 한 덩어리, 덮지 않는 칸은 뒤에 따로
      var out = [];
      for (var i = 0; i < list.length; i++) {
        var u = list[i], nx = list[i + 1];
        if (u.th && nx && nx.parts.length && Math.abs(key(nx).t - u.g.b) <= 12) {
          var cov = nx.parts.filter(function (p) { return p.g.l >= u.g.l - 8 && p.g.r <= u.g.r + 8; });
          var rest = nx.parts.filter(function (p) { return cov.indexOf(p) < 0; });
          if (cov.length) {
            out.push(mkUnit(u.parts.length > 1 ? [asOne(u)].concat(cov) : u.parts.concat(cov)));
            if (rest.length) out.push(mkUnit(rest));
            i++; continue;
          }
        }
        out.push(u);
      }
      return out;
    }
    /* 세로로 둘로 갈리면 왼쪽 단 → 오른쪽 단 — 양쪽 다 넓고(400 px 이상) 저마다 위아래로 쌓인 묶음이 있으며 그 사이에 8 px 이상 빈 줄이 있을 때만
       (번호 상자와 글 줄처럼 좁은 머리 칸 · 나란한 카드 한 줄 · 이어진 표 머리는 단으로 보지 않음) */
    function column(list) {
      var best = null;
      function stacked(side) { return side.some(function (a) { return side.some(function (b) { return a !== b && b.g.t >= a.g.b - 2; }); }); }
      function span(side) { return union(side.map(function (u) { return u.g; })); }
      list.forEach(function (u) {
        var x = u.g.r + 1;
        if (best || x < SW * 0.25 || x > SW * 0.75) return;
        var L = list.filter(function (v) { return v.g.r <= x + 2; }), R = list.filter(function (v) { return v.g.l >= x - 2; });
        if (L.length + R.length !== list.length || L.length < 2 || R.length < 2) return;
        var gl = span(L), gr = span(R);
        if (gl.w < 400 || gr.w < 400 || gr.l - gl.r < 8 || !stacked(L) || !stacked(R)) return;
        if (L.some(function (a) { return a.th && R.some(function (b) { return b.th; }); })) return;
        best = [L, R];
      });
      return best;
    }
    function arrange(list) {
      var cols = column(list);
      if (cols) return arrange(cols[0]).concat(arrange(cols[1]));
      return heads(lists(sortRead(rows(list))));
    }
    var ranked = units.filter(function (u) { return u.rank < 3; }).sort(function (a, b) { return a.rank - b.rank || byRead(a, b); });
    var blocks = ranked.concat(arrange(units.filter(function (u) { return u.rank === 3; })));

    /* 큰 덩어리 하나가 상자 여럿을 품으면 그 상자들을 칸으로(왼쪽부터) */
    blocks.forEach(function (b) {
      if (b.parts.length !== 1 || !b.parts[0].node) return;
      var n = b.parts[0].node, chain = [];
      while (n.kids.length === 1) { chain.push(n); n = n.kids[0]; }
      if (n.kids.length < 2) return;
      chain.push(n);
      var subs = sortRead(n.kids.map(function (c) { var all = flat(c); return { parts: [{ els: all.map(function (x) { return x.el; }), g: union(all.map(function (x) { return x.g; })) }] }; }))
        .map(function (s) { return s.parts[0]; });
      subs[0] = { els: chain.map(function (x) { return x.el; }).concat(subs[0].els), g: union([subs[0].g].concat(chain.map(function (x) { return x.g; }))) };
      b.parts = subs;
    });

    /* data-step — 쪽 파일이 정한 차례 */
    var stepped = false;
    blocks.forEach(function (b) {
      var vs = [];
      b.parts.forEach(function (p) { p.els.forEach(function (el) { var s = el.getAttribute("data-step") || (el.querySelector && el.querySelector("[data-step]") ? el.querySelector("[data-step]").getAttribute("data-step") : null); if (s !== null && s !== "" && isFinite(Number(s))) vs.push(Number(s)); }); });
      b.step = vs.length ? Math.min.apply(null, vs) : null;
      if (vs.length) stepped = true;
    });
    if (stepped) {
      var last = 1;
      blocks.forEach(function (b, i) { if (b.step === null) b.step = last; last = b.step; b.ord = i; });
      blocks.sort(function (a, b) { return a.step - b.step || a.ord - b.ord; });
      var merged = [];
      blocks.forEach(function (b) {
        var prev = merged[merged.length - 1];
        if (prev && prev.step === b.step) { prev.parts = prev.parts.concat(b.parts); prev.g = union([prev.g, b.g]); } else merged.push(b);
      });
      blocks = merged;
      var zero = blocks.filter(function (b) { return b.step <= 0; });
      blocks = blocks.filter(function (b) { return b.step > 0; });
      zero.forEach(function (b) { b.parts.forEach(function (p) { p.els.forEach(function (el) { frame.push({ el: el }); }); }); });
    } else {
      while (blocks.length > MAXB) {    // 이웃한 두 덩어리 가운데 요소가 가장 적은 짝을 묶음(띠 · 제목 덩어리는 그대로)
        var bi = -1, bn = Infinity;
        for (var i = 0; i + 1 < blocks.length; i++) {
          if (blocks[i].rank < 3 || blocks[i + 1].rank < 3) continue;
          var n = count(blocks[i]) + count(blocks[i + 1]);
          if (n < bn) { bn = n; bi = i; }
        }
        if (bi < 0) break;
        blocks[bi] = { parts: blocks[bi].parts.concat(blocks[bi + 1].parts), g: union([blocks[bi].g, blocks[bi + 1].g]), rank: 3 };
        blocks.splice(bi + 1, 1);
      }
    }
    function count(b) { var n = 0; b.parts.forEach(function (p) { n += p.els.length; }); return n; }

    /* 작은 장식 · 연결선 → 곁에 있는 덩어리 가운데 뒤의 것 */
    conns.forEach(function (c) {
      var g = c.g || geo(c.el), els = c.els || [c.el], bi = -1, pi = -1, near = Infinity, nb = -1, np = -1;
      blocks.forEach(function (b, i) {
        b.parts.forEach(function (p, j) {
          var d = dist(g, p.g);
          if (d <= 12 && (i > bi || (i === bi && j > pi))) { bi = i; pi = j; }
          if (d < near) { near = d; nb = i; np = j; }
        });
      });
      if (bi < 0) { bi = nb; pi = np; }
      if (bi < 0) { els.forEach(function (el) { frame.push({ el: el }); }); return; }
      if (c.small) blocks[bi].parts[pi].els = els.concat(blocks[bi].parts[pi].els);
      else blocks[bi].parts.unshift({ els: els, g: g, conn: true });
    });
    blocks.forEach(function (b) { b.kw = b.parts.some(function (p) { return p.els.some(function (el) { return el.matches(".kw") || Boolean(el.querySelector(".kw")); }); }); });
    return { id: id, blocks: blocks, frame: frame, bg: bg, stage: stage };
  }

  /* ── 재생 ──────────────────────────────────────── */
  var run = null, printing = false, pvTimer = null;
  function later(r, fn, ms) { r.timers.push(setTimeout(fn, Math.max(0, ms))); }
  function untrace(el) { el.removeAttribute("data-an-u"); el.removeAttribute("data-an-b"); el.style.removeProperty("--an-o"); }
  function stopRun() {
    if (!run) return;
    var r = run; run = null;
    r.timers.forEach(clearTimeout);
    r.anims.forEach(function (a) { try { a.cancel(); } catch (e) { /* 그대로 */ } });
    r.els.forEach(untrace);
  }
  /* 다 나타난 모습으로 끝냄 — 키워드를 기다리고 있었으면 지금 시작 */
  function finishRun() {
    if (!run) return;
    var r = run, keys = r.holdKeys && !r.keysDone;
    stopRun();
    if (keys && cur() === r.id) callKeys(r.id);
  }
  function cur() { try { return A.current(); } catch (e) { return null; } }
  function callKeys(id) {
    if (typeof A.startKeys !== "function" || printing || cur() !== id) return;
    var s = doc.getElementById("pg-" + id), kws = s ? s.querySelectorAll(".kw") : [];
    if (kws.length && Array.prototype.every.call(kws, function (k) { return k.classList.contains("is-lit"); })) return;   // 그 사이 화면 틀이 값을 바꾸며 모두 밝혔으면 다시 끄고 켜지 않음
    try { A.startKeys(id); } catch (e) { /* 그대로 */ }
  }
  /* 장 넘김이 끝나기까지 남은 때 — 화면 틀이 건 CSS 애니메이션(새 쪽 .stage-fit 의 e-turn-* · 사라지는 앞 쪽 .pg.is-leaving 의 e-turn-leave)에서 읽음
     README 1절: 서서히 600 ms(앞 쪽 200 + 새 쪽 400) · 옆으로 밀기 650 ms · 바로 0 · 움직임 줄이기 200 ms(앞 쪽만 옅어짐) — 길이를 여기 따로 적지 않음
     이미 끝난 넘김(다시 보기 · 값 바꿈 뒤)은 0 · 바로여도 쪽이 그려진 다음에 시작하게 80 ms */
  function cssLeft(el) {
    if (!el || !el.getAnimations || !window.CSSAnimation) return 0;
    return el.getAnimations().reduce(function (m, a) {
      if (!(a instanceof CSSAnimation) || a.playState === "finished" || a.playState === "idle") return m;
      try { return Math.max(m, a.effect.getComputedTiming().endTime - (a.currentTime || 0)); } catch (e) { return m; }
    }, 0);
  }
  function turnDelay(id) {
    var s = doc.getElementById("pg-" + id), lv = doc.querySelector(".pg.is-leaving");
    return Math.max(80, Math.round(Math.max(cssLeft(s && s.querySelector(".stage-fit")), lv && lv !== s ? cssLeft(lv) : 0)));
  }
  /* 요소 하나에 나타나기를 건다 — 칸(lane) 전체가 한 덩어리로 보이게 닦아 냄의 경계선 · 커지는 한가운데를 칸 기준으로 맞춤 */
  function animEl(r, el, kind, lane, dur, delay, bIdx, paused, elG) {
    var cs = getComputedStyle(el), o = parseFloat(cs.opacity);
    if (!(o >= 0)) o = 1;
    var kd = kind;
    if ((kd === "rise" || kd === "zoom") && cs.transform && cs.transform !== "none") kd = "fade";      // 제 transform 이 있는 요소는 덮어쓰지 않음
    if (kd === "wipe" && cs.clipPath && cs.clipPath !== "none") kd = "fade";                         // 제 clip-path(사선 끝 띠 등)가 있는 요소도
    var fr, toks = ["o"];
    if (kd === "rise") { fr = [{ opacity: 0, transform: "translateY(" + RISE + "px)" }, { opacity: o, transform: "translateY(0px)" }]; toks.push("t"); }
    else if (kd === "zoom") {
      var ox = (lane.l + lane.w / 2 - elG.l).toFixed(1) + "px " + (lane.t + lane.h / 2 - elG.t).toFixed(1) + "px";
      fr = [{ opacity: 0, transform: "scale(" + ZOOM + ")", transformOrigin: ox }, { opacity: o, transform: "scale(1)", transformOrigin: ox }]; toks.push("t");
    } else if (kd === "wipe") {
      var r0 = (elG.r - lane.l), r1 = (elG.r - lane.r - WIPE_PAD), mid = r0 + (r1 - r0) * 0.3;
      var ins = function (x) { return "inset(-" + WIPE_PAD + "px " + x.toFixed(1) + "px -" + WIPE_PAD + "px -" + WIPE_PAD + "px)"; };
      fr = [{ opacity: 0, clipPath: ins(r0) }, { opacity: o, clipPath: ins(mid), offset: 0.3 }, { opacity: o, clipPath: ins(r1) }]; toks.push("c");
    } else fr = [{ opacity: 0 }, { opacity: o }];
    el.setAttribute("data-an-u", toks.join(" "));
    el.setAttribute("data-an-b", String(bIdx));
    if (o !== 1) el.style.setProperty("--an-o", String(o));
    var a;
    try { a = el.animate(fr, { duration: dur, delay: delay, easing: EASE, fill: "backwards" }); }
    catch (e) { untrace(el); return null; }
    if (paused) a.pause();
    r.anims.push(a); r.els.push(el);
    return a;
  }
  function start(id, opt) {
    stopRun();
    opt = opt || {};
    if (printing || !CAN || !id) return null;
    var c = st.get();
    if (val("on", id, c) === "off") return null;
    if (!A.scale(id)) return null;
    var P = plan(id);
    if (!P || !P.blocks.length) return null;
    var rd = val("motion", id, c) !== "always" && reduced();
    var kind = rd ? "fade" : val("kind", id, c), sp = val("speed", id, c);
    var dur = DUR[sp] || 550, gap = GAP[val("gap", id, c)] || 250, limit = LIMIT[sp] || 4000, step = val("mode", id, c) === "step";
    var lagBase = Math.round(gap * 0.5 + 60);
    var t0 = turnDelay(id);
    /* 시간표 — 덩어리 i 의 칸 j 는 start_i + j × lag_i 에 시작 */
    var s = t0;
    P.blocks.forEach(function (b) {
      var n = b.parts.length;
      b.lag = n > 1 ? Math.min(lagBase, 900 / (n - 1)) : 0;
      b.start = s;
      b.span = (n - 1) * b.lag + dur;
      s = b.start + b.span + gap;
    });
    var lastB = P.blocks[P.blocks.length - 1];
    var end = lastB.start + lastB.span;
    if (!step && end > limit) {      // 쪽 전체가 한도(보통 4초) 안에 다 나타나게 틈과 칸 사이를 함께 줄임(덩어리 길이는 그대로)
      var kk = (limit - t0 - dur) / ((lastB.start - t0) + (lastB.parts.length - 1) * lastB.lag);
      P.blocks.forEach(function (b) { b.start = t0 + (b.start - t0) * kk; b.lag *= kk; b.span = (b.parts.length - 1) * b.lag + dur; });
      end = lastB.start + lastB.span;
    }
    var hasStart = typeof A.startKeys === "function";
    var r = run = { id: id, plan: P, anims: [], els: [], timers: [], step: step, next: 1, dur: dur, kind: kind, preview: Boolean(opt.preview), fresh: true, keysDone: false, t: Date.now(), end: end };
    r.holdKeys = hasStart && P.blocks.some(function (b) { return b.kw; });
    Promise.resolve().then(function () { r.fresh = false; });
    P.blocks.forEach(function (b, bi) {
      b.anims = [];
      b.parts.forEach(function (p, pj) {
        var lane = p.g || union(p.els.map(function (el) { return elGeo(P.stage, el); }));
        p.els.forEach(function (el) {
          var a = animEl(r, el, kind, lane, dur, step && bi > 0 ? 0 : b.start + pj * b.lag, bi + 1, step && bi > 0, elGeo(P.stage, el));
          if (a) b.anims.push({ a: a, lag: pj * b.lag });
        });
      });
    });
    if (!step) {
      r.keysAt = r.holdKeys ? kwAt(P.blocks) : 0;      // 계획한 때(보고용) — 실제로는 그 덩어리의 움직임이 끝난 때에 시작
      var all = r.anims.slice(), kwList = [];
      P.blocks.forEach(function (b) { if (b.kw) b.anims.forEach(function (x) { kwList.push(x.a); }); });
      align(all);
      if (r.holdKeys) whenDone(kwList, function () { if (run === r && !r.keysDone) { r.keysDone = true; callKeys(id); } });
      whenDone(all, function () { if (run === r) finishRun(); });       // 다 끝남 — 흔적을 치우고, 키워드가 아직이면 이때 시작
      later(r, function () { if (run === r) finishRun(); }, end + SAFE);     // 안전망 — 그때까지 안 끝났으면 다 나타난 모습으로
    } else afterReveal(r, 0, t0);
    return r;
  }
  /* 움직임 묶음이 정말 끝났을 때 fn — 취소되면(쪽 넘김 · 인쇄 · 미리 보기 끝냄) 조용히 넘김 */
  function whenDone(list, fn) {
    if (!list.length) { fn(); return; }
    Promise.all(list.map(function (a) { return a.finished; })).then(fn, function () { /* 취소됨 */ });
  }
  /* 같은 때 건 움직임을 한 시간축에 — 브라우저는 다음 그림을 그릴 때 시작하므로, 첫 움직임이 시작한 시각을 나머지에도 줌(덩어리 사이 차례 · 틈이 그대로) */
  function align(list) {
    var a0 = list[0];
    if (!a0) return;
    a0.ready.then(function () {
      var s0 = a0.startTime;
      if (s0 === null) return;
      list.forEach(function (a) { if (a !== a0 && a.playState === "running" && a.startTime !== s0) { try { a.startTime = s0; } catch (e) { /* 그대로 */ } } });
    }, function () { /* 취소됨 */ });
  }
  function elGeo(stage, el) {
    var sr = stage.getBoundingClientRect(), k = sr.width / SW || 1, b = el.getBoundingClientRect();
    return box((b.left - sr.left) / k, (b.top - sr.top) / k, b.width / k, b.height / k);
  }
  function kwAt(blocks) {    // 키워드가 든 덩어리 가운데 마지막 것이 다 나타난 때
    var t = 0;
    blocks.forEach(function (b) { if (b.kw) t = Math.max(t, b.start + b.span); });
    return t;
  }
  /* 누를 때마다 — 덩어리 bi 를 지금 나타냄 */
  function reveal(r, bi) {
    var b = r.plan.blocks[bi];
    b.anims.forEach(function (x) { try { x.a.effect.updateTiming({ delay: x.lag }); x.a.play(); } catch (e) { /* 그대로 */ } });
    r.next = bi + 1;
    afterReveal(r, bi, 0);
  }
  function afterReveal(r, bi, offset) {
    var bl = r.plan.blocks, b = bl[bi], span = offset + (b.parts.length - 1) * b.lag + r.dur, list = b.anims.map(function (x) { return x.a; });
    var kwLeft = bl.slice(bi + 1).some(function (x) { return x.kw; });
    align(list);
    if (r.holdKeys && !r.keysDone && !kwLeft) whenDone(list, function () { if (run === r && !r.keysDone) { r.keysDone = true; callKeys(r.id); } });
    if (bi === bl.length - 1) {
      whenDone(list, function () { if (run === r) finishRun(); });
      later(r, function () { if (run === r) finishRun(); }, span + SAFE);
    }
  }

  /* ── 화면 틀의 이벤트 ─────────────────────────────── */
  function hook(name, fn) { try { A.on(name, fn); } catch (e) { /* 그 이벤트가 없는 화면 틀 — 그 부분만 빠짐 */ } }
  function ensure(id) { if (run && run.id === id && run.fresh) return run; return start(id); }
  hook("keys", function (id) { var r = ensure(id); return Boolean(r && r.holdKeys && !r.keysDone); });   // 키워드 차례는 그 키워드가 든 덩어리가 나타난 뒤에
  hook("show", function (id) { ensure(id); });
  hook("replay", function (id) { pv = null; start(id || cur()); });
  /* 누를 때마다 — 누른 꼴(→ · PageDown · 「다음」 · 무대 누름 · Space)은 보지 않고 dir 만 봄
     아직 나타나는 중인 덩어리가 있으면 바로 끝낸 뒤(PPT 처럼) 다음 덩어리 · 마지막 덩어리가 나타나는 중이면 이번 누름은 끝내기만 · 다 나왔으면 다음 쪽 */
  function finishShown(r) {
    var any = false;
    r.plan.blocks.slice(0, r.next).forEach(function (b) {
      b.anims.forEach(function (x) { if (x.a.playState !== "finished" && x.a.playState !== "idle") { any = true; try { x.a.finish(); } catch (e) { /* 그대로 */ } } });
    });
    return any;
  }
  hook("step", function (d) {
    var r = run;
    if (d !== 1 || !r || !r.step || r.id !== cur()) return false;
    var was = finishShown(r);
    if (r.next < r.plan.blocks.length) { reveal(r, r.next); return true; }
    return was;
  });
  hook("beforeprint", function () { printing = true; pv = null; stopRun(); });
  hook("afterprint", function () { printing = false; });

  /* ── 왼쪽 나무의 마디 · 오른쪽 값 ─────────────────────── */
  function esc(s) { return String(s).replace(/[&<>"]/g, function (ch) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]; }); }
  function setVal(key, v, scope, id) {
    st.patch(function (o) {
      if (key === "motion" || scope !== "page") {
        if (v === DEF[key]) delete o.g[key]; else o.g[key] = v;
        if (o.p[id]) delete o.p[id][key];          // 「전체에 적용」은 이 쪽만 바꾼 값을 지움(화면 틀의 다른 선택지와 같게)
      } else {
        (o.p[id] = o.p[id] || {})[key] = v;
      }
      if (o.p[id] && !Object.keys(o.p[id]).length) delete o.p[id];
      return o;
    });
  }
  function replayName() { var b = doc.querySelector('.app-nav [data-act="replay"]'); return b ? b.textContent.trim() : "다시 보기"; }
  function render(box, ctx) {
    var id = ctx.page, scope = ctx.scope, c = st.get(), local = c.p[id] || {};
    var P = null;
    if (run && run.id === id) P = run.plan;            // 나타나는 중에는 숨은 요소를 세지 못하므로 지금 시간표의 것을 씀
    else { try { P = plan(id); } catch (e) { P = null; } }
    var n = P ? P.blocks.length : 0;
    var html = '<p class="pn-note">쪽이 열리면 무대의 덩어리가 차례로 나타남 · 넘김 줄의 「' + esc(replayName()) + '」로 지금 쪽을 처음부터 다시 봄</p>' +
      '<p class="pn-note an-sum">' + (n ? "이 쪽의 덩어리 " + n + "개" : "이 쪽에는 차례로 나타낼 덩어리가 없음") + "</p>";
    ORDER.forEach(function (k) {
      var isLocal = k !== "motion" && local[k] !== undefined;
      html += '<fieldset class="pn-opt an-opt' + (isLocal ? " is-local" : "") + '"><legend>' + esc(NAMES[k]) + "</legend>" +
        (isLocal ? '<p class="pn-badge"><span>이 쪽만 바꾼 값</span><button type="button" data-an-reset="' + k + '">전체 값으로 되돌리기</button></p>' : "") +
        '<div class="an-host" data-an-k="' + k + '"></div>' + note(k, id, scope) + "</fieldset>";
    });
    box.innerHTML = html;
    ORDER.forEach(function (k) {
      A.listbox(box.querySelector('[data-an-k="' + k + '"]'), {
        label: "나타나는 효과의 " + NAMES[k], key: "anim-" + k, value: val(k, id),
        items: VALS[k].map(function (x) { return { v: x.v, label: x.label, hint: x.hint }; }),
        onPreview: function (v) { preview(k, v, scope, id); },
        onCommit: function (v) { clearTimeout(pvTimer); pv = null; setVal(k, v, scope, id); ctx.refresh(); start(cur()); }
      });
    });
    box.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("[data-an-reset]");
      if (!b) return;
      var k = b.getAttribute("data-an-reset");
      st.patch(function (o) { if (o.p[id]) { delete o.p[id][k]; if (!Object.keys(o.p[id]).length) delete o.p[id]; } return o; });
      ctx.refresh(); start(cur());
    });
  }
  function note(k, id, scope) {
    if (k === "on" && val("on", id) === "off") return '<p class="pn-why">꺼 두면 쪽이 열릴 때 모두 한꺼번에 보임</p>';
    if (k === "mode" && val("mode", id) === "step") return '<p class="pn-why">틀과 첫 덩어리는 쪽이 열릴 때 스스로 나타나고, 다 나타난 뒤에 누르면 다음 쪽</p>';
    if (k === "motion") {
      var t = reduced() ? (val("motion", id) === "always" ? "이 PC 는 움직임 줄이기가 켜져 있지만 고른 꼴 그대로 움직임" : "이 PC 는 움직임 줄이기가 켜져 있어 자리 이동 없이 은은하게 나타나는 꼴만 씀") : "이 PC 는 움직임 줄이기가 꺼져 있어 고른 꼴 그대로 움직임";
      return '<p class="pn-why">' + t + (scope === "page" ? " · 움직임은 모든 쪽에 같게 씀" : "") + "</p>";
    }
    return "";
  }
  /* 값 목록에 올리면 지금 쪽에서 그 꼴로 한 번 — 줄을 옮겨 가는 동안은 되풀이하지 않게 잠깐 멈춘 뒤에 */
  function preview(k, v, scope, id) {
    clearTimeout(pvTimer);
    if (v === null || v === undefined) {
      pv = null;
      if (run && run.preview && run.step && run.next < run.plan.blocks.length) finishRun();   // 「누를 때마다」를 보다 벗어나면 다 나타난 모습으로
      return;
    }
    pv = { key: k, v: v, scope: scope, page: id };
    pvTimer = setTimeout(function () { if (pv && cur() === id) start(id, { preview: true }); }, 350);
  }
  A.tree.add({
    id: "all.anim", parent: "all", label: "나타나는 효과", order: 35, render: render,
    keys: [],
    badge: function (id) { if (val("on", id) === "off") return "끔"; var k = val("kind", id); return (VALS.kind.filter(function (x) { return x.v === k; })[0] || {}).short || ""; },
    local: function (id) { var p = st.get().p[id]; return Boolean(p && Object.keys(p).length); }
  });
  /* 시험 · 보고용 — 쪽의 차례 표(바꾸지 않음) */
  A.anim = {
    plan: function (id) {
      id = id || cur();
      var P = run && run.id === id ? run.plan : plan(id);      // 나타나는 중이면 지금 시간표(숨은 요소는 다시 셀 수 없음)
      if (!P) return null;
      function name(el) { return (el.getAttribute("data-info") ? "[" + el.getAttribute("data-info") + "] " : "") + sig(el) + (el.textContent.trim() ? " 「" + el.textContent.trim().replace(/\s+/g, " ").slice(0, 18) + "」" : ""); }
      return { id: P.id, frame: P.frame.length, bg: P.bg.map(function (x) { return sig(x.el); }), blocks: P.blocks.map(function (b) { return { kw: b.kw, lanes: b.parts.map(function (p) { return p.els.map(name); }) }; }) };
    },
    hold: function () { if (run) { run.timers.forEach(clearTimeout); run.timers = []; } },     // 시험용 — 지금 재생의 마무리 시계를 멈춤(움직임을 멈춰 두고 그림을 뜰 때)
    running: function () { return run ? { id: run.id, t: run.t, preview: run.preview, blocks: run.plan.blocks.length, step: run.step, next: run.next, kind: run.kind, end: Math.round(run.end), holdKeys: run.holdKeys, keysAt: Math.round(run.keysAt || 0), keysDone: run.keysDone, els: run.els.length } : null; }
  };
})();
