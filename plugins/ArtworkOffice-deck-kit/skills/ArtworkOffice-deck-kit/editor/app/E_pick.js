/* 고른 항목(E_pick) — 만드는 화면에서 무대의 글 상자를 PPT 처럼 눌러 고르고, 끌어 옮기고, 그 상자만 따로 꾸민다
   글 상자 = 무대(.stage) 안의 자리 잡힌 상자(.abs) 가운데 글이 든 것 · 정보 항목(data-info) · 위 띠 칸(data-slot)
     빼는 것: 그림 자리 · 장식(a-art · a-pic · a-dot …) · 틀의 구조(교시 탭 · 번호 상자 · 쪽 번호 · 위 띠 바탕) · 꺼진 상자(hidden)
   이름표(보관 키): 정보 항목 = info:<키> · 위 띠 칸 = slot:<칸> · 틀 = frame:title / frame:project · 그 밖 = <꼴 이름>:<처음 글 앞머리 14자>:<같은 꼴 · 같은 앞머리 안의 순서>
   설정 = DeckApp.store("pick") — {v, all:{키:꼴}, pages:{쪽 id:{키:꼴}}} · all 은 틀의 요소(쪽 제목 · 위 띠 두 칸 · 자료 이름 줄)를 「전체에 적용」으로 바꾼 값
     꼴 = dx · dy(무대 1920 × 1080 단위 px) · s(글자 크기 %) · c(글자색 — 구실 색 이름 또는 #rrggbb) · f(글꼴 id) · l(줄 수 1 / 2) · lw(두 줄일 때 글 폭) · w(굵기 n / b) · a(정렬 l / c / r) · z(겹침 차례 f = 맨 앞) · t(고친 글 — 거른 HTML)
     표의 칸 글 = <상자 이름표>#c<칸 순서> 에 t 만 · 쪽 제목의 글은 범위와 상관없이 그 쪽에만 · 정보 항목의 글은 E_info(DeckApp.info.setText)로
   글 편집: 두 번 누름 · 고른 채 Enter / F2 → 그 글이 든 요소에 contenteditable 과 data-pk-edit · 밖을 누름 / Ctrl+Enter = 확정 · Esc = 앞 글로
   되돌리기: 화면 틀의 DeckApp.history 가 있으면 그것으로(hold 로 한 단계) · 없으면 「전체에 적용」 한 번만 이 모듈이 되돌림
     빈 글 · 0 · 100 = 처음대로(이 쪽만 값이 전체 값을 덮을 때 씀)
   모듈끼리의 약속: 자리는 CSS translate 속성(--pk-dx · --pk-dy)으로만 · transform · opacity · clip-path · hidden 은 건드리지 않음 · 꼴은 요소 자체에 검(E_info 가 안쪽을 다시 그려도 남음) */
(function () {
  "use strict";
  var D = window.DeckApp;
  if (!D || !D.store || !D.tree) return;
  var doc = document, DATA = D.data;
  var FONTS = DATA.fonts || { fonts: [], classes: [] }, PAL = DATA.palettes || { families: [] };
  var INFO = {};
  ((DATA.info && DATA.info.items) || []).forEach(function (it) { INFO[it.key] = it; });
  var view = doc.getElementById("app-view"), panelEl = doc.getElementById("app-panel"), app = doc.getElementById("app");

  function $(sel, el) { return (el || doc).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(sel)); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function has(o, k) { return Boolean(o) && Object.prototype.hasOwnProperty.call(o, k); }
  function copy(v) { return JSON.parse(JSON.stringify(v)); }

  /* ── 글 상자 고르기 규칙과 이름표 ───────────────────────── */
  var SKIP = /(^|\s)(a-art|a-pic|a-dot|a-tab|a-numbox|a-pageno|a-pageno-tab|a-topband|a-project-rule|e-glow)(\s|$)/;
  var FRAME_KEYS = { "frame:title": "쪽 제목", "frame:project": "자료 이름 줄", "slot:band-l": "위 띠 칸", "slot:band-r": "아래 칸" };
  function textOf(el) {           // 그림(svg) · 스크립트를 뺀 글
    var out = "", w = doc.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), n;
    while ((n = w.nextNode())) { if (!n.parentNode.closest("svg,script,style")) out += n.nodeValue; }
    return out.replace(/\s+/g, " ").trim();
  }
  function mainClass(el) {
    var cs = Array.prototype.slice.call(el.classList).filter(function (c) { return /^[abe]-/.test(c) && c.indexOf("--") < 0; });
    return cs[0] || "box";
  }
  function isBox(el) {
    if (el.hasAttribute("data-info") || el.hasAttribute("data-slot")) return true;
    if (SKIP.test(el.className)) return false;
    return Boolean(textOf(el));
  }
  var INDEX = {}, KEY = typeof WeakMap === "function" ? new WeakMap() : null, PAGE_OF = new WeakMap();
  function keyOf(el) { return KEY.get(el) || ""; }
  function indexPage(id) {
    var st = D.stage(id), map = {}, seen = {};
    if (!st) { INDEX[id] = map; return; }
    $$(".abs", st).forEach(function (el) {
      if (!isBox(el)) return;
      var k;
      if (el.hasAttribute("data-slot")) k = "slot:" + el.getAttribute("data-slot");
      else if (el.hasAttribute("data-info")) k = "info:" + el.getAttribute("data-info");
      else if (el.classList.contains("a-title")) k = "frame:title";
      else if (el.classList.contains("a-project")) k = "frame:project";
      else {
        var head = mainClass(el) + ":" + textOf(el).slice(0, 14);
        seen[head] = (seen[head] || 0);
        k = head + ":" + seen[head]++;
      }
      if (map[k]) return;           // 같은 이름표가 둘이면 앞의 것만(일어나지 않게 순서를 붙였음)
      map[k] = el; KEY.set(el, k); PAGE_OF.set(el, id);
      el.classList.add("pk-c");
    });
    INDEX[id] = map;
  }
  D.order.forEach(indexPage);
  D.order.forEach(function (id) {
    Object.keys(INDEX[id]).forEach(function (k) {
      var b = INDEX[id][k];
      if (isInfo(b) || boxHasCopy(b)) return;
      var t = textTarget(b); if (t) origOf(t);
      cellsOf(b).forEach(origOf);
    });
  });
  function isFrameKey(k) { return has(FRAME_KEYS, k); }
  function visibleBox(el) {
    if (!el || !el.isConnected || el.hidden || el.closest("[hidden]")) return false;
    if (!el.getClientRects().length) return false;
    var cs = getComputedStyle(el);
    return cs.visibility !== "hidden" && cs.display !== "none";
  }
  function hasText(el) { return Boolean(textOf(el)); }
  function nameOf(el) {
    var k = keyOf(el);
    if (isFrameKey(k)) { var il = k.indexOf("slot:") === 0 && INFO[el.getAttribute("data-info") || ""]; return FRAME_KEYS[k] + (il ? " · " + il.label : ""); }
    if (k.indexOf("info:") === 0) { var it = INFO[k.slice(5)]; return it ? it.label : "정보 항목"; }
    var t = textOf(el);
    if (!t) return "빈 " + (FRAME_KEYS[k] ? FRAME_KEYS[k] : "글 상자");
    return t.length > 14 ? t.slice(0, 14) + "…" : t;
  }
  function nameOfKey(id, k) { var i = k.indexOf("#c"), b = boxOfKey(id, k); if (!b) return k; return i < 0 ? nameOf(b) : nameOf(b) + " · " + (Number(k.slice(i + 2)) + 1) + "번째 칸"; }

  /* ── 보관 ─────────────────────────────────────────── */
  var ROLES = [
    { v: "ink", label: "검정", css: "#1F2226" }, { v: "gray", label: "회색", css: "#595959" }, { v: "white", label: "흰색", css: "#FFFFFF" },
    { v: "tone", label: "틀 색", css: "var(--e-tone)" }, { v: "deep", label: "틀 짙은 색", css: "var(--e-tone-deep)" }, { v: "accent", label: "강조 색", css: "var(--e-accent)" }
  ];
  var LIGHT = { r: 46, b: 32, c: 34, o: 48, g: 32, p: 40 };
  (PAL.families || []).forEach(function (f) {
    if (f.key === "r") return;      // 강조 계열은 「강조 색」 하나로
    ROLES.push({ v: "f" + f.key, label: f.label, css: "hsl(var(--e-" + f.key + "-h) var(--e-" + f.key + "-s) " + (LIGHT[f.key] || 40) + "%)" });
  });
  var ROLE_BY = {};
  ROLES.forEach(function (r) { ROLE_BY[r.v] = r; });
  var FONT_BY = {};
  (FONTS.fonts || []).forEach(function (f) { FONT_BY[f.id] = f; });
  function cleanProps(p) {
    var o = {};
    if (!p || typeof p !== "object") return o;
    function n(k, lo, hi, step) { if (typeof p[k] === "number" && isFinite(p[k])) o[k] = Math.max(lo, Math.min(hi, Math.round(p[k] / step) * step)); }
    n("dx", -3840, 3840, 0.5); n("dy", -2160, 2160, 0.5); n("s", 50, 250, 1); n("lw", 1, 3840, 0.5);
    if (typeof p.c === "string" && (p.c === "" || ROLE_BY[p.c] || /^#[0-9a-fA-F]{6}$/.test(p.c))) o.c = p.c;
    if (typeof p.f === "string" && (p.f === "" || FONT_BY[p.f])) o.f = p.f;
    if (p.l === "" || p.l === "1" || p.l === "2") o.l = p.l;
    if (p.w === "" || p.w === "n" || p.w === "b") o.w = p.w;
    if (p.a === "" || p.a === "l" || p.a === "c" || p.a === "r") o.a = p.a;
    if (p.z === "" || p.z === "f") o.z = p.z;
    if (typeof p.t === "string" && p.t.length <= 20000) o.t = sanitize(p.t, null);      // 불러온 글도 같은 거름(스크립트 · 이벤트 속성 · 바깥 주소가 들어오지 못함)
    return o;
  }
  function cleanMap(m) {
    var out = {};
    if (!m || typeof m !== "object") return out;
    Object.keys(m).forEach(function (k) {
      if (typeof k !== "string" || k.length > 200) return;
      var p = cleanProps(m[k]);
      if (Object.keys(p).length) out[k] = p;
    });
    return out;
  }
  function clean(o) {
    var out = { v: 1, all: {}, pages: {}, ps: {} };
    if (!o || typeof o !== "object") return out;
    if (o.ps && typeof o.ps === "object") Object.keys(o.ps).forEach(function (id) {          // 쪽마다의 글 전체 배율(%) — 100 은 두지 않음
      var n = o.ps[id];
      if (id.length <= 40 && typeof n === "number" && isFinite(n)) { n = Math.max(50, Math.min(200, Math.round(n))); if (n !== 100) out.ps[id] = n; }
    });
    out.all = isFrameAll(cleanMap(o.all));
    Object.keys(out.all).forEach(function (k) { delete out.all[k].t; if (!Object.keys(out.all[k]).length) delete out.all[k]; });     // 글은 늘 그 쪽에만
    if (o.pages && typeof o.pages === "object") Object.keys(o.pages).forEach(function (id) {
      if (id.length > 40) return;
      var m = cleanMap(o.pages[id]);
      if (Object.keys(m).length) out.pages[id] = m;          // 이 조립에 없는 쪽의 값도 버리지 않고 넘김(찾지 못한 값으로 셈)
    });
    return out;
  }
  function isFrameAll(m) { Object.keys(m).forEach(function (k) { if (!isFrameKey(k)) delete m[k]; }); return m; }    // 전체 값은 틀의 요소만
  function reread() { if (!pendingMove) VAL = ST.get(); }
  var pendingMove = null;
  function flushMove() { clearTimeout(saveTimer); if (pendingMove) { pendingMove = null; save("상자 옮김", "pk-nudge"); } }
  function eff(id, k) {
    var o = {};
    if (isFrameKey(k) && VAL.all[k]) Object.keys(VAL.all[k]).forEach(function (x) { o[x] = VAL.all[k][x]; });
    var p = VAL.pages[id] && VAL.pages[id][k];
    if (p) Object.keys(p).forEach(function (x) { o[x] = p[x]; });
    return o;
  }
  function any(p) { return Boolean(p.dx || p.dy || (p.s && p.s !== 100) || p.c || p.f || p.l || p.w || p.a || p.z || p.t !== undefined); }
  function texted(p) { return p.t !== undefined; }

  /* ── 글 편집에 쓰는 것 — 보관하는 글은 거른 HTML(글 · br · 조립 때 그 자리에 있던 태그 이름과 class · 키워드 번호만) ── */
  var BASE_TAGS = { SPAN: 1, B: 1, STRONG: 1, EM: 1, I: 1, U: 1, SUB: 1, SUP: 1, P: 1, BR: 1 };
  var DROP_TAGS = /^(SCRIPT|STYLE|TEMPLATE|IFRAME|FRAME|OBJECT|EMBED|SVG|MATH|IMG|PICTURE|VIDEO|AUDIO|SOURCE|CANVAS|LINK|META|BASE|INPUT|TEXTAREA|SELECT|BUTTON|FORM|A)$/;
  var CELL = ".a-td,td,th";
  function frag(html) { var tpl = doc.createElement("template"); tpl.innerHTML = String(html || ""); return tpl.content; }      // template 안은 스크립트 · 그림이 돌지 않음
  function allowOf(root) {
    var a = { tags: { BR: 1 }, cls: {} };
    Array.prototype.forEach.call(root.querySelectorAll("*"), function (e) { if (e.closest && e.closest("svg")) return; a.tags[e.tagName.toUpperCase()] = 1; Array.prototype.forEach.call(e.classList, function (c) { a.cls[c] = 1; }); });
    delete a.cls["is-lit"]; delete a.cls["pk-sp"];
    return a;
  }
  /* 빈칸 — 글 편집에서 넣은 빈칸을 넣은 수만큼 남김
     브라우저는 편집 중에 이어진 빈칸 · 줄 맨 앞 빈칸을 고정 빈칸(NB)으로 넣음(보통 빈칸은 화면에서 하나로 줄고 줄 앞에서는 사라지므로)
     고정 빈칸이 든 빈칸 묶음 = 사람이 넣은 빈칸: 낱말 사이의 한 칸은 보통 빈칸으로(줄 나눔이 어긋나지 않게) · 두 칸 이상과 문단 맨 앞은 수를 지켜 「고정 · 보통 · 고정 …」으로(줄 나눔은 되고 수는 그대로)
     고정 빈칸이 없는 묶음(소스의 들여쓰기 · 줄 나눔)은 건드리지 않음 · 몇 번을 걸러도 같은 결과 */
  var NB = "\u00a0", NONWS = /[^ \u00a0\t\n\r]/;
  function fixRuns(s, lead, trail) {
    if (s.indexOf(NB) < 0) return s;
    return s.replace(/[ \u00a0]+/g, function (run, off) {
      if (run.indexOf(NB) < 0) return run;
      var n = run.length, first = lead && off === 0;
      if (n === 1) return first ? NB : " ";
      var o = "", i;
      for (i = 0; i < n; i++) o += (i % 2 === 0 || i === n - 1) ? NB : " ";
      return o;
    });
  }
  function fixSpaces(root) {
    var blocks = [[]];
    (function walk(n) {
      Array.prototype.forEach.call(n.childNodes, function (c) {
        if (c.nodeType === 3) { blocks[blocks.length - 1].push(c); return; }
        if (c.nodeType !== 1) return;
        var tg = c.tagName.toUpperCase();
        if (tg === "BR") { blocks.push([]); return; }
        var blk = tg === "P" || tg === "DIV" || tg === "LI" || tg === "TD" || tg === "TH";
        if (blk) blocks.push([]);
        walk(c);
        if (blk) blocks.push([]);
      });
    })(root);
    blocks.forEach(function (list) {
      if (!list.some(function (t) { return t.nodeValue.indexOf(NB) >= 0; })) return;
      var f = -1, l = -1;
      list.forEach(function (t, i) { if (NONWS.test(t.nodeValue)) { if (f < 0) f = i; l = i; } });
      list.forEach(function (t, i) {
        var v = fixRuns(t.nodeValue, f < 0 || i <= f, f >= 0 && i >= l);
        if (v !== t.nodeValue) t.nodeValue = v;
      });
    });
  }
  function sanitize(html, allow) {        // 문자열 치환이 아니라 풀어서 허용 목록으로 다시 지음 — 모르는 태그는 벗기고 안의 글만 · 위험한 태그는 통째로 버림 · 속성은 class 와 data-kw(숫자)만
    var out = doc.createElement("div");
    (function walk(from, to) {
      Array.prototype.forEach.call(from.childNodes, function (n) {
        if (n.nodeType === 3) { to.appendChild(doc.createTextNode(n.nodeValue)); return; }      // 편집에서 넣은 고정 빈칸은 버리지 않음 — 아래 fixSpaces 가 낱말 사이 한 칸만 보통 빈칸으로 바꾸고, 이어진 빈칸과 맨 앞 빈칸은 넣은 수만큼 남김
        if (n.nodeType !== 1) return;
        var tg = n.tagName.toUpperCase();
        if (DROP_TAGS.test(tg) || (n.classList && n.classList.contains("pk-sp"))) return;
        if (!(allow ? allow.tags[tg] : BASE_TAGS[tg])) { walk(n, to); return; }
        var e = doc.createElement(tg.toLowerCase());
        Array.prototype.forEach.call(n.classList, function (c) { if (allow ? allow.cls[c] : /^[a-z][a-z0-9_-]{0,60}$/.test(c) && c !== "is-lit") e.classList.add(c); });
        var kw = n.getAttribute("data-kw");
        if (kw && /^[0-9]{1,2}$/.test(kw)) e.setAttribute("data-kw", kw);
        if (tg !== "BR") walk(n, e);
        to.appendChild(e);
      });
    })(frag(html), out);
    fixSpaces(out);
    return out.innerHTML;
  }
  function plainOf(html, oneLine) {       // 거른 글의 글만 — 줄 나눔은 \n(한 줄이면 빈칸)
    var f = frag(html);
    Array.prototype.forEach.call(f.querySelectorAll(".pk-sp"), function (x) { x.parentNode.removeChild(x); });
    Array.prototype.forEach.call(f.querySelectorAll("br"), function (b) { b.parentNode.replaceChild(doc.createTextNode(oneLine ? " " : "\n"), b); });
    Array.prototype.forEach.call(f.querySelectorAll("p,div"), function (b, i) { if (i) b.insertBefore(doc.createTextNode(oneLine ? " " : "\n"), b.firstChild); });
    var t = f.textContent.replace(/\t/g, " ");
    var lines = (oneLine ? [t.replace(/\n/g, " ")] : t.split("\n")).map(function (x) { return fixRuns(x, true, true).replace(/ {2,}/g, " ").replace(/^ +| +$/g, ""); });
    return lines.join("\n").replace(/^\n+|\n+$/g, "");
  }
  function origOf(node) { if (node.__pkOrig === undefined) node.__pkOrig = node.innerHTML; return node.__pkOrig; }
  function allowFor(node) { return node.__pkAllow || (node.__pkAllow = allowOf(frag(origOf(node)))); }
  function textTarget(box) {         // 고칠 글이 든 요소 — 정보 항목은 글 부분(머리 글 칩 빼고) · 글을 감싼 하나뿐인 문단이면 그 문단 · 아니면 상자
    if (isInfo(box)) return $(".e-info__text", box);
    // 조립 때 한 번 정하고 그대로 씀 — 고친 뒤의 모습으로 다시 고르면(문단 둘이 하나가 되는 등) 고친 글이 든 자리와 되돌릴 자리가 어긋남
    if (box.__pkTT && (box.__pkTT === box || (box.__pkTT.isConnected && box.contains(box.__pkTT)))) return box.__pkTT;
    return (box.__pkTT = textTarget0(box));
  }
  function textTarget0(box) {
    var kids =Array.prototype.filter.call(box.children, function (c) { return !c.classList.contains("pk-sp"); });
    var loose = Array.prototype.some.call(box.childNodes, function (n) { return n.nodeType === 3 && n.nodeValue.trim(); });
    if (kids.length === 1 && !loose && (/^(P|DIV)$/.test(kids[0].tagName) || /__t$|__text$/.test(kids[0].className))) return kids[0];
    return box;
  }
  function cellsOf(box) { return box ? $$(CELL, box) : []; }
  function resolve(id, k) {          // 이름표 → 요소(표의 칸은 <상자 이름표>#c<칸 순서>)
    var i = k.indexOf("#c"), map = INDEX[id] || {};
    if (i < 0) return map[k] || null;
    var n = Number(k.slice(i + 2));
    return cellsOf(map[k.slice(0, i)])[n] || null;
  }
  function boxOfKey(id, k) { var i = k.indexOf("#c"); return (INDEX[id] || {})[i < 0 ? k : k.slice(0, i)] || null; }
  function setHTML(node, t) {        // 보관한 글을 그 자리에 — 같으면 건드리지 않음(키워드 · 나타나는 효과가 걸린 글을 쓸데없이 갈지 않음) · 편집 중인 글은 그대로
    if (!node || node.hasAttribute("data-pk-edit")) return;
    origOf(node);
    if (t === undefined) { if (node.__pkT !== undefined) { node.innerHTML = node.__pkOrig; node.__pkT = undefined; } return; }
    var want = sanitize(t, allowFor(node));
    if (node.__pkT !== want) { node.innerHTML = want; node.__pkT = want; }
  }
  function boxHasCopy(box) { return Boolean(box && $("[data-info-copy]", box)); }
  function cellEdited(id, key) { return Object.keys(VAL.pages[id] || {}).some(function (k) { return k.indexOf(key + "#c") === 0 && VAL.pages[id][k].t !== undefined; }); }
  var holding = 0;
  function hold(fn) {         // 한 단계로 묶음(화면 틀의 history.hold) — 안에서 다시 불러도 한 번만 묶음
    if (holding || !(D.history && typeof D.history.hold === "function")) return fn();
    holding++;
    try { return D.history.hold(fn); } finally { holding--; }
  }
  function moved(p) { return Boolean(p.dx || p.dy); }
  function styled(p) { return Boolean((p.s && p.s !== 100) || p.c || p.f || p.l || p.w || p.a); }

  // 저장소는 거름(sanitize)에 쓰는 값들이 정해진 뒤에 엶 — 앞에서 열면 불러온 글이 거름에서 떨어짐
  var ST = D.store("pick", { initial: { v: 1, all: {}, pages: {}, ps: {} }, clean: clean });
  var VAL = ST.get();

  /* ── 글꼴: 항목에 입힐 글꼴의 별칭(화면 틀의 글꼴 불러오기와 같은 주소 · 같은 갈래 나눔) ── */
  var faceMade = {};
  function nearest(list, want) { return (list && list.length ? list : [400]).slice().sort(function (a, b) { return Math.abs(a - want) - Math.abs(b - want) || b - a; })[0]; }
  function url(f, cls, w) {
    var u;
    if (f.fontsource) {
      var sub = (f.subsets && f.subsets[cls]) || "latin";
      u = FONTS.cdn + FONTS.fontsourcePattern.replace(/\{name\}/g, f.fontsource).replace("{version}", f.version).replace("{subset}", sub).replace("{weight}", String(w));
    } else {
      u = f.files[String(w)];
      if (!/^https:/.test(u)) u = FONTS.cdn + u;
    }
    return 'url("' + u + '")';
  }
  function addFace(name, src, slot, range, then) {
    try {
      var o = { weight: String(slot), style: "normal", display: "swap" };
      if (range) o.unicodeRange = range;
      var face = new FontFace(name, src, o);
      doc.fonts.add(face);
      face.load().then(then, function () { /* 못 불러오면 원래 글꼴로 보임 */ });
    } catch (e) { /* 그대로 */ }
  }
  function fontFamily(id) {
    var f = FONT_BY[id];
    if (!f) return "";
    var name = "PK-f-" + f.id;
    if (!faceMade[name] && window.FontFace) {
      faceMade[name] = true;
      [400, 700].forEach(function (slot) {
        var w = nearest(f.weights, slot);
        if (f.kind === "system") addFace(name, f.local.map(function (x) { return 'local("' + x + '")'; }).join(", "), slot, null, laterFit);
        else if (f.fontsource) (FONTS.classes || []).forEach(function (c) { if (f.for.indexOf(c.key) >= 0) addFace(name, url(f, c.key, w), slot, c.range, laterFit); });
        else addFace(name, url(f, "hangul", w), slot, null, laterFit);
      });
    }
    return '"' + name + '","Noto Sans KR","Malgun Gothic","맑은 고딕",sans-serif';
  }
  function rowFace(f) {
    var name = "PK-row-" + f.id;
    if (!faceMade[name] && window.FontFace) {
      faceMade[name] = true;
      var src = f.kind === "system" ? f.local.map(function (x) { return 'local("' + x + '")'; }).join(", ") : url(f, f.for.indexOf("hangul") >= 0 ? "hangul" : "latin", nearest(f.weights, 400));
      addFace(name, src, 400, null, null);
    }
    return 'font-family:"' + name + '","Noto Sans KR","Malgun Gothic",sans-serif';
  }
  var fitTimer = 0;
  function laterFit() { clearTimeout(fitTimer); fitTimer = setTimeout(function () { var id = D.current(); if (id) { fitLines(id); place(); } }, 120); }
  var FF_VARS = ["--ff", "--ff-title", "--ff-serif", "--ff-num", "--ff-nanum", "--ff-dot", "--ff-doc", "--ff-deco", "--ff-abbr"];

  /* ── 요소에 꼴을 입힘 ───────────────────────────────── */
  function prep(el) {     // 처음 꼴을 한 번만 재 둠(꼴을 입히기 전에)
    var c = el.__pk;
    if (c) return c;
    var cs = getComputedStyle(el);
    c = el.__pk = {
      pt: cs.getPropertyValue("--pt").trim(), fs: parseFloat(cs.fontSize) || 16,
      inl: { fs: el.style.fontSize, pl: el.style.paddingLeft, pr: el.style.paddingRight, ff: el.style.fontFamily, pt: el.style.getPropertyValue("--pt") },
      pl: parseFloat(cs.paddingLeft) || 0, pr: parseFloat(cs.paddingRight) || 0,
      fx: /flex/.test(cs.display) ? (/column/.test(cs.flexDirection) ? "col" : "row") : "",
      align: cs.textAlign, logoOnly: !hasText(el) && Boolean($("img", el))
    };
    c.direct = !c.pt;
    if (!c.direct) {            // 글자 크기가 --pt 를 따르는지 — 안 따르면 font-size 를 직접 바꿈
      el.style.setProperty("--pt", "calc(" + c.pt + " * 2)");
      c.direct = Math.abs(parseFloat(getComputedStyle(el).fontSize) - c.fs) < 0.5;
      if (c.inl.pt) el.style.setProperty("--pt", c.inl.pt); else el.style.removeProperty("--pt");
    }
    var blocks = $$("div,section,ul,ol,table,button,li", el).filter(function (x) { return !x.closest("svg"); });
    c.lineOk = !blocks.length && !c.logoOnly;
    return c;
  }
  function spaces(el) {     // 줄 나눔(<br>)을 지울 때 낱말이 붙지 않게 빈칸 자리를 하나씩 둠
    $$("br", el).forEach(function (br) {
      if (br.closest("[data-pk-edit]")) return;          // 고치는 중인 글에는 넣지 않음
      var nx = br.nextSibling;
      if (!(nx && nx.nodeType === 1 && nx.classList.contains("pk-sp"))) { var s = doc.createElement("span"); s.className = "pk-sp"; s.textContent = " "; br.parentNode.insertBefore(s, br.nextSibling); }
    });
  }
  function setAttr(el, name, v) { if (v) el.setAttribute(name, v); else el.removeAttribute(name); }
  /* 쪽마다의 글 전체 배율 — 머리 줄의 「글자 크게」 「글자 작게」를 고른 것 없이 누른 값(% · 틀의 요소인 쪽 제목 · 자료 이름 줄 · 위 띠는 빼고 그 쪽의 글 상자 모두에 곱함) */
  function pageScale(id) { var n = VAL.ps && VAL.ps[id]; return typeof n === "number" && n > 0 ? n : 100; }
  function scaledBy(el) { return isFrameKey(keyOf(el)) ? 100 : pageScale(PAGE_OF.get(el)); }
  function paint(el, p, lwNow, raw) {      // raw = 쪽 전체 배율을 곱하지 않은 처음 모습(넘침을 견줄 때)
    if (!isInfo(el) && !boxHasCopy(el)) setHTML(textTarget(el), p.t);      // 고친 글(정보 항목 · 따라 쓰는 글은 E_info 몫)
    var c = prep(el), s = el.style;
    // 자리 — translate 속성(무대 단위)
    if (moved(p)) { s.setProperty("--pk-dx", String(p.dx || 0)); s.setProperty("--pk-dy", String(p.dy || 0)); el.setAttribute("data-pk-mv", ""); }
    else { s.removeProperty("--pk-dx"); s.removeProperty("--pk-dy"); el.removeAttribute("data-pk-mv"); }
    // 글자 크기
    var k = ((p.s || 100) / 100) * ((raw ? 100 : scaledBy(el)) / 100);
    if (Math.abs(k - 1) < 0.001) k = 0;
    if (k && c.direct) s.fontSize = (c.fs * k).toFixed(2) + "px"; else s.fontSize = c.inl.fs;
    // --pt 도 함께 곱함 — 상자의 글자 크기가 --pt 를 따르지 않아도(direct) 안쪽 자식이 calc(N*var(--pt)) 로 자기 크기를 가진 경우가 있음(겹쳐 곱해지지 않음: 상자는 px · 자식은 --pt)
    if (k && c.pt) s.setProperty("--pt", "calc(" + c.pt + " * " + k + ")"); else if (c.inl.pt) s.setProperty("--pt", c.inl.pt); else s.removeProperty("--pt");
    // CI 크기 — 정보 항목 상자는 그 상자의 배율로 CI 그림의 높이도 바꿈(E_pick.css 의 --pk-ci · 요소 자체에 걸어 E_info 가 안쪽을 다시 그려도 남음) · 쪽 전체 배율은 글만이라 CI 에는 곱하지 않음
    var kci = p.s && p.s !== 100 ? p.s / 100 : 0;
    if (kci && isInfo(el)) { s.setProperty("--pk-ci", String(kci)); el.setAttribute("data-pk-ci", ""); } else { s.removeProperty("--pk-ci"); el.removeAttribute("data-pk-ci"); }
    // 글자색
    var col = p.c ? (ROLE_BY[p.c] ? ROLE_BY[p.c].css : p.c) : "";
    if (col) { s.setProperty("--pk-c", col); el.setAttribute("data-pk-c", ""); } else { s.removeProperty("--pk-c"); el.removeAttribute("data-pk-c"); }
    // 글꼴
    var ff = p.f ? fontFamily(p.f) : "";
    FF_VARS.forEach(function (v) { if (ff) s.setProperty(v, ff); else s.removeProperty(v); });
    s.fontFamily = ff || c.inl.ff;
    // 굵기 · 정렬
    setAttr(el, "data-pk-w", p.w || "");
    setAttr(el, "data-pk-a", p.a || "");
    setAttr(el, "data-pk-z", p.z || "");          // 겹침 차례(z-index 로만 · E_pick.css)
    setAttr(el, "data-pk-fx", (p.a || p.l) && c.fx ? c.fx : "");
    // 줄 수
    var l = c.lineOk && !el.classList.contains("pk-editing") ? p.l || "" : "";      // 고치는 동안은 줄 수 설정을 잠시 끔
    if (l) spaces(el);
    setAttr(el, "data-pk-l", l);
    var lw = l === "2" ? (lwNow || p.lw || 0) : 0;
    if (lw) {
      var inner = el.clientWidth - c.pl - c.pr;
      if (!(inner > 0)) inner = parseFloat(getComputedStyle(el).width) - c.pl - c.pr;
      var extra = Math.max(0, inner - lw), al = p.a || (c.align === "center" ? "c" : /right|end/.test(c.align) ? "r" : "l");
      var L = al === "c" ? extra / 2 : al === "r" ? extra : 0, R = extra - L;
      s.paddingLeft = (c.pl + L).toFixed(1) + "px"; s.paddingRight = (c.pr + R).toFixed(1) + "px";
    } else { s.paddingLeft = c.inl.pl; s.paddingRight = c.inl.pr; }
  }
  function clear(el) { if (el.__pk) paint(el, {}); }
  function isInfo(el) { return el.hasAttribute("data-info") || el.hasAttribute("data-slot"); }
  function logos(el) { return $$("img.e-info__logo", el).filter(function (i) { return i.getClientRects().length && getComputedStyle(i).display !== "none"; }); }

  /* 화면에 보이는 쪽에서만 재는 것 — 글의 줄 수 · 넘침(무대 단위 px) */
  function textRects(el) {
    var out = [], w = doc.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), n, rg = doc.createRange();
    while ((n = w.nextNode())) {
      if (!n.nodeValue.trim() || n.parentNode.closest("svg,script,style")) continue;
      rg.selectNodeContents(n);
      Array.prototype.forEach.call(rg.getClientRects(), function (r) { if (r.width > 0.5 && r.height > 0.5) out.push(r); });
    }
    return out;
  }
  function lineCount(el) {
    var tops = textRects(el).map(function (r) { return (r.top + r.bottom) / 2; }).sort(function (a, b) { return a - b; });
    var hs = textRects(el).map(function (r) { return r.height; }), h = hs.length ? Math.min.apply(null, hs) : 1;
    var n = 0, last = -1e9;
    tops.forEach(function (t) { if (t - last > h * 0.5) { n++; last = t; } });
    return n;
  }
  function spill(el, k) {     // 글이 상자 밖으로 나간 길이(무대 px)
    var b = el.getBoundingClientRect(), rs = textRects(el);
    if (!rs.length || !k) return 0;
    var L = Infinity, R = -Infinity, T = Infinity, B = -Infinity;
    rs.forEach(function (r) { L = Math.min(L, r.left); R = Math.max(R, r.right); T = Math.min(T, r.top); B = Math.max(B, r.bottom); });
    return Math.max(0, b.left - L, R - b.right, b.top - T, B - b.bottom) / k;
  }
  function outStage(el, k) {     // 글과 CI 그림이 무대 밖으로 나간 길이(무대 px)
    var st = el.closest(".stage"), rs = textRects(el).concat(logos(el).map(function (i) { return i.getBoundingClientRect(); }));
    if (!st || !rs.length || !k) return 0;
    var b = st.getBoundingClientRect(), o = 0;
    rs.forEach(function (r) { o = Math.max(o, b.left - r.left, r.right - b.right, b.top - r.top, r.bottom - b.bottom); });
    return Math.max(0, o) / k;
  }
  function textWidth(el, k) {
    var rs = textRects(el);
    if (!rs.length || !k) return 0;
    var L = Infinity, R = -Infinity;
    rs.forEach(function (r) { L = Math.min(L, r.left); R = Math.max(R, r.right); });
    return (R - L) / k;
  }
  /* 「두 줄」의 글 폭 — 한 줄 폭의 절반에서 시작해 두 줄이 될 때까지 넓히고 좁힘 */
  function twoLineWidth(el, p, k) {
    var one = {}; Object.keys(p).forEach(function (x) { one[x] = p[x]; }); one.l = "1";
    paint(el, one);
    var W = textWidth(el, k), c = prep(el), inner = el.clientWidth - c.pl - c.pr;
    if (!W || !(inner > 0)) return 0;
    var lw = Math.min(inner, W / 2 + Math.max(8, W * 0.04));
    for (var i = 0; i < 14; i++) {
      paint(el, p, lw);
      var n = lineCount(el);
      if (n === 2 || (n > 2 && lw >= inner)) break;
      if (n > 2) lw = Math.min(inner, lw * 1.07 + 2);
      else lw = lw * 0.93;
    }
    return Math.round(lw * 2) / 2;
  }
  /* 지금 쪽의 「두 줄」 상자를 지금 글꼴로 다시 맞추고, 넘친 상자를 셈 */
  var SPILL = {};
  function fitLines(id) {
    var k = D.scale(id), map = INDEX[id] || {};
    if (!k) return;
    SPILL = {};
    Object.keys(map).forEach(function (key) {
      var el = map[key], p = eff(id, key);
      var psOn = scaledBy(el) !== 100;
      if ((!any(p) && !cellEdited(id, key) && !psOn) || !visibleBox(el)) return;
      if (p.l === "2" && prep(el).lineOk) { var lw = twoLineWidth(el, p, k); paint(el, p, lw); el.__pk.lwNow = lw; }
      if (styled(p) || texted(p) || cellEdited(id, key) || psOn) {      // 글이 상자 밖으로 · 글이나 CI 가 무대 밖으로 — 처음 모습보다 더 나간 만큼
        var c0 = prep(el);
        if (c0.base0 === undefined) { paint(el, {}, 0, true); c0.base0 = spill(el, k); c0.baseO0 = outStage(el, k); paint(el, p, c0.lwNow); }
        var now = spill(el, k), nowO = outStage(el, k);
        if (nowO > c0.baseO0 + 2) SPILL[key] = { o: true, n: Math.round(nowO - c0.baseO0) };
        else if (now > c0.base0 + 2) SPILL[key] = { o: false, n: Math.round(now - c0.base0) };
      }
    });
  }
  var CELLS_SET = {};
  function paintPage(id) {
    var map = INDEX[id] || {};
    Object.keys(map).forEach(function (key) {
      var el = map[key], p = eff(id, key);
      if (any(p) || scaledBy(el) !== 100) paint(el, p, 0); else clear(el);          // 보이지 않는 쪽은 보관한 글 폭(lw)으로 — PDF 와 같은 모습
    });
    var want = [], pg = VAL.pages[id] || {};               // 표의 칸 글
    Object.keys(pg).forEach(function (k) { if (k.indexOf("#c") < 0 || pg[k].t === undefined) return; var c = resolve(id, k); if (c) { setHTML(c, pg[k].t); want.push(c); } });
    (CELLS_SET[id] || []).forEach(function (c) { if (want.indexOf(c) < 0) setHTML(c, undefined); });
    CELLS_SET[id] = want;
    retitleSync(id);
    if (id === D.current()) fitLines(id);
  }
  var retitled = {};
  function retitleSync(id) {         // 고친 쪽 제목을 쪽 목록 이름에도(화면 틀의 retitle 이 있을 때만)
    if (typeof D.retitle !== "function") return;
    var p = VAL.pages[id] && VAL.pages[id]["frame:title"], t = p && p.t !== undefined ? plainOf(p.t, true) : null;
    if (t === null && !has(retitled, id)) return;
    if (retitled[id] === t) return;
    try { D.retitle(id, t); } catch (e) { return; }
    if (t === null) delete retitled[id]; else retitled[id] = t;
  }

  /* ── 고른 상자 · 표시 ──────────────────────────────── */
  var picked = null, pickedPage = null, lastClick = null, box = null, tag = null, guides = [];
  function fitOf(el) { var s = el && el.closest(".stage-fit"); return s; }
  function ensureBox(el) {
    var fit = fitOf(el);
    if (!fit) return;
    if (!box) {
      box = doc.createElement("div"); box.className = "pk-box"; box.setAttribute("aria-hidden", "true");
      tag = doc.createElement("span"); tag.className = "pk-tag"; box.appendChild(tag);
    }
    if (box.parentNode !== fit) fit.appendChild(box);
  }
  function place() {
    if (!picked || !box || !box.parentNode) return;
    if (!visibleBox(picked)) { unpick(); return; }
    var f = box.parentNode.getBoundingClientRect(), r = picked.getBoundingClientRect();
    box.style.left = (r.left - f.left) + "px"; box.style.top = (r.top - f.top) + "px";
    box.style.width = r.width + "px"; box.style.height = r.height + "px";
    box.classList.toggle("pk-box--below", r.top - f.top < 26);
    var room = f.right - r.left, wide = Math.max(80, Math.min(420, f.width - 8));       // 꼬리표가 무대 오른쪽 밖으로 잘리지 않게 — 자리가 모자라면 상자 오른쪽 끝에 맞춤
    tag.style.maxWidth = wide + "px";
    box.classList.toggle("pk-box--r", room < Math.min(wide, tag.scrollWidth + 4) && r.right - f.left > room);
  }
  function frameName(k) { return FRAME_KEYS[k] || ""; }
  function framePages(k) { return D.order.filter(function (id) { return INDEX[id] && INDEX[id][k]; }).length; }
  function paintTag() {       // 틀의 요소는 지금 범위를 꼬리표에 — 「모든 본문 쪽」 / 「이 쪽만」
    if (!picked || !tag) return;
    var k = keyOf(picked);
    tag.textContent = nameOf(picked) + (edit && edit.box === picked ? " · 글 고치는 중" : isFrameKey(k) ? (scopeNow() === "page" ? " · 이 쪽만" : " · 모든 본문 쪽") : "");
    place();
  }
  function pick(el, opt) {
    if (!el) return unpick();
    var same = picked === el;
    if (picked && !same) picked.classList.remove("pk-sel");
    picked = el; pickedPage = PAGE_OF.get(el);
    el.classList.add("pk-sel");
    ensureBox(el); paintTag();
    place();
    D.tree.add(node(isFrameKey(keyOf(el))));         // 틀의 요소면 「전체에 적용 / 이 쪽만」을 보임
    if (!same) D.tree.select("pick", { open: true });  // 새 상자를 고른 때만 접힌 패널을 엶(좁은 화면은 화면 틀이 알림)
    else if (D.tree.current() !== "pick") D.tree.select("pick");
    else D.tree.refresh();
  }
  function unpick() {
    if (!picked) return;
    picked.classList.remove("pk-sel");
    picked = null; pickedPage = null; undo = null;
    if (box && box.parentNode) box.parentNode.removeChild(box);
    hideGuides();
    D.tree.add(node(false));
    if (D.tree.current() === "pick") D.tree.refresh();
  }

  /* ── 누르기 · 끌기 ────────────────────────────────── */
  function hits(x, y) {
    var id = D.current(), map = INDEX[id] || {}, out = [];
    Object.keys(map).forEach(function (k) {
      var el = map[k];
      if (!visibleBox(el)) return;
      var r = el.getBoundingClientRect();
      if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom && r.width && r.height) out.push({ el: el, a: r.width * r.height });
    });
    return out.sort(function (a, b) { return a.a - b.a; }).map(function (h) { return h.el; });
  }
  var press = null, suppress = false, saveTimer = 0;
  function editing() { return D.mode() === "edit" && !app.classList.contains("is-full"); }
  view.addEventListener("pointerdown", function (e) {
    if (!editing() || (e.pointerType === "mouse" && e.button !== 0)) return;
    var st = D.stage();
    if (!st || !st.contains(e.target)) return;
    if (edit && edit.node.contains(e.target)) return;          // 고치는 글 안 — 커서 · 글 고르기는 브라우저 그대로
    var inter = Boolean(e.target.closest("button,a,input,select,textarea,label,[role=button],[contenteditable]"));
    var list = hits(e.clientX, e.clientY);
    var target = picked && list.indexOf(picked) >= 0 ? picked : list[0] || null;
    press = { id: e.pointerId, x: e.clientX, y: e.clientY, list: list, el: target, inter: inter, moved: false, touch: e.pointerType !== "mouse", alt: e.altKey };
    if (target && press.touch && target !== picked) press.noDrag = true;    // 터치는 먼저 눌러 고른 뒤 끎(그래야 무대를 밀어 올릴 수 있음)
    if (target && !inter && !press.touch) e.preventDefault();               // 글이 드래그 선택되지 않게
    if (target) app.classList.add("pk-press");
  });
  doc.addEventListener("selectstart", function (e) { if (press && press.el) e.preventDefault(); });
  window.addEventListener("pointermove", function (e) {
    if (!press || e.pointerId !== press.id) return;
    var dx = e.clientX - press.x, dy = e.clientY - press.y;
    if (!press.moved) {
      if (!press.el || press.noDrag || Math.sqrt(dx * dx + dy * dy) <= 6) return;
      press.moved = true;
      if (picked !== press.el) pick(press.el);
      var p = eff(pickedPage, keyOf(picked)), k = D.scale(pickedPage);
      press.k = k; press.base = { dx: p.dx || 0, dy: p.dy || 0 }; press.p = p;
      var st = D.stage(pickedPage), sr = st.getBoundingClientRect(), r = picked.getBoundingClientRect();
      press.rect = { l: (r.left - sr.left) / k - press.base.dx, t: (r.top - sr.top) / k - press.base.dy, w: r.width / k, h: r.height / k };
      press.lines = snapLines(picked, sr, k);
      app.classList.add("pk-dragging");
    }
    e.preventDefault();
    if (e.shiftKey) { if (Math.abs(dx) >= Math.abs(dy)) dy = 0; else dx = 0; }          // Shift 를 누르고 끌면 가로나 세로 한 방향으로만(PPT 와 같음)
    var ndx = press.base.dx + dx / press.k, ndy = press.base.dy + dy / press.k;
    // 붙기: 화면 6 px 안의 선에만 · 그 방향으로 움직이고 있을 때만(곧장 아래로 끌면 가로로 밀리지 않게) · Alt 는 붙지 않음
    var sn = e.altKey ? null : snap(press.rect, ndx, ndy, press.lines, 6 / press.k, Math.abs(dx) >= 3, Math.abs(dy) >= 3);
    if (sn) { ndx = sn.dx; ndy = sn.dy; }
    var c = clamp(press.rect, ndx, ndy);
    press.dx = c.dx; press.dy = c.dy;
    var q = {}; Object.keys(press.p).forEach(function (x) { q[x] = press.p[x]; }); q.dx = c.dx; q.dy = c.dy;
    paint(picked, q, picked.__pk && picked.__pk.lwNow);
    place(); showGuides(sn, press.k);
  }, { passive: false });
  function endPress(e, cancel) {
    if (!press || (e && e.pointerId !== press.id)) return;
    var pr = press; press = null;
    app.classList.remove("pk-press", "pk-dragging");
    hideGuides();
    if (pr.moved) {
      if (pr.inter) { suppress = true; setTimeout(function () { suppress = false; }, 300); }      // 단추 위에서 시작한 끌기는 단추를 누른 것으로 치지 않음
      if (cancel) { paint(picked, eff(pickedPage, keyOf(picked))); place(); return; }
      commit({ dx: round(pr.dx), dy: round(pr.dy) }, "상자 옮김");
      return;
    }
    if (cancel || pr.inter) return;
    if (!pr.list.length) { unpick(); lastClick = null; return; }
    var near = lastClick && Math.abs(lastClick.x - pr.x) < 5 && Math.abs(lastClick.y - pr.y) < 5;
    if (near && Date.now() - lastClick.t < 500 && picked && pr.list.indexOf(picked) >= 0) {      // 두 번 누름 = 글 편집(바깥 상자로 넘어가지 않음)
      // 이미 골라 둔 상자를 한참 뒤에 두 번 누르면 첫 누름이 바깥 상자로 넘어가 있음 — 두 번 누름을 시작하기 앞에 골라 둔 상자를 고침
      var tgt = lastClick.prev && lastClick.prev !== picked && pr.list.indexOf(lastClick.prev) >= 0 && visibleBox(lastClick.prev) ? lastClick.prev : picked;
      lastClick = null;
      if (tgt !== picked) pick(tgt);
      startEdit(tgt, pr.x, pr.y); return;
    }
    var i = pr.list.indexOf(picked), next = near && i >= 0 ? pr.list[(i + 1) % pr.list.length] : pr.list[0];   // 같은 자리를 다시 누르면 바로 바깥 상자
    lastClick = { x: pr.x, y: pr.y, t: Date.now(), prev: near && i >= 0 ? picked : null };
    pick(next);
  }
  window.addEventListener("pointerup", function (e) { endPress(e, false); });
  window.addEventListener("pointercancel", function (e) { endPress(e, true); });
  window.addEventListener("click", function (e) { if (suppress) { suppress = false; e.preventDefault(); e.stopPropagation(); } }, true);
  function round(v) { return Math.round(v * 2) / 2; }
  function clamp(r, dx, dy) {     // 무대(1920 × 1080) 밖으로 나가지 않게 — 처음부터 밖에 걸친 상자는 처음 자리까지는 둠
    var lo = Math.min(0, -r.l), hi = Math.max(0, 1920 - (r.l + r.w)), lo2 = Math.min(0, -r.t), hi2 = Math.max(0, 1080 - (r.t + r.h));
    return { dx: Math.max(lo, Math.min(hi, dx)), dy: Math.max(lo2, Math.min(hi2, dy)) };
  }
  /* 살짝 붙는 안내선(추론) — 무대 가운데선 · 다른 글 상자의 가장자리와 가운데 · Alt 를 누르면 붙지 않음 */
  function snapLines(el, sr, k) {
    var xs = [0, 960, 1920], ys = [0, 540, 1080], id = PAGE_OF.get(el);
    Object.keys(INDEX[id] || {}).forEach(function (key) {
      var o = INDEX[id][key];
      if (o === el || !visibleBox(o) || o.contains(el) || el.contains(o)) return;
      var r = o.getBoundingClientRect(), l = (r.left - sr.left) / k, t = (r.top - sr.top) / k, w = r.width / k, h = r.height / k;
      xs.push(l, l + w / 2, l + w); ys.push(t, t + h / 2, t + h);
    });
    return { xs: xs, ys: ys };
  }
  function snap(r, dx, dy, lines, tol, ax, ay) {
    var bx = null, by = null;
    if (ax) [r.l + dx, r.l + dx + r.w / 2, r.l + dx + r.w].forEach(function (v) { lines.xs.forEach(function (x) { var d = x - v; if (Math.abs(d) <= tol && (!bx || Math.abs(d) < Math.abs(bx.d))) bx = { d: d, x: x }; }); });
    if (ay) [r.t + dy, r.t + dy + r.h / 2, r.t + dy + r.h].forEach(function (v) { lines.ys.forEach(function (y) { var d = y - v; if (Math.abs(d) <= tol && (!by || Math.abs(d) < Math.abs(by.d))) by = { d: d, y: y }; }); });
    if (!bx && !by) return null;
    return { dx: dx + (bx ? bx.d : 0), dy: dy + (by ? by.d : 0), x: bx && bx.x, y: by && by.y };
  }
  function showGuides(sn, k) {
    hideGuides();
    if (!sn || !box || !box.parentNode) return;
    var fit = box.parentNode, st = D.stage(pickedPage), f = fit.getBoundingClientRect(), sr = st.getBoundingClientRect();
    function line(vert, at) {
      var g = doc.createElement("i"); g.className = "pk-guide " + (vert ? "pk-guide--v" : "pk-guide--h"); g.setAttribute("aria-hidden", "true");
      if (vert) g.style.left = (sr.left - f.left + at * k) + "px"; else g.style.top = (sr.top - f.top + at * k) + "px";
      fit.appendChild(g); guides.push(g);
    }
    if (sn.x !== null && sn.x !== undefined) line(true, sn.x);
    if (sn.y !== null && sn.y !== undefined) line(false, sn.y);
  }
  function hideGuides() { guides.forEach(function (g) { if (g.parentNode) g.parentNode.removeChild(g); }); guides = []; }

  /* 화살표 키 — 고른 상자가 있을 때만 가져감(그때는 쪽이 넘어가지 않음) · Shift 는 크게 · Esc 는 풀기 */
  window.addEventListener("keydown", function (e) {
    if (edit && !edit.node.contains(e.target)) {
      var tg = e.target, lost = !tg || tg === doc.body || tg === doc.documentElement || tg === doc || tg === window;
      var zy = (e.ctrlKey || e.metaKey) && /^[zZyY]$/.test(e.key);
      if (zy && !(tg && (tg.tagName === "INPUT" || tg.tagName === "TEXTAREA" || tg.isContentEditable))) finishEdit(true);       // 초점이 글 밖에 있을 때의 되돌리기 — 치던 글을 먼저 정해 두어 버려지지 않게(되돌리면 고치기 앞 글 · 다시 하면 고친 글)
      else if (lost && edit.node.isConnected && !/^(Shift|Control|Alt|Meta|CapsLock|Tab)$/.test(e.key)) {       // 글 자리가 초점을 잃음(누른 곳 없이 body 로) — 이 키가 쪽을 넘기지 않게 막음 · 나무 · 목록 · 단추에 초점이 있을 때는 건드리지 않음
        e.preventDefault(); e.stopPropagation();
        if (e.key === "Escape") { finishEdit(false); return; }
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { finishEdit(true); return; }
        try { edit.node.focus({ preventScroll: true }); } catch (x) { edit.node.focus(); }
        caretAt(edit.node);
        return;
      }
    }
    if (edit && edit.node.contains(e.target)) {          // 고치는 중 — 쪽 넘김 · 옮기기 키를 아무도 받지 않게 여기서 멈춤 · 한글 조합 중의 Esc 는 조합에 맡김
      e.stopPropagation();
      if ((e.isComposing || e.keyCode === 229) && (e.key === "Enter" || e.code === "Enter" || e.code === "NumpadEnter") && (e.ctrlKey || e.metaKey)) { e.preventDefault(); edit.afterIme = true; setTimeout(function () { if (edit && edit.afterIme) finishEdit(true); }, 400); return; }       // 조합이 끝나면(compositionend) 바로 · 끝남을 알리지 않는 입력기는 0.4초 뒤      // 한글 조합 중의 Ctrl+Enter — 조합이 끝난 바로 뒤에 정함
      if (e.isComposing || e.keyCode === 229) return;
      if (e.key === "Escape") { e.preventDefault(); finishEdit(false); }
      else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); finishEdit(true); }
      else if (e.key === "Enter") { e.preventDefault(); doc.execCommand("insertLineBreak"); }
      return;
    }
    if (pendingMove && (e.ctrlKey || e.metaKey) && /^[zZyY]$/.test(e.key)) flushMove();
    if (picked && editing() && !e.ctrlKey && !e.metaKey && !e.altKey && (e.key === "Enter" || e.key === "F2")) {
      var ae = doc.activeElement;
      if (!ae || ae === doc.body || (D.stage(pickedPage) && D.stage(pickedPage).contains(ae))) { if (startEdit(picked)) { e.preventDefault(); e.stopPropagation(); } return; }
    }
    if (!picked || !editing() || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target, tag2 = t && t.tagName;
    if (tag2 === "INPUT" || tag2 === "SELECT" || tag2 === "TEXTAREA" || (t && t.isContentEditable)) return;
    if (t && t.closest && t.closest('[role="tree"],[role="listbox"],[role="separator"],[role="tablist"]')) return;
    if (e.key === "Escape") { if (press) { endPress({ pointerId: press.id }, true); } else unpick(); e.preventDefault(); e.stopPropagation(); return; }
    var d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!d) return;
    e.preventDefault(); e.stopPropagation();
    var step = e.shiftKey ? 40 : 4, p = eff(pickedPage, keyOf(picked)), k = D.scale(pickedPage);
    var st = D.stage(pickedPage), sr = st.getBoundingClientRect(), r = picked.getBoundingClientRect();
    var rect = { l: (r.left - sr.left) / k - (p.dx || 0), t: (r.top - sr.top) / k - (p.dy || 0), w: r.width / k, h: r.height / k };
    var c = clamp(rect, (p.dx || 0) + d[0] * step, (p.dy || 0) + d[1] * step);
    var q = copy(p); q.dx = c.dx; q.dy = c.dy;
    pendingMove = { dx: c.dx, dy: c.dy };
    // 보관하기 전에도 다음 누름이 이 값에서 이어지게 VAL 에 바로 씀
    write(VAL, keyOf(picked), pickedPage, { dx: c.dx, dy: c.dy });
    paint(picked, q, picked.__pk && picked.__pk.lwNow); place(); paintPos();
    clearTimeout(saveTimer);
    saveTimer = setTimeout(flushMove, 350);
  }, true);

  /* ── 값 쓰기 ──────────────────────────────────────── */
  function scopeNow() {
    var b = panelEl && $('.pn-scope [aria-pressed="true"]', panelEl);
    return b ? b.getAttribute("data-scope") : lastScope;
  }
  var lastScope = "global";
  function dflt(x) { return x === "s" ? 100 : x === "dx" || x === "dy" || x === "lw" ? 0 : ""; }
  var change = null, undo = null, pkMsg = "";
  function write(o, key, id, props) {     // props 의 값을 그 층에 씀 — 틀의 요소는 범위(전체 / 이 쪽)를 따름, 그 밖은 늘 그 쪽만
    var all = isFrameKey(key) && scopeNow() !== "page";
    if (o === VAL) {        // 한 번의 옮김 · 꾸밈(화살표를 이어 누른 것은 한 번)의 앞 모습
      if (!change) change = { snap: D.history ? null : copy(VAL), key: key, all: all, moved: false };
      if (has(props, "dx") || has(props, "dy")) change.moved = true;
    }
    var page = o.pages[id] || (o.pages[id] = {}), pe = page[key] || (page[key] = {});
    if (all) {
      var ae = o.all[key] || (o.all[key] = {});
      Object.keys(props).forEach(function (x) { if (props[x] === undefined || props[x] === dflt(x)) delete ae[x]; else ae[x] = props[x]; delete pe[x]; });
    } else Object.keys(props).forEach(function (x) {
      var inAll = isFrameKey(key) && o.all[key] && has(o.all[key], x);      // 전체 값이 있으면 「처음대로」도 이 쪽 값으로 남겨 전체 값을 덮음
      if (props[x] === undefined || (props[x] === dflt(x) && !inAll)) delete pe[x]; else pe[x] = props[x];
    });
    if (!Object.keys(pe).length) delete page[key];
    if (!Object.keys(page).length) delete o.pages[id];
    if (o.all[key] && !Object.keys(o.all[key]).length) delete o.all[key];
  }
  function save(label, group) {        // 값을 보관 — 되돌리기 한 단계(label = 알림 줄의 「되돌림 — 이름」 · group = 이어 누른 화살표를 한 단계로)
    var o = { label: label || "고른 항목" };
    if (group) { o.group = group; o.gap = 800; }
    ST.set(VAL, o); reread(); afterSave();
  }
  function resetEverywhere(key, props) {     // 틀의 요소를 「전체에 적용」에서 처음으로 — 전체 값과 쪽마다의 값을 함께 지움
    if (!change) change = { snap: D.history ? null : copy(VAL), key: key, all: true, moved: props.indexOf("dx") >= 0 };
    function strip(m) { if (!m || !m[key]) return; props.forEach(function (x) { delete m[key][x]; }); if (!Object.keys(m[key]).length) delete m[key]; }
    strip(VAL.all);
    Object.keys(VAL.pages).forEach(function (id) { strip(VAL.pages[id]); if (!Object.keys(VAL.pages[id]).length) delete VAL.pages[id]; });
  }
  function hasAnywhere(key, props) {
    function hit(m) { return m && m[key] && props.some(function (x) { var v = m[key][x]; return v !== undefined && v !== dflt(x); }); }
    return hit(VAL.all) || Object.keys(VAL.pages).some(function (id) { return hit(VAL.pages[id]); });
  }
  var POS = ["dx", "dy"], LOOKS = ["s", "c", "f", "l", "lw", "w", "a"];
  function writeText(id, key, t) {      // 글은 늘 그 쪽에만(쪽 제목도)
    if (!change) change = { snap: D.history ? null : copy(VAL), key: key, all: false, moved: false, text: true };
    var page = VAL.pages[id] || (VAL.pages[id] = {}), pe = page[key] || (page[key] = {});
    if (t === undefined) delete pe.t; else pe.t = t;
    if (!Object.keys(pe).length) delete page[key];
    if (!Object.keys(page).length) delete VAL.pages[id];
  }
  var NAMES = { s: "크기", c: "글자색", f: "글꼴", l: "줄 수", w: "굵기", a: "정렬", z: "겹침 차례", dx: "상자 옮김", dy: "상자 옮김" };
  function commit(props, label) {
    if (!picked) return;
    var key = keyOf(picked);
    if (props.l === "2" || (props.l === undefined && eff(pickedPage, key).l === "2")) {     // 두 줄이면 지금 글꼴로 글 폭을 재서 함께 보관(PDF · 다른 쪽에서도 같은 줄)
      var q = eff(pickedPage, key); Object.keys(props).forEach(function (x) { q[x] = props[x]; });
      var lw = twoLineWidth(picked, q, D.scale(pickedPage));
      if (lw) props.lw = lw;
    } else if (props.l !== undefined) props.lw = undefined;
    write(VAL, key, pickedPage, props);
    save(label || NAMES[Object.keys(props)[0]] || "고른 항목");
  }
  var saidNow = false;
  function afterSave() {
    var ch = change; change = null;
    if (picked && !visibleBox(picked)) unpick();
    place();
    if (ch) undo = ch.all ? { snap: ch.snap, key: ch.key } : null;      // 알림 줄의 「되돌리기」는 「전체에 적용」으로 바꾼 틀의 요소 한 번만(history 가 있으면 history.undo)
    if (D.tree.current() === "pick") D.tree.refresh();
    var k = picked && keyOf(picked), m = panelEl && $(".pn-msg", panelEl), msgs = [];
    if (ch && ch.text && ch.key === "frame:title") msgs.push("쪽 제목의 글은 이 쪽에만 바뀜");
    else if (ch && isFrameKey(ch.key)) msgs.push(ch.all ? "모든 본문 쪽 " + framePages(ch.key) + "개의 " + frameName(ch.key) + "이 함께 바뀜 — 이 쪽만 바꾸려면 위 「이 쪽만」" : "이 쪽의 " + frameName(ch.key) + "만 바뀜 — 다른 쪽은 그대로");
    if (k && SPILL[k]) msgs.push("「" + nameOf(picked) + "」 " + (SPILL[k].o ? "무대 밖으로 " + SPILL[k].n + " px 나감 — 크기를 줄이거나 자리를 옮김" : "글이 상자 밖으로 " + SPILL[k].n + " px 넘침 — 글자 크기를 줄이거나 줄 수를 바꿈"));
    if (ch && ch.moved && k === ch.key) {
      var cov = covered(picked);
      if (cov >= 0.3) msgs.push("「" + nameOf(picked) + "」 넓이의 " + Math.round(cov * 100) + " % 가 다른 상자에 가려짐 — 「겹침 차례」에서 「맨 앞으로」");
    }
    if (msgs.length) { pkMsg = msgs.join(" · "); D.say(pkMsg); saidNow = true; }
    else if (pkMsg && m && m.textContent === pkMsg) { pkMsg = ""; D.say(""); }      // 넘침 · 가림이 풀리면 앞의 알림을 지움
    undoButton();
  }
  /* 알림 줄 끝의 「되돌리기」 — 방금 한 번의 옮김 · 꾸밈만(쌓지 않음) */
  function undoButton() {
    var m = panelEl && $(".pn-msg", panelEl);
    if (!m) return;
    var b = $("[data-pk-do=undo]", m);
    if (!undo || !pkMsg || m.textContent.indexOf(pkMsg) !== 0) { if (b) b.parentNode.removeChild(b); return; }
    if (!b) { m.insertAdjacentHTML("beforeend", ' <button type="button" class="pk-undo" data-pk-do="undo">되돌리기</button>'); }
  }
  function doUndo() {
    if (!undo) return;
    if (D.history && typeof D.history.undo === "function") { undo = null; pkMsg = ""; D.history.undo(); return; }      // 되돌리는 길을 하나로
    var name = frameName(undo.key);
    VAL = undo.snap; undo = null; change = null;
    pkMsg = ""; save("되돌림");
    D.say("되돌림 — 모든 본문 쪽의 " + name + "이 바꾸기 앞 모습으로");
  }
  /* 고른 상자가 다른 상자에 가려진 넓이의 몫 — 위에 그려지는 것만(겹침 차례 · 쪽 파일의 순서) · 글이 없고 바탕도 없는 상자는 셈하지 않음 */
  function zOf(el) { var z = parseFloat(getComputedStyle(el).zIndex); return isNaN(z) ? 0 : z; }
  function covered(el) {
    var r = el.getBoundingClientRect(), A = r.width * r.height, st = el.closest(".stage"), ze = zOf(el), sum = 0;
    if (!A || !st) return 0;
    $$(".abs", st).forEach(function (o) {
      if (o === el || o.contains(el) || el.contains(o) || !visibleBox(o)) return;
      var zo = zOf(o), after = Boolean(el.compareDocumentPosition(o) & 4);
      if (!(zo > ze || (zo === ze && after))) return;
      if (!o.classList.contains("pk-c")) { var cs = getComputedStyle(o); if (/rgba\(0, 0, 0, 0\)|transparent/.test(cs.backgroundColor) && cs.backgroundImage === "none") return; }
      var q = o.getBoundingClientRect(), w = Math.min(r.right, q.right) - Math.max(r.left, q.left), h = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
      if (w > 0 && h > 0) sum += w * h;
    });
    return Math.min(1, sum / A);
  }

  function keepLw(id) { if (syncLw(id)) save("두 줄 글 폭"); }      // 글꼴이 바뀌어 두 줄 글 폭이 달라졌으면 보관 값도 바꿈(이 쪽 값만 · 틀의 전체 값은 그대로)
  function syncLw(id) {
    var map = INDEX[id] || {}, ch = false;
    Object.keys((VAL.pages[id] || {})).forEach(function (k) {
      var el = map[k], p = VAL.pages[id][k];
      if (!el || p.l !== "2" || !el.__pk || !el.__pk.lwNow) return;
      if (Math.abs((p.lw || 0) - el.__pk.lwNow) > 2) { p.lw = el.__pk.lwNow; ch = true; }
    });
    return ch;
  }

  /* ── 찾지 못한 값 ─────────────────────────────────── */
  function missing() {
    var n = 0;
    Object.keys(VAL.pages).forEach(function (id) {
      Object.keys(VAL.pages[id]).forEach(function (k) { if (!resolve(id, k)) n++; });
    });
    Object.keys(VAL.all).forEach(function (k) { if (!D.order.some(function (id) { return INDEX[id] && INDEX[id][k]; })) n++; });
    Object.keys(VAL.ps || {}).forEach(function (id) { if (D.order.indexOf(id) < 0) n++; });        // 이 조립에 없는 쪽의 글 전체 배율
    return n;
  }
  function dropMissing() {
    Object.keys(VAL.pages).forEach(function (id) {
      Object.keys(VAL.pages[id]).forEach(function (k) { if (!resolve(id, k)) delete VAL.pages[id][k]; });
      if (!Object.keys(VAL.pages[id]).length) delete VAL.pages[id];
    });
    Object.keys(VAL.all).forEach(function (k) { if (!D.order.some(function (id) { return INDEX[id] && INDEX[id][k]; })) delete VAL.all[k]; });
    Object.keys(VAL.ps || {}).forEach(function (id) { if (D.order.indexOf(id) < 0) delete VAL.ps[id]; });
    save("찾지 못한 값 지움");
  }
  var lastMissing = 0, missTimer = 0;
  function checkMissing() {
    clearTimeout(missTimer);
    missTimer = setTimeout(function () {
      var n = missing();
      if (n && n !== lastMissing) {
        var m = panelEl && $(".pn-msg", panelEl), was = m ? m.textContent : "";
        var mine = "고른 항목 값 " + n + "개는 맞는 글 상자를 찾지 못함 — 쪽 파일이 바뀐 것 · 「고른 항목」에서 지울 수 있음";
        D.say(was && was.indexOf("고른 항목 값") < 0 ? was + " · " + mine : mine);
      }
      lastMissing = n;
    }, 60);
  }

  /* ── 나무 마디와 값 패널 ──────────────────────────── */
  var LOOK0 = { s: 100, c: "", f: "", l: "", lw: 0, w: "", a: "" };
  var SIZES = [50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 175, 200, 225, 250];
  var PSIZES = [50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 175, 200];      // 이 쪽의 글 전체 배율
  function changedList(id) {
    var keys = {};
    Object.keys(VAL.pages[id] || {}).forEach(function (k) { if (resolve(id, k)) keys[k] = "page"; });
    Object.keys(VAL.all).forEach(function (k) { if (INDEX[id] && INDEX[id][k] && !keys[k]) keys[k] = "all"; });
    return Object.keys(keys).filter(function (k) { return any(eff(id, k)); }).map(function (k) { return { k: k, el: boxOfKey(id, k), where: keys[k], cell: k.indexOf("#c") >= 0 }; });
  }
  function vb(prop, v, now, inner, extra) {
    return '<button type="button" data-pk-k="' + prop + '" data-pk-v="' + esc(v) + '" aria-pressed="' + (v === now ? "true" : "false") + '"' + (extra || "") + ">" + inner + "</button>";
  }
  function fld(label, body, local) { return '<fieldset class="pn-opt' + (local ? " is-local" : "") + '"><legend>' + esc(label) + "</legend>" + body + "</fieldset>"; }
  function sign(v) { return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(Math.round(v)); }
  function posText(p) { return moved(p) ? "가로 " + sign(p.dx || 0) + " · 세로 " + sign(p.dy || 0) + " (무대 px)" : "처음 자리"; }
  function paintPos() { var e = panelEl && $("[data-pk-pos]", panelEl); if (e && picked) e.textContent = posText(eff(pickedPage, keyOf(picked))); }
  function render(boxEl, ctx) {
    lastScope = ctx.scope;
    var id = ctx.page, html = "";
    if (picked && pickedPage === id && visibleBox(picked)) {
      var key = keyOf(picked), p = eff(id, key), c = prep(picked), fr = isFrameKey(key), txt = !c.logoOnly && picked.getAttribute("data-info-as") !== "logo";
      var ci = isInfo(picked) && picked.getAttribute("data-info-as") !== "text" && logos(picked).length > 0;      // CI 가 보이는 정보 항목
      var s = p.s || 100, sizeName = !txt ? "CI 크기" : ci ? "크기" : "글자 크기";
      var sizeBody = (ci && txt ? '<p class="pn-use">CI 와 글이 함께 커지고 작아짐</p>' : "") +
        '<div class="pn-vals pk-size"><button type="button" data-pk-do="smaller" data-fk="pk-s-smaller" aria-label="' + sizeName + ' 작게"' + (s <= 50 ? " disabled" : "") + '>−</button><output class="pk-pct" aria-live="polite">' + s + ' %</output><button type="button" data-pk-do="bigger" data-fk="pk-s-bigger" aria-label="' + sizeName + ' 크게"' + (s >= 250 ? " disabled" : "") + '>+</button>' + vb("s", "100", String(s), "처음 크기") + "</div>";
      html += '<p class="pn-note pk-first">두 번 누르면 글 편집' + (D.history ? " · Ctrl+Z 되돌리기" : "") + '</p><p class="pn-note">끌어서 옮김 — Shift 는 한 방향 · Alt 는 붙지 않음</p><p class="pn-note">화살표 키로 조금씩 — Shift 는 크게</p><p class="pn-note">Esc 또는 무대의 빈 곳을 누르면 풀림 · 겹친 곳은 같은 자리를 다시 누르면 바깥 상자</p>';
      html += fld("고른 상자", '<p class="pk-name">' + esc(nameOf(picked)) + "</p>" + (fr ? '<p class="pn-note">틀의 요소 — 위 「바꾸는 범위」가 「전체에 적용」이면 모든 본문 쪽, 「이 쪽만」이면 이 쪽만 바뀜</p>' : '<p class="pn-note">이 쪽의 이 상자에만 쓰임</p>'));
      var frAll = fr && scopeNow() !== "page", movedAny = frAll ? hasAnywhere(key, POS) : moved(p);       // 틀의 요소를 「전체에 적용」에서 처음으로 = 모든 본문 쪽
      html += fld("글", textField(picked, id, key, p), texted(p) || cellEdited(id, key));
      html += fld("자리", '<p class="pn-use" data-pk-pos>' + esc(posText(p)) + '</p><div class="pn-vals"><button type="button" data-pk-do="pos0"' + (movedAny ? "" : " disabled") + ">" + (fr ? (frAll ? "처음 자리로(모든 본문 쪽)" : "처음 자리로(이 쪽)") : "처음 자리로") + "</button></div>", moved(p));
      html += fld("겹침 차례", '<div class="pn-vals">' + vb("z", "", p.z || "", "처음대로") + vb("z", "f", p.z || "", "맨 앞으로") + "</div>", Boolean(p.z));
      if (txt) {
        var cbody = '<div class="pn-vals pn-hues pk-cols">' + vb("c", "", p.c || "", "처음 색") + ROLES.map(function (r) { return vb("c", r.v, p.c || "", '<i style="background:' + r.css + '"></i>' + esc(r.label)); }).join("") + "</div>" +
          '<label class="pk-own"><span>직접 고르기</span><input type="color" data-pk-color value="' + esc(/^#/.test(p.c || "") ? p.c : "#1f2226") + '"></label>';
        html += fld("글자색", cbody, Boolean(p.c));
        html += fld("글꼴", '<div class="pk-lbhost"></div>', Boolean(p.f));
        html += fld(sizeName, sizeBody, s !== 100);
        html += fld("줄 수", c.lineOk ? '<div class="pn-vals">' + vb("l", "", p.l || "", "처음대로") + vb("l", "1", p.l || "", "한 줄") + vb("l", "2", p.l || "", "두 줄") + "</div>" : '<p class="pn-why">칸 · 줄이 여럿으로 짜인 상자라 줄 수를 바꾸지 않음</p>', Boolean(p.l));
        html += fld("굵기", '<div class="pn-vals">' + vb("w", "", p.w || "", "처음대로") + vb("w", "n", p.w || "", "보통") + vb("w", "b", p.w || "", "굵게") + "</div>", Boolean(p.w));
        html += fld("정렬", '<div class="pn-vals">' + vb("a", "", p.a || "", "처음대로") + vb("a", "l", p.a || "", "왼쪽") + vb("a", "c", p.a || "", "가운데") + vb("a", "r", p.a || "", "오른쪽") + "</div>", Boolean(p.a));
      } else html += fld(sizeName, sizeBody, s !== 100) + '<p class="pn-why">CI 그림만 보이는 상자라 글자색 · 글꼴 · 줄 수 · 굵기 · 정렬은 바꾸지 않음</p>';      // 까닭은 한 번만
      html += '<div class="pn-vals pk-acts"><button type="button" data-pk-do="look0"' + ((frAll ? hasAnywhere(key, LOOKS) : styled(p)) ? "" : " disabled") + '>' + (frAll ? "처음 꼴로(모든 본문 쪽)" : "처음 꼴로") + '</button><button type="button" data-pk-do="unpick">고르기 풀기</button></div>';
    } else {
      html += '<p class="pn-note pk-first">무대의 글 상자를 누르면 골라짐 · 두 번 누르면 글 편집' + (D.history ? " · Ctrl+Z 되돌리기" : "") + '</p><p class="pn-note">끌어서 옮기고 이 자리에서 그 상자만 꾸밈 · 겹친 곳은 같은 자리를 다시 누르면 바깥 상자</p>';
      var psNow = pageScale(id);
      html += fld("이 쪽의 글 전체", '<p class="pn-note">고른 상자가 없을 때 머리 줄의 「글자 크게」 「글자 작게」와 같음 — 이 쪽의 글 상자 모두가 같은 비율로 · 쪽 제목과 위 띠는 그대로</p>' +
        '<div class="pn-vals pk-size"><button type="button" data-pk-do="ps-smaller" data-fk="pk-ps-smaller" aria-label="이 쪽의 글 전체 작게"' + (psNow <= PSIZES[0] ? " disabled" : "") + '>−</button><output class="pk-pct" aria-live="polite">' + psNow + ' %</output><button type="button" data-pk-do="ps-bigger" data-fk="pk-ps-bigger" aria-label="이 쪽의 글 전체 크게"' + (psNow >= PSIZES[PSIZES.length - 1] ? " disabled" : "") + '>+</button><button type="button" data-pk-do="ps0" data-fk="pk-ps0"' + (psNow === 100 ? " disabled" : "") + ">처음 크기</button></div>", psNow !== 100);
    }
    var list = changedList(id);
    html += '<div class="pk-list"><h3>이 쪽에서 바꾼 상자 ' + list.length + "개</h3>" + (list.length ? "<ul>" + list.map(function (x) {
      var p = eff(id, x.k), fa = isFrameKey(x.k) && x.where === "all";
      return '<li data-pk-key="' + esc(x.k) + '"><span class="pk-li-n">' + esc(nameOfKey(id, x.k)) + (x.where === "all" ? " · 모든 쪽" : "") + (texted(p) ? " · 글 바꿈" : "") + (SPILL[x.k] ? ' <em class="pk-warn">' + (SPILL[x.k].o ? "무대 밖 " : "넘침 ") + SPILL[x.k].n + " px</em>" : "") + "</span>" +
        '<span class="pn-vals"><button type="button" data-pk-do="sel">고르기</button>' + (x.cell ? "" : '<button type="button" data-pk-do="pos0"' + ((fa ? hasAnywhere(x.k, POS) : moved(p)) ? "" : " disabled") + '>처음 자리로</button><button type="button" data-pk-do="look0"' + ((fa ? hasAnywhere(x.k, LOOKS) : styled(p)) ? "" : " disabled") + ">처음 꼴로</button>") +
        (texted(p) ? '<button type="button" data-pk-do="text0">처음 글로</button>' : "") + "</span></li>";
    }).join("") + "</ul>" : "") + "</div>";
    var miss = missing();
    if (miss) html += '<p class="pn-why">맞는 글 상자를 찾지 못한 값 ' + miss + '개 — 쪽 파일이 바뀐 것</p><div class="pn-vals"><button type="button" data-pk-do="dropmiss">찾지 못한 값 지우기</button></div>';
    boxEl.innerHTML = html;
    paintTag(); undoButton();
    var host = $(".pk-lbhost", boxEl);
    if (host) {
      var pp = eff(id, keyOf(picked));
      var items = [{ v: "", label: "처음 글꼴 그대로", hint: "모든 쪽 글꼴을 따름" }];
      var fonts = (FONTS.fonts || []).slice().sort(function (a, b) { return (b.for.indexOf("hangul") >= 0) - (a.for.indexOf("hangul") >= 0); });
      fonts.forEach(function (f) { items.push({ v: f.id, label: f.name, hint: f.rank + (f.for.indexOf("hangul") < 0 ? " · 영문 · 숫자만" : ""), sample: f.for.indexOf("hangul") >= 0 ? "가나다 Aa 12" : "Aa 12", css: function () { return rowFace(f); } }); });
      D.listbox(host, { label: "고른 상자의 글꼴", key: "pk-font", items: items, value: pp.f || "",
        onPreview: function (v) { previewProp("f", v); }, onCommit: function (v) { commit({ f: v }); } });
    }
  }
  function textField(box, id, key, p) {      // 「글」 칸 — 지금 글의 상태와 고치기 · 처음 글로
    var w = canEdit(box), out = "";
    if (w.why) return '<p class="pn-why">' + esc(w.why) + "</p>";
    if (w.kind === "info") out += '<p class="pn-note">정보 항목의 글 — 고치면 표지 · 목차 · 위 띠에 함께 바뀜</p>';
    if (w.kind === "copy") out += '<p class="pn-note">표지의 글을 따라 쓰는 줄 — 고치면 그 정보 항목의 글이 바뀜</p>';
    if (key === "frame:title") out += '<p class="pn-note">쪽 제목의 글은 「바꾸는 범위」와 상관없이 이 쪽에만 바뀜</p>';
    if (cellsOf(box).length) out += '<p class="pn-note">표의 칸을 두 번 누르면 그 칸의 글만 고침</p>';
    var node0 = w.node, empty = node0 && !textOf(node0);
    out += '<p class="pn-use">' + (edit && edit.box === box ? "고치는 중 — 밖을 누르거나 Ctrl+Enter 로 정함 · Esc 는 앞 글로" : empty ? "글 없음 — 상자는 자리를 지킴" : texted(p) ? "고친 글" : cellEdited(id, key) ? "고친 칸이 있음" : "조립 때의 글") + "</p>";
    out += '<div class="pn-vals"><button type="button" data-pk-do="edit"' + (edit && edit.box === box ? " disabled" : "") + '>글 고치기</button>';
    if (w.kind === "box" || w.kind === "cell") out += '<button type="button" data-pk-do="text0"' + (texted(p) || cellEdited(id, key) ? "" : " disabled") + ">처음 글로</button>";
    return out + "</div>";
  }
  function node(scope) {
    return { id: "pick", label: "고른 항목", order: 40, scope: Boolean(scope), render: render,
      badge: function (id) { var n = changedList(id).length; return picked && pickedPage === id ? "고름" : n ? n + "개" : ""; },
      local: function (id) { return Object.keys(VAL.pages[id] || {}).some(function (k) { return resolve(id, k); }); } };
  }
  D.tree.add(node(false));

  /* ── 머리 줄의 「글자 크게」 「글자 작게」 — 고른 항목이 있으면 그 항목만 · 없으면 이 쪽의 글 전체를 같은 비율로 ── */
  function nextOf(list, now, up) {       // 목록에서 지금 값보다 큰(작은) 바로 다음 값 — 목록에 없는 값(불러온 105 등)에서도 한 칸만
    var i;
    if (up) { for (i = 0; i < list.length; i++) if (list[i] > now) return list[i]; return list[list.length - 1]; }
    for (i = list.length - 1; i >= 0; i--) if (list[i] < now) return list[i];
    return list[0];
  }
  function bodyBoxes(id) { var map = INDEX[id] || {}; return Object.keys(map).filter(function (k) { return !isFrameKey(k); }).map(function (k) { return map[k]; }); }
  function setPageScale(id, n) {
    if (!VAL.ps) VAL.ps = {};
    if (n === 100) delete VAL.ps[id]; else VAL.ps[id] = n;
    change = null; undo = null;
    paintPage(id);            // 먼저 그려 「두 줄」 상자의 글 폭을 새 크기로 재고(fitLines), 그 폭을 함께 보관 — 보이지 않는 쪽 · PDF 에서도 같은 줄
    syncLw(id);
    save("이 쪽 글자 크기", "pk-ps:" + id);
    paintPage(id);
    var sp = Object.keys(SPILL).length;
    pkMsg = "이 쪽의 글 전체 " + n + " %" + (n === 100 ? " — 처음 크기" : "") + (sp ? " · 글이 상자나 무대 밖으로 나간 상자 " + sp + "개" : "") + " · 쪽 제목과 위 띠는 그대로";
    D.say(pkMsg);
    if (D.tree.current() === "pick") D.tree.refresh();
  }
  function sizeStep(name) {
    var up = name === "bigger";
    if (edit) finishEdit(true);
    flushMove();
    var id = D.current();
    if (picked && pickedPage === id && visibleBox(picked)) {
      var s = eff(id, keyOf(picked)).s || 100, n = nextOf(SIZES, s, up);
      if (n === s) { D.say("「" + nameOf(picked) + "」 " + s + " % — " + (up ? "더 크게" : "더 작게") + " 할 수 없음"); return true; }
      saidNow = false;
      commit({ s: n });
      if (picked && !saidNow) { pkMsg = "「" + nameOf(picked) + "」 글자 크기 " + n + " % — 고른 항목만 바뀜"; D.say(pkMsg); }      // 넘침 · 가림 알림이 나왔으면 그 알림을 둠
      return true;
    }
    if (!bodyBoxes(id).length) { D.say("이 쪽에는 크기를 바꿀 글 상자가 없음"); return true; }
    var now = pageScale(id), nx = nextOf(PSIZES, now, up);
    if (nx === now) { D.say("이 쪽의 글 전체 " + now + " % — " + (up ? "더 크게" : "더 작게") + " 할 수 없음"); return true; }
    setPageScale(id, nx);
    return true;
  }
  D.sizeTarget = { step: sizeStep };
  if (typeof D.refreshHead === "function") D.refreshHead();


  /* ── 글 편집 ─────────────────────────────────────── */
  var edit = null;
  function canEdit(box, x, y) {        // 고칠 수 있는지와 고칠 요소 — {node, key, kind: box | cell | info | copy, info} 또는 {why}
    if (!box) return { why: "고른 상자가 없음" };
    if ($("button,[role=timer],input,select,textarea", box)) return { why: "조작판 · 시계는 글을 고치지 않음 — 누르면 원래 동작" };
    var hit = x !== undefined ? doc.elementFromPoint(x, y) : null;
    var copyEls = $$("[data-info-copy]", box);
    if (copyEls.length) {
      var ce = hit && hit.closest && hit.closest("[data-info-copy]");
      if (!ce || !box.contains(ce)) ce = copyEls.sort(function (a, b) { var ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect(); return y === undefined ? 0 : Math.abs((ra.top + ra.bottom) / 2 - y) - Math.abs((rb.top + rb.bottom) / 2 - y); })[0];
      if (!(D.info && typeof D.info.setText === "function")) return { why: "정보 항목 모듈이 없는 조립이라 이 글은 고치지 않음" };
      return { node: ce, key: keyOf(box), kind: "copy", info: ce.getAttribute("data-info-copy") };
    }
    if (isInfo(box)) {
      var ik = box.getAttribute("data-info") || "";
      if (!ik) return { why: "빈 칸 — 정보 항목에서 넣을 항목을 고름" };
      var as = D.info && typeof D.info.as === "function" ? D.info.as(ik) : box.getAttribute("data-info-as");
      if (as === "logo") return { why: "CI 로 보이는 항목 — 정보 항목에서 보이는 꼴을 글로" };
      if (!(D.info && typeof D.info.setText === "function")) return { why: "정보 항목 모듈이 없는 조립이라 이 글은 고치지 않음" };
      var tn = textTarget(box);
      return tn ? { node: tn, key: keyOf(box), kind: "info", info: ik } : { why: "글 자리가 없음" };
    }
    var cells = cellsOf(box);
    if (cells.length) {
      var cell = hit && hit.closest && hit.closest(CELL);
      if (cell && box.contains(cell)) return { node: cell, key: keyOf(box) + "#c" + cells.indexOf(cell), kind: "cell" };
      if (x !== undefined) return { why: "표는 칸을 두 번 눌러 그 칸의 글을 고침" };
      return { node: cells[0], key: keyOf(box) + "#c0", kind: "cell" };
    }
    return { node: textTarget(box), key: keyOf(box), kind: "box" };
  }
  function caretAt(n, x, y) {
    var sel = window.getSelection(), r = null;
    try {
      if (x !== undefined && doc.caretRangeFromPoint) r = doc.caretRangeFromPoint(x, y);
      else if (x !== undefined && doc.caretPositionFromPoint) { var cp = doc.caretPositionFromPoint(x, y); if (cp) { r = doc.createRange(); r.setStart(cp.offsetNode, cp.offset); } }
    } catch (e) { r = null; }
    if (!r || !n.contains(r.startContainer)) { r = doc.createRange(); r.selectNodeContents(n); r.collapse(false); }
    sel.removeAllRanges(); sel.addRange(r);
  }
  function startEdit(box, x, y) {
    if (!box || !editing()) return false;
    if (edit) finishEdit(true);
    var w = canEdit(box, x, y);
    if (w.why) { D.say(w.why); return false; }
    if (picked !== box) pick(box);
    if (box.getAnimations) box.getAnimations({ subtree: true }).forEach(function (a) { try { a.finish(); } catch (e) { /* 그대로 */ } });     // 나타나는 효과가 돌던 상자는 그 상자만 끝냄
    var n = w.node;
    if (w.kind === "box" || w.kind === "cell") origOf(n);
    edit = { box: box, node: n, key: w.key, pid: PAGE_OF.get(box), kind: w.kind, info: w.info, before: n.innerHTML };
    box.removeAttribute("data-pk-l");            // 고치는 동안은 줄 수 설정을 잠시 끄고 쓴 그대로 보임(정하면 다시 걸림)
    n.setAttribute("contenteditable", "true"); n.setAttribute("data-pk-edit", ""); n.setAttribute("spellcheck", "false");
    box.classList.add("pk-editing");
    try { n.focus({ preventScroll: true }); } catch (e) { n.focus(); }
    caretAt(n, x, y);
    paintTag();
    if (D.tree.current() === "pick") D.tree.refresh();
    return true;
  }
  function finishEdit(ok) {
    if (!edit) return;
    var e = edit, n = e.node; edit = null;
    if (e.afterIme) {      // 조합 중의 Ctrl+Enter 가 남긴 끝 줄 나눔 — 맨 끝 문단 안까지 따라 들어가 지움
      var tail = n;
      while (tail.lastChild && tail.lastChild.nodeType === 1 && tail.lastChild.tagName !== "BR") tail = tail.lastChild;
      while (tail.lastChild && tail.lastChild.nodeType === 1 && tail.lastChild.tagName === "BR" && tail.childNodes.length > 1) tail.removeChild(tail.lastChild);
    }
    n.removeAttribute("contenteditable"); n.removeAttribute("data-pk-edit"); n.removeAttribute("spellcheck");
    e.box.classList.remove("pk-editing");
    try { var sl = window.getSelection(); if (sl && sl.anchorNode && n.contains(sl.anchorNode)) sl.removeAllRanges(); } catch (x) { /* 그대로 */ }
    var key = e.key, pid = e.pid;
    if (e.kind === "info" || e.kind === "copy") {
      var plain = plainOf(n.innerHTML, e.kind === "copy"), was = plainOf(e.before, e.kind === "copy");
      if (n.isConnected) n.innerHTML = e.before;          // 정보 항목이 다시 그림
      if (ok && plain !== was && D.info && typeof D.info.setText === "function") hold(function () { D.info.setText(e.info, plain); }, "글 고침");      // data-pk-edit 를 뗀 뒤에 부름
      paint(e.box, eff(pid, keyOf(e.box)), e.box.__pk && e.box.__pk.lwNow);
      paintTag(); if (D.tree.current() === "pick") D.tree.refresh();
      return;
    }
    var allow = allowFor(n), html = sanitize(n.innerHTML, allow);
    if (!ok || html === sanitize(e.before, allow)) {        // 그대로이거나 Esc — 앞 글로
      n.innerHTML = e.before;
      paint(e.box, eff(pid, keyOf(e.box)), e.box.__pk && e.box.__pk.lwNow);
      paintTag(); if (D.tree.current() === "pick") D.tree.refresh();
      return;
    }
    var orig = sanitize(origOf(n), allow), t = html === orig ? undefined : html;
    if (t === undefined) { n.innerHTML = n.__pkOrig; n.__pkT = undefined; } else { n.innerHTML = html; n.__pkT = html; }
    writeText(pid, key, t);
    hold(function () { save(t === undefined ? "처음 글로" : "글 고침"); keepLw(pid); }, t === undefined ? "처음 글로" : "글 고침");
  }
  /* 고치는 글 밖을 누르면 정함 · 붙여 넣기와 끌어다 놓기는 꾸밈 없는 글로만 · 고치는 글을 끌어 옮기지 않음 */
  doc.addEventListener("pointerdown", function (e) { if (edit && !edit.node.contains(e.target)) finishEdit(true); }, true);
  doc.addEventListener("compositionend", function () { if (edit && edit.afterIme) setTimeout(function () { if (edit && edit.afterIme) finishEdit(true); }, 0); }, true);
  function insertPlain(text) {
    String(text || "").replace(/\r\n?/g, "\n").split("\n").forEach(function (line, i) {
      if (i) doc.execCommand("insertLineBreak");
      if (line) doc.execCommand("insertText", false, line);
    });
  }
  doc.addEventListener("paste", function (e) {
    if (!edit || !edit.node.contains(e.target)) return;
    e.preventDefault();
    insertPlain(e.clipboardData ? e.clipboardData.getData("text/plain") : "");
  }, true);
  doc.addEventListener("drop", function (e) {
    if (!edit || !edit.node.contains(e.target)) return;
    e.preventDefault();
    caretAt(edit.node, e.clientX, e.clientY);
    insertPlain(e.dataTransfer ? e.dataTransfer.getData("text/plain") : "");
  }, true);
  doc.addEventListener("dragstart", function (e) { if (edit && edit.node.contains(e.target)) e.preventDefault(); }, true);
  view.addEventListener("dblclick", function (e) {          // 두 번 누름(누름 판단이 못 잡은 때 — 터치 · 느린 두 번째 누름)
    if (edit || !editing() || !picked || !picked.contains(e.target) || e.target.closest("button,a,input,select,textarea")) return;
    startEdit(picked, e.clientX, e.clientY);
  });
  /* 값 단추 · 색 · 글꼴의 미리 보기(올리면 그 상자에만 · 벗어나면 되돌림 · 터치는 누름 = 확정) */
  function previewProp(prop, v) {
    if (!picked) return;
    var p = eff(pickedPage, keyOf(picked));
    if (v === null || v === undefined) { paint(picked, p, picked.__pk && picked.__pk.lwNow); place(); return; }
    var q = copy(p); q[prop] = v;
    if (prop === "l" && v === "2") { paint(picked, q, twoLineWidth(picked, q, D.scale(pickedPage))); }
    else paint(picked, q, q.l === "2" && picked.__pk ? picked.__pk.lwNow : 0);
    place();
  }
  function valOf(b) { var v = b.getAttribute("data-pk-v"); return b.getAttribute("data-pk-k") === "s" ? Number(v) : v; }
  panelEl.addEventListener("pointerover", function (e) {
    if (e.pointerType === "touch") return;
    var b = e.target.closest && e.target.closest("button[data-pk-k]");
    if (b && !b.disabled) previewProp(b.getAttribute("data-pk-k"), valOf(b));
  });
  panelEl.addEventListener("pointerout", function (e) {
    if (e.pointerType === "touch") return;
    var from = e.target.closest && e.target.closest("button[data-pk-k]"), to = e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest("button[data-pk-k]");
    if (from && from !== to) previewProp(from.getAttribute("data-pk-k"), to ? valOf(to) : null);
  });
  panelEl.addEventListener("input", function (e) { if (e.target.hasAttribute("data-pk-color")) previewProp("c", e.target.value); });
  panelEl.addEventListener("change", function (e) { if (e.target.hasAttribute("data-pk-color")) commit({ c: e.target.value.toLowerCase() }); });
  panelEl.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button");
    if (!b || b.disabled || !panelEl.contains(b)) return;
    var li = b.closest("[data-pk-key]"), id = D.current();
    if (li) {
      var el = boxOfKey(id, li.getAttribute("data-pk-key"));
      if (!el) return;
      var act = b.getAttribute("data-pk-do");
      var lk = li.getAttribute("data-pk-key"), fa = isFrameKey(lk) && VAL.all[lk];
      if (act === "sel") { pick(el); return; }
      if (act === "pos0") { if (fa && hasAnywhere(lk, POS) && !moved((VAL.pages[id] || {})[lk] || {})) resetEverywhere(lk, POS); else write(VAL, lk, id, { dx: 0, dy: 0 }); }        // 목록의 그 상자에 바로 씀(고른 상자는 그대로)
      else if (act === "look0") { if (fa) resetEverywhere(lk, LOOKS); else write(VAL, lk, id, LOOK0); }
      else if (act === "text0") { writeText(id, lk, undefined); }
      else return;
      save({ pos0: "처음 자리로", look0: "처음 꼴로", text0: "처음 글로" }[act]); return;
    }
    if (b.hasAttribute("data-pk-k")) { var k = b.getAttribute("data-pk-k"), v = valOf(b), o = {}; o[k] = v; commit(o); return; }
    var a = b.getAttribute("data-pk-do");
    if (!a) return;
    if (a === "unpick") { unpick(); return; }
    if (a === "undo") { doUndo(); return; }
    if (a === "dropmiss") { dropMissing(); return; }
    if (a === "ps-smaller" || a === "ps-bigger") { var pid0 = D.current(), nw = pageScale(pid0), nx0 = nextOf(PSIZES, nw, a === "ps-bigger"); if (nx0 !== nw) setPageScale(pid0, nx0); return; }
    if (a === "ps0") { setPageScale(D.current(), 100); return; }
    if (!picked) return;
    var p = eff(pickedPage, keyOf(picked)), pk = keyOf(picked), frAll = isFrameKey(pk) && scopeNow() !== "page";
    if (a === "edit") { startEdit(picked); return; }
    if (a === "text0") { writeText(pickedPage, pk, undefined); Object.keys(VAL.pages[pickedPage] || {}).forEach(function (k) { if (k.indexOf(pk + "#c") === 0) writeText(pickedPage, k, undefined); }); save("처음 글로"); return; }
    if (a === "pos0") { if (frAll) resetEverywhere(pk, POS); else write(VAL, pk, pickedPage, { dx: 0, dy: 0 }); save("처음 자리로"); }
    else if (a === "look0") { if (frAll) resetEverywhere(pk, LOOKS); else write(VAL, pk, pickedPage, LOOK0); save("처음 꼴로"); }
    else if (a === "smaller" || a === "bigger") {
      commit({ s: nextOf(SIZES, p.s || 100, a === "bigger") });
    }
  });

  /* ── 화면 틀의 이벤트 ─────────────────────────────── */
  var started = false;
  D.on("apply", function (id) { reread(); paintPage(id); if (picked && PAGE_OF.get(picked) === id) place(); checkMissing(); });
  D.on("show", function (id) {
    if (edit && edit.pid !== id) finishEdit(true);            // 쪽을 넘기면 정함
    if (picked && pickedPage !== id) unpick();
    lastClick = null; undo = null;
    if (!started) { started = true; checkMissing(); }
    setTimeout(function () { fitLines(id); place(); }, 30);
  });
  D.on("mode", function (m) { if (m === "present") { finishEdit(true); unpick(); } });
  D.on("reset", function () { finishEdit(false); reread(); unpick(); lastMissing = 0; undo = null; change = null; });
  D.on("beforeprint", function () { finishEdit(true); if (box) box.style.display = "none"; hideGuides(); });
  D.on("history", function () {          // 되돌림 · 다시 함 — 값대로 모든 쪽을 다시 그림 · 고른 표시는 남기고 패널만 새로
    if (edit) finishEdit(false);
    pendingMove = null; VAL = ST.get(); undo = null; change = null; pkMsg = "";
    D.order.forEach(paintPage);
    if (picked) { place(); paintTag(); }
    if (D.tree.current() === "pick") D.tree.refresh();
  });
  D.on("afterprint", function () { if (box) box.style.display = ""; place(); });
  window.addEventListener("resize", function () { requestAnimationFrame(place); });
  if (window.ResizeObserver) new ResizeObserver(function () { requestAnimationFrame(place); }).observe(view);
  if (window.MutationObserver) new MutationObserver(function (ms) {       // 정보 항목이 안쪽을 다시 그려도 줄 나눔 빈칸 · 고른 표시를 지킴
    ms.forEach(function (m) {
      var el = m.target.nodeType === 1 ? m.target.closest("[data-pk-l]") : null;
      if (el) spaces(el);
    });
    if (picked) requestAnimationFrame(place);
  }).observe(view, { childList: true, subtree: true });
})();
