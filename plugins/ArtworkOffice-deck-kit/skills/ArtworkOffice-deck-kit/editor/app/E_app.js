/* 발표자료 편집 화면 — 화면 틀: 위 머리 줄(자료 이름 · 쪽 목록 · 단추) · 왼쪽 설정 항목 나무 · 가운데 무대 · 오른쪽 값 패널 · 인쇄
   조립(build_deck.py)이 주는 것: #deck-data(JSON — periods · pages · options · palettes · fonts …) · DECK_SCRIPTS[쪽 id](stage)
     section.pg#pg-<id> > .stage-fit[data-fit] > .stage · p.cap[data-keys] · 빈 그릇 #app-head · #app-toc · #app-tree · #app-view · #app-panel
   쪽 파일과의 약속: 무대의 <span class="kw" data-kw="n"> 이 자막 낱말(keys)의 n 번째와 함께 밝아진다(없으면 무대의 글에서 그 낱말을 찾아 감싼다)
   설정은 두 층 — global(전체) + pages[쪽 id](이 쪽만). 쓰이는 값 = 처음 값 ← 전체 ← 이 쪽 · 마우스를 올린 동안의 미리 보기는 그 위에 잠깐 얹고 저장하지 않음
   밖에서 쓰는 창구: window.DeckApp — 이름 · 인자 · 부르는 때는 app/README.md */
(function () {
  "use strict";
  var doc = document, root = doc.documentElement;
  var DATA = JSON.parse(doc.getElementById("deck-data").textContent);
  var OPT = DATA.options || { options: [], sections: [] };
  var PAL = DATA.palettes || { palettes: [{ v: "base", label: "기본", vars: {} }], families: [], tones: [], hues: {}, sats: [{ v: "normal", label: "그대로", k: 1 }] };
  var FONTS = DATA.fonts || { fonts: [], classes: [], initial: {} };
  var order = [];
  DATA.periods.forEach(function (p) { p.pages.forEach(function (id) { order.push(id); }); });
  var periodOf = {};
  DATA.periods.forEach(function (p) { p.pages.forEach(function (id) { periodOf[id] = p; }); });

  function $(sel, el) { return (el || doc).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(sel)); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function byKey(list, key) { var m = {}; (list || []).forEach(function (x) { m[x[key]] = x; }); return m; }
  function has(o, k) { return Boolean(o) && Object.prototype.hasOwnProperty.call(o, k); }
  function copy(v) { return v === undefined ? undefined : JSON.parse(JSON.stringify(v)); }
  function sec(id) { return doc.getElementById("pg-" + id); }
  function stageOf(id) { var s = sec(id); return s && $(".stage", s); }

  var app = $("#app"), head = $("#app-head"), toc = $("#app-toc"), view = $("#app-view"), panel = $("#app-panel"), tree = $("#app-tree");
  /* 처음 모습 — 화면 틀과 모듈이 손대기 전의 문서 조각(조립이 만든 그대로) · 「발표용 최종 변환」(E_present)이 지금 값을 담은 발표용 파일을 만들 때 씀
     머리 · 스크립트는 노드 그대로 들고(내용을 바꾸지 않는 노드), 쪽 소스만 글로 떠 둠(키워드 감싸기 · 값 입히기 · 글 고치기가 닿기 전)
     발표용 파일(html[data-present-only])에서는 뜨지 않음 — 변환 단추가 없고 쪽 소스 사본만큼 메모리를 아낌 */
  var SRC0 = root.hasAttribute("data-present-only") ? null : {
    lang: root.getAttribute("lang") || "ko",
    head: $$("head > *"),
    app: app.cloneNode(false).outerHTML,
    kids: $$("#app > *").map(function (el) { return { view: el === view, html: el.cloneNode(false).outerHTML }; }),
    view: view.innerHTML,
    scripts: $$("body > script")
  };
  if (!tree) {      // 앞 판의 조립(왼쪽 자리가 없는 뼈대)에서도 돌게
    tree = doc.createElement("aside"); tree.className = "app-tree"; tree.id = "app-tree"; tree.setAttribute("aria-label", "설정 항목");
    app.insertBefore(tree, view);
  }
  var mqReduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var mqNarrow = window.matchMedia("(max-width: 899px)");
  var ran = {}, cur = null, printing = false, started = false;

  /* ── 알림(모듈이 듣는 이벤트) ───────────────────────── */
  var hooks = {};
  function on(name, fn) {
    if (typeof fn !== "function") return function () {};
    (hooks[name] || (hooks[name] = [])).push(fn);
    if (name === "replay" && started && cur) renderNav();       // 「다시 보기」 단추를 켤지가 바뀜
    return function off() { hooks[name] = (hooks[name] || []).filter(function (f) { return f !== fn; }); if (name === "replay" && started && cur) renderNav(); };
  }
  /* 물어보는 이벤트(step · keys) — 등록 순서대로 부르다가 어느 함수든 true 를 돌려주면 거기서 멈추고 true(화면 틀은 그 일을 하지 않음) */
  function ask(name, arg) {
    var list = (hooks[name] || []).slice();
    for (var i = 0; i < list.length; i++) {
      try { if (list[i](arg) === true) return true; } catch (e) { if (window.console) console.error("DeckApp." + name, e); }
    }
    return false;
  }
  function emit(name, arg) {
    (hooks[name] || []).slice().forEach(function (fn) { try { fn(arg); } catch (e) { if (window.console) console.error("DeckApp." + name, e); } });
  }

  /* ── 선택지와 설정(두 층) ───────────────────────────── */
  var optBy = byKey(OPT.options, "key"), palBy = byKey(PAL.palettes, "v"), toneBy = byKey(PAL.tones, "v"), satBy = byKey(PAL.sats, "v"), fontBy = byKey(FONTS.fonts, "id");
  var hueBy = {};
  Object.keys(PAL.hues || {}).forEach(function (f) { hueBy[f] = byKey(PAL.hues[f], "v"); });
  var defaults = {};
  OPT.options.forEach(function (o) { defaults[o.key] = (FONTS.initial && o.type === "font" && FONTS.initial[o.key]) || o.default; });
  if (FONTS.initial && FONTS.initial.fWeight && optBy.fWeight) defaults.fWeight = FONTS.initial.fWeight;
  var COLOR_KEYS = OPT.options.filter(function (o) { return /^(palette|tone|family|sat)$/.test(o.type || ""); }).map(function (o) { return o.key; });

  var state = { global: {}, pages: {} }, pv = null;      // pv = 미리 보기(마우스를 올린 동안만 · 저장하지 않음)
  var W_DEF = { tree: 208, panel: 300 }, W_MIN = { tree: 168, panel: 260 }, W_MAX = { tree: 440, panel: 600 };
  var ui = { panel: null, tree: null, size: 0, dark: false, scope: "global", open: {}, node: "page", exp: { all: true }, treeW: W_DEF.tree, panelW: W_DEF.panel };
  var drawer = null;            // 좁은 화면에서 열린 서랍(tree / panel / null) — 한 번에 하나만 · 저장하지 않음
  var modsRaw = {}, stores = {};  // 모듈 설정 — 등록 전에 읽은 값(modsRaw)은 그 모듈이 store 를 부를 때 clean 을 거쳐 씀
  var STORE = "aw-deck:" + DATA.title + ":" + DATA.ver;
  var KEEP = !root.hasAttribute("data-present-only");      // 발표용 파일은 브라우저에 보관하지도, 보관한 값을 읽지도 않음 — 어느 PC 에서 열어도 파일에 담긴 값 그대로
  function S() { return pv || state; }

  function fontFits(f, cls) {
    if (!f) return false;
    if (cls === "title") return f.for.indexOf("hangul") >= 0;
    if (cls === "serif") return Boolean(f.serif) && f.for.indexOf("hangul") >= 0;
    return f.for.indexOf(cls) >= 0 && !f.titleOnly;
  }
  function valid(key, v) {
    var o = optBy[key];
    if (!o || typeof v !== "string") return false;
    if (o.values) return o.values.some(function (x) { return x.v === v; });
    if (o.type === "palette") return Boolean(palBy[v]);
    if (o.type === "tone") return v === "" || Boolean(toneBy[v]);
    if (o.type === "family") return v === "" || Boolean(hueBy[o.family] && hueBy[o.family][v]);
    if (o.type === "sat") return Boolean(satBy[v]);
    if (o.type === "font") return v === "base" || (v === "same" && o.cls !== "hangul" && o.cls !== "serif") || fontFits(fontBy[v], o.cls);
    return false;
  }
  function clean(src) {
    var out = { global: {}, pages: {} }, dropped = 0;
    function take(from, to) {
      Object.keys(from || {}).forEach(function (k) { if (valid(k, from[k])) to[k] = from[k]; else dropped++; });
    }
    if (src && typeof src.global === "object" && src.global) take(src.global, out.global);
    if (src && typeof src.pages === "object" && src.pages) Object.keys(src.pages).forEach(function (id) {
      if (!DATA.pages[id] || typeof src.pages[id] !== "object" || !src.pages[id]) { dropped++; return; }
      var t = {}; take(src.pages[id], t);
      if (Object.keys(t).length) out.pages[id] = t;
    });
    out.dropped = dropped;
    return out;
  }
  function num(v, lo, hi, dflt) { return typeof v === "number" && isFinite(v) ? Math.max(lo, Math.min(hi, Math.round(v))) : dflt; }
  function load() {
    if (!KEEP) return;
    try {
      var raw = window.localStorage.getItem(STORE);
      if (!raw) return;
      var d = JSON.parse(raw), c = clean(d.state);
      state.global = c.global; state.pages = c.pages;
      if (d.mods && typeof d.mods === "object") modsRaw = d.mods;
      if (d.ui && typeof d.ui === "object") {
        if (typeof d.ui.panel === "boolean") ui.panel = d.ui.panel;
        if (typeof d.ui.tree === "boolean") ui.tree = d.ui.tree;
        ui.size = num(d.ui.size, 0, 3, 0);
        ui.dark = d.ui.dark === true;
        if (d.ui.scope === "page") ui.scope = "page";
        if (typeof d.ui.node === "string") ui.node = d.ui.node;
        if (d.ui.exp && typeof d.ui.exp === "object") ui.exp = d.ui.exp;
        ui.treeW = num(d.ui.treeW, W_MIN.tree, W_MAX.tree, W_DEF.tree);
        ui.panelW = num(d.ui.panelW, W_MIN.panel, W_MAX.panel, W_DEF.panel);
      }
    } catch (e) { /* 저장소를 못 쓰는 곳에서는 처음 값으로 */ }
  }
  function modsOut() {
    var out = {};
    Object.keys(modsRaw).forEach(function (ns) { out[ns] = modsRaw[ns]; });          // 이번 조립에 없는 모듈의 값도 지우지 않고 넘김
    Object.keys(stores).forEach(function (ns) { out[ns] = stores[ns].value; });
    return out;
  }
  function save() {
    if (!KEEP) return true;
    try { window.localStorage.setItem(STORE, JSON.stringify({ version: 1, deck: DATA.title, state: state, mods: modsOut(), ui: ui })); return true; } catch (e) { return false; /* 저장 못 해도 화면은 그대로 — 모듈은 store.set 의 돌려준 값으로 앎 */ }
  }
  function eff(key, id) {
    var st = S(), p = id && st.pages[id];
    if (p && has(p, key)) return p[key];
    if (has(st.global, key)) return st.global[key];
    return defaults[key];
  }
  function isLocal(key, id) { return has(state.pages[id], key); }
  function localCount(id) { return Object.keys(state.pages[id] || {}).length; }
  var frameCache = {};
  function hasFrame(id) {
    if (!(id in frameCache)) { var st = stageOf(id); frameCache[id] = Boolean(st && $(".a-numbox,.a-topband", st)); }
    return frameCache[id];
  }
  var partCache = {};
  function hasPart(o, id) {   // 선택지가 다루는 부품(has)이 그 쪽의 무대에 있는지 — 없으면 값을 눌러도 바뀌는 것이 없으므로 패널에 내놓지 않는다
    if (!o.has) return true;
    var k = id + "|" + o.has;
    if (!(k in partCache)) { var st = stageOf(id); partCache[k] = Boolean(st && $(o.has, st)); }
    return partCache[k];
  }
  function applies(o, id) {
    if (o.section === "page") return o.kinds.indexOf(DATA.pages[id].kind) >= 0 && hasPart(o, id);
    if (o.section === "frame") return hasFrame(id);
    return true;
  }
  function blocked(o, id) { return Boolean(o.needs && eff(o.needs.key, id) === o.needs.not); }

  /* 값 하나를 설정 묶음 st 에 쓴다(진짜 설정과 미리 보기가 같은 규칙을 씀) */
  function writeValue(st, key, v, scope) {
    var o = optBy[key], target;
    if (scope === "page" && cur) { target = st.pages[cur] || (st.pages[cur] = {}); }
    else { target = st.global; if (cur && st.pages[cur]) { delete st.pages[cur][key]; } }
    target[key] = v;
    if (o.type === "palette") {            // 묶음을 고르면 그 층에서 직접 고른 색은 지움(묶음이 바탕, 직접 고른 값이 그 위)
      COLOR_KEYS.forEach(function (k) { if (k !== key) delete target[k]; });
    }
    if (target === st.global && v === defaults[key]) delete st.global[key];
    Object.keys(st.pages).forEach(function (id) { if (!Object.keys(st.pages[id]).length) delete st.pages[id]; });
  }
  function setValue(key, v, scope) {
    if (!valid(key, v)) return;
    pv = null;
    var b = snap();
    writeValue(state, key, v, scope);
    record(optLabel(key), b);
    changed();
  }
  function optLabel(key) {     // 되돌리기 알림에 쓰는 선택지 이름(계열 색은 계열 이름)
    var o = optBy[key];
    if (!o) return key;
    if (o.label) return o.label;
    var f = PAL.families.filter(function (x) { return x.key === o.family; })[0];
    return f ? f.label + (o.type === "sat" ? " 채도" : " 색") : key;
  }
  /* 미리 보기 — v 가 null 이면 확정된 값으로 되돌림. 지금 쪽과 전체 색만 다시 입힘(다른 쪽은 보이지 않으므로) */
  function preview(key, v) {
    if (v === null || v === undefined) { if (!pv) return; pv = null; live(); return; }
    if (!valid(key, v)) return;
    pv = copy(state);
    writeValue(pv, key, v, ui.scope);
    live();
  }
  function live() { applyRoot(); if (cur) applyPage(cur); paintFontStatus(); }
  function resetValue(key, id) { if (state.pages[id]) { var b = snap(); delete state.pages[id][key]; tidy(); record(optLabel(key) + " 전체 값으로", b); changed(); } }
  function clearPage(id) { var b = snap(); delete state.pages[id]; record("이 쪽만 바꾼 값 지우기", b); changed(); }
  function resetAll() {
    var b = snap();
    state.global = {}; state.pages = {}; pv = null;
    Object.keys(stores).forEach(function (ns) { stores[ns].value = copy(stores[ns].initial); });
    record("처음 값으로", b);
    emit("reset");
    changed();
  }
  function tidy() { Object.keys(state.pages).forEach(function (id) { if (!Object.keys(state.pages[id]).length) delete state.pages[id]; }); }
  function changed() { pv = null; save(); applyAll(); renderToc(); renderTree(); renderPanel(); if (cur) startKeys(cur, true); }

  /* ── 모듈 설정 보관 — store(ns, {clean, initial}) ─────────── */
  function store(ns, opt) {
    ns = String(ns); opt = opt || {};
    var s = stores[ns];
    if (!s) {
      s = stores[ns] = { initial: copy(opt.initial !== undefined ? opt.initial : {}), clean: typeof opt.clean === "function" ? opt.clean : null,
        count: typeof opt.count === "function" ? opt.count : null, label: typeof opt.label === "string" && opt.label ? opt.label : ns };   // count · label = 설정 불러오기 알림에 쓰는 값의 수와 이름
      // 조립이 넣은 확정 값(app/preset.json → DATA.preset.mods.<ns>)이 있으면 그것이 이 모듈의 처음 값 — 보관한 것이 없을 때의 모습이자 「처음 값으로」가 돌아가는 곳
      var pre = DATA.preset && DATA.preset.mods && has(DATA.preset.mods, ns) ? DATA.preset.mods[ns] : undefined;
      if (pre !== undefined) s.initial = cleanMod(s, pre);
      s.value = has(modsRaw, ns) ? cleanMod(s, modsRaw[ns]) : copy(s.initial);
      delete modsRaw[ns];
    }
    return {
      get: function () { return copy(s.value); },
      /* 돌려준 값 = 브라우저 저장이 되었는지(가득 차거나 막힌 곳은 false — 화면에는 입혀짐)
         opt = {group, gap, label} — 같은 group 이 gap(처음 800 ms) 안에 이어지면 되돌리기 한 단계 · label 은 되돌리기 알림의 이름(빼면 저장소 이름) */
      set: function (obj, o) { var b = snap(); s.value = cleanMod(s, obj); return after(b, o); },
      patch: function (fn, o) { var b = snap(), v = copy(s.value), r = fn(v); s.value = cleanMod(s, r === undefined ? v : r); return after(b, o); }
    };
    function after(b, o) {
      o = o || {};
      record(o.label || storeLabel(ns), b, o.group, o.gap);
      var ok = save(); applyAll(); renderTree(); return ok;
    }
  }
  function storeLabel(ns) { var s = stores[ns], nd = nodes[ns] || nodes["all." + ns]; return s && s.label !== ns ? s.label : nd ? nd.label : ns; }

  /* ── 되돌리기 · 다시 하기 — 설정 파일에 들어가는 값 모두(전체 · 쪽별 · 모듈 값)의 앞 모습을 쌓음(50단계 · 새로 고치면 비워짐) ──
     한 단계 = 값 바꿈 하나 · 같은 group 이 이어진 것 · hold(fn) 안의 것 · 처음 값으로 · 설정 불러오기 · 올림 미리 보기는 쌓지 않음 */
  var LIMIT = 50, undoS = [], redoS = [], holding = 0, holdBefore = null, holdLabel = "", replaying = false, lastGroup = null, nsJson = {};
  function snap() {      // 값 모습 — 글로 굳혀 둠(같은 모듈 값은 앞 글을 그대로 써서 메모리를 아낌)
    var m = {};
    Object.keys(stores).forEach(function (ns) {
      var j = JSON.stringify(stores[ns].value);
      if (nsJson[ns] === j) j = nsJson[ns]; else nsJson[ns] = j;
      m[ns] = j;
    });
    return { st: JSON.stringify(state), m: m, raw: JSON.stringify(modsRaw) };
  }
  function sameSnap(a, b) {
    if (a.st !== b.st || a.raw !== b.raw) return false;
    var ka = Object.keys(a.m), kb = Object.keys(b.m);
    return ka.length === kb.length && ka.every(function (k) { return a.m[k] === b.m[k]; });
  }
  function record(label, before, group, gap) {
    if (replaying || !before) return;
    if (holding) { if (!holdLabel) holdLabel = label; return; }
    var now = snap();
    if (sameSnap(before, now)) return;               // 값이 실제로 안 바뀌었으면 쌓지 않음
    var t = Date.now();
    if (group && lastGroup && lastGroup.name === group && t - lastGroup.t < (gap || 800) && undoS[undoS.length - 1] === lastGroup.entry) {
      lastGroup.t = t; redoS = []; paintHist(); return;
    }
    var entry = { snap: before, label: String(label || "값"), page: cur };
    undoS.push(entry);
    if (undoS.length > LIMIT) undoS.shift();
    redoS = [];
    lastGroup = group ? { name: group, t: t, entry: entry } : null;
    paintHist();
  }
  function hold(fn, label) {
    if (typeof fn !== "function") return undefined;
    if (replaying) return fn();
    if (holding++ === 0) { holdBefore = snap(); holdLabel = label ? String(label) : ""; }
    var r;
    try { r = fn(); } catch (e) { endHold(); throw e; }
    if (r && typeof r.then === "function") return r.then(function (v) { endHold(); return v; }, function (e) { endHold(); throw e; });
    endHold();
    return r;
  }
  function endHold() {
    if (--holding > 0) return;
    holding = 0;
    var b = holdBefore, l = holdLabel || "여러 값";
    holdBefore = null; holdLabel = "";
    lastGroup = null;
    record(l, b);
  }
  function applySnap(sn) {
    var st = JSON.parse(sn.st);
    state.global = st.global || {}; state.pages = st.pages || {};
    Object.keys(stores).forEach(function (ns) { stores[ns].value = has(sn.m, ns) ? JSON.parse(sn.m[ns]) : copy(stores[ns].initial); });
    modsRaw = JSON.parse(sn.raw || "{}");
  }
  /* 되돌린 값이 다른 쪽의 것인지 — 쪽 id 를 열쇠로 둔 묶음(state.pages · 모듈의 pages · p 등)에서 달라진 쪽 */
  function pagesIn(a, b) {
    var out = [];
    function scan(x, y) {
      x = x || {}; y = y || {};
      Object.keys(x).concat(Object.keys(y)).forEach(function (k) {
        var vx = x[k], vy = y[k];
        if (!(vx && typeof vx === "object") && !(vy && typeof vy === "object")) return;
        var keys = Object.keys(vx || {}).concat(Object.keys(vy || {}));
        if (keys.length && keys.every(function (id) { return Boolean(DATA.pages[id]); })) {
          keys.forEach(function (id) { if (out.indexOf(id) < 0 && JSON.stringify((vx || {})[id]) !== JSON.stringify((vy || {})[id])) out.push(id); });
        }
      });
    }
    scan(JSON.parse(a.st), JSON.parse(b.st));
    Object.keys(a.m).concat(Object.keys(b.m)).forEach(function (ns) { if (a.m[ns] !== b.m[ns]) scan(a.m[ns] ? JSON.parse(a.m[ns]) : {}, b.m[ns] ? JSON.parse(b.m[ns]) : {}); });
    return out;
  }
  function travel(kind) {
    if (pv) { pv = null; live(); }            // 올림 미리 보기를 먼저 거둠
    var from = kind === "undo" ? undoS : redoS, to = kind === "undo" ? redoS : undoS;
    if (!from.length || replaying) return false;
    var e = from.pop(), now = snap();
    to.push({ snap: now, label: e.label, page: e.page });
    lastGroup = null;
    replaying = true;
    try {
      applySnap(e.snap);
      save(); applyAll(); renderToc(); renderTree(); renderPanel(); if (cur) startKeys(cur, true);   // 쪽을 다시 열지 않음(show 없음)
      var ids = pagesIn(now, e.snap), go = null;
      if (ids.length && ids.indexOf(cur) < 0) go = ids.indexOf(e.page) >= 0 ? e.page : order.filter(function (id) { return ids.indexOf(id) >= 0; })[0];
      if (go) show(go);
      say((kind === "undo" ? "되돌림 — " : "다시 함 — ") + e.label + (go ? " (" + DATA.pages[go].no + " 쪽)" : ""));
      emit("history", kind);
    } finally { replaying = false; }
    paintHist();
    return true;
  }
  function paintHist() {
    var u = $('[data-act="undo"]', head), r = $('[data-act="redo"]', head);
    if (!u || !r) return;
    var lu = undoS[undoS.length - 1], lr = redoS[redoS.length - 1];
    u.setAttribute("aria-disabled", lu ? "false" : "true");
    r.setAttribute("aria-disabled", lr ? "false" : "true");
    u.title = lu ? "되돌리기 — " + lu.label + " (Ctrl+Z)" : "되돌릴 것이 없음 — 값을 바꾸면 쓸 수 있음";
    r.title = lr ? "다시 하기 — " + lr.label + " (Ctrl+Y)" : "다시 할 것이 없음 — 되돌린 뒤에 쓸 수 있음";
  }
  function cleanMod(s, obj) {
    if (obj === undefined) return copy(s.initial);
    if (!s.clean) return copy(obj);
    try { var c = s.clean(copy(obj)); return c === undefined ? copy(s.initial) : copy(c); } catch (e) { return copy(s.initial); }
  }

  /* ── 색: 구실 변수의 값만 바꾼다 ─────────────────────── */
  var BASE = {};
  function readBase() {
    var cs = getComputedStyle(root);
    ["tone", "tone-deep", "tone-soft", "accent"].forEach(function (k) { BASE[k] = cs.getPropertyValue("--e-" + k).trim(); });
    PAL.families.concat([{ key: "t" }]).forEach(function (f) { BASE[f.key] = [parseFloat(cs.getPropertyValue("--e-" + f.key + "-h")), parseFloat(cs.getPropertyValue("--e-" + f.key + "-s"))]; });
    var st = $(".stage");
    if (st) { var ss = getComputedStyle(st); ["--ff", "--ff-title", "--ff-serif", "--ff-num"].forEach(function (k) { BASE[k] = ss.getPropertyValue(k).trim(); }); }
  }
  /* get(key) 로 값을 받아 변수 묶음을 만든다 — 값이 null 이면 「E_theme.css 의 값 그대로」 */
  function colorVars(get) {
    var p = palBy[get("palette")] || PAL.palettes[0], v = p.vars || {}, out = {};
    var tone = toneBy[get("tone")] || null;
    out["--e-tone"] = tone ? tone.tone : v.tone || null;
    out["--e-tone-deep"] = tone ? tone.deep : v.deep || null;
    out["--e-tone-soft"] = tone ? tone.soft : v.soft || null;
    out["--e-title"] = tone ? null : v.title || null;
    var th = tone ? tone.t : v.t || null;       // 틀 색의 색상 · 채도 — 위 띠 · 표 머리가 이 값으로 명암 단계를 그림
    out["--e-t-h"] = th ? String(th[0]) : null;
    out["--e-t-s"] = th ? th[1] + "%" : null;
    var red = null, redPicked = false;
    PAL.families.forEach(function (f) {
      var k = f.key, hue = hueBy[k] && hueBy[k][get("fam_" + k)], sat = satBy[get("sat_" + k)] || { k: 1 };
      var pair = hue ? [hue.h, hue.s] : v[k] || null;
      if (!pair && sat.k !== 1) pair = BASE[k];
      out["--e-" + k + "-h"] = pair ? String(pair[0]) : null;
      out["--e-" + k + "-s"] = pair ? Math.min(100, Math.round(pair[1] * sat.k)) + "%" : null;
      if (k === "r") { red = pair ? [pair[0], Math.min(100, Math.round(pair[1] * sat.k))] : null; redPicked = Boolean(hue); }
    });
    out["--e-accent"] = v.accent && !redPicked ? v.accent : red ? "hsl(" + red[0] + " " + red[1] + "% 46%)" : null;
    return out;
  }
  function putVars(el, vars, explicit) {
    Object.keys(vars).forEach(function (k) {
      var val = vars[k];
      if (val === null && explicit) {       // 무대에 따로 줄 때는 빈 값도 채운다(물려받은 값이 섞이지 않게)
        var short = k.replace("--e-", "");
        if (BASE[short] !== undefined && typeof BASE[short] === "string") val = BASE[short];
        else if (/-h$/.test(short)) val = String(BASE[short.slice(0, 1)][0]);
        else if (/-s$/.test(short)) val = BASE[short.slice(0, 1)][1] + "%";
        else val = "initial";
      }
      if (val === null) el.style.removeProperty(k); else el.style.setProperty(k, val);
    });
  }
  function swatches(vars) {
    function fam(k, l) { var h = vars["--e-" + k + "-h"], s = vars["--e-" + k + "-s"]; return "hsl(" + (h === null ? BASE[k][0] : h) + " " + (s === null ? BASE[k][1] + "%" : s) + " " + l + "%)"; }
    return [vars["--e-tone"] || BASE.tone, vars["--e-accent"] || BASE.accent, fam("b", 32), fam("o", 62), fam("g", 42)];
  }

  /* ── 글꼴: 네 갈래(한글 · 영문 · 숫자 · 기호)를 unicode-range 로 나눈 별칭으로 얹는다 ── */
  var fontState = {}, fontJobs = [], faceMade = {};
  var WMAP = { light: { 400: 300, 700: 600 }, normal: { 400: 400, 700: 700 }, heavy: { 400: 600, 700: 900 } };
  var clsRange = byKey(FONTS.classes, "key");
  function nearest(list, want) { return list.slice().sort(function (a, b) { return Math.abs(a - want) - Math.abs(b - want) || b - a; })[0]; }
  function fontSrc(f, cls, w) {
    if (f.kind === "system") return f.local.map(function (n) { return 'local("' + n + '")'; }).join(", ");
    var url;
    if (f.fontsource) {
      var sub = (f.subsets && f.subsets[cls]) || "latin";
      url = FONTS.cdn + FONTS.fontsourcePattern.replace(/\{name\}/g, f.fontsource).replace("{version}", f.version).replace("{subset}", sub).replace("{weight}", String(w));
    } else {
      url = f.files[String(w)];
      if (!/^https:/.test(url)) url = FONTS.cdn + url;
    }
    return 'url("' + url + '")';
  }
  /* 글꼴 f 의 갈래 cls 를 굵기 꼴 wm 으로 쓰는 별칭을 만들고 이름을 돌려준다(이미 만들었으면 이름만) */
  function alias(f, cls, wm) {
    var name = "ELS-" + cls + "-" + f.id + "-" + wm;
    if (faceMade[name] || !window.FontFace || !clsRange[cls]) return name;
    faceMade[name] = true;
    if (!fontState[f.id]) fontState[f.id] = f.kind === "system" ? "pc" : "loading";
    [400, 700].forEach(function (slot) {
      var w = nearest(f.weights, (WMAP[wm] || WMAP.normal)[slot]);
      try {
        var face = new FontFace(name, fontSrc(f, cls, w), { weight: String(slot), style: "normal", unicodeRange: clsRange[cls].range, display: "swap" });
        doc.fonts.add(face);
        var job = face.load().then(function () { if (fontState[f.id] === "loading") fontState[f.id] = "ok"; }, function () { if (f.kind !== "system") fontState[f.id] = "fail"; else fontState[f.id] = "none"; })
          .then(function () { paintFontStatus(); order.forEach(fixNumbox); fit(); });
        fontJobs.push(job);
      } catch (e) { fontState[f.id] = "fail"; }
    });
    return name;
  }
  /* 목록 줄에 그 글꼴 이름을 보이는 글꼴 — 줄이 화면에 들어올 때 한 굵기(400)만 불러옴 */
  function rowFace(f, cls) {
    var c = cls === "title" || cls === "serif" || (cls === "latin" && /[가-힣]/.test(f.name) && f.for.indexOf("hangul") >= 0) ? "hangul" : cls, name = "ELS-row-" + c + "-" + f.id;   // 영문 목록에서 이름이 한글인 글꼴은 한글이 든 파일로
    if (!faceMade[name] && window.FontFace) {
      faceMade[name] = true;
      try {
        var face = new FontFace(name, fontSrc(f, c, nearest(f.weights, 400)), { weight: "400", style: "normal", display: "swap" });
        doc.fonts.add(face);
        face.load().then(null, function () { /* 못 불러오면 줄의 이름이 틀의 글꼴로 보임 */ });
      } catch (e) { /* 그대로 */ }
    }
    return 'font-family:"' + name + '","Noto Sans KR","Malgun Gothic",sans-serif';
  }
  function settleFonts(ms) {
    var all = Promise.all(fontJobs.slice()).catch(function () {});
    return Promise.race([all, new Promise(function (ok) { setTimeout(ok, ms); })]);
  }
  function q(name) { return '"' + name + '"'; }
  function fontVars(get) {
    var wm = get("fWeight") || "normal", out = { "--ff": null, "--ff-title": null, "--ff-serif": null, "--ff-num": null, "--ff-nanum": null };
    var H = fontBy[get("fHangul")] || null;
    function pick(key, follow) { var v = get(key); return v === "same" ? follow : fontBy[v] || null; }
    var L = pick("fLatin", H), D = pick("fDigit", L), Sy = pick("fSymbol", H);
    var names = [];
    [[D, "digit"], [L, "latin"], [Sy, "symbol"], [H, "hangul"]].forEach(function (x) { if (x[0] && x[0].for.indexOf(x[1]) >= 0) names.push(q(alias(x[0], x[1], wm))); });
    function whole(f) { return ["digit", "latin", "symbol", "hangul"].filter(function (c) { return f.for.indexOf(c) >= 0; }).map(function (c) { return q(alias(f, c, wm)); }); }
    if (names.length) { out["--ff"] = names.concat([BASE["--ff"]]).join(","); out["--ff-nanum"] = out["--ff"]; }
    var tv = get("fTitle"), T = fontBy[tv];
    if (T) out["--ff-title"] = whole(T).concat(names, [BASE["--ff-title"]]).join(",");
    else if (tv === "same" && names.length) out["--ff-title"] = names.concat([BASE["--ff-title"]]).join(",");
    if (D && D.for.indexOf("digit") >= 0) out["--ff-num"] = [q(alias(D, "digit", wm)), BASE["--ff-num"]].join(",");
    var SF = fontBy[get("fSerif")];
    if (SF) out["--ff-serif"] = whole(SF).concat([BASE["--ff-serif"]]).join(",");
    return out;
  }
  /* 모듈용 — 글꼴 id 로 화면 틀의 별칭(갈래별 unicode-range · 400 / 700 두 자리)을 만들고 font-family 값을 돌려줌. 쓰는 순간 그 글꼴을 불러옴
     cls 를 주면 그 갈래만(hangul · latin · digit · symbol — title · serif 는 hangul), 빼면 그 글꼴이 가진 모든 갈래 · wm = light / normal / heavy */
  function fontFamilyOf(id, cls, wm) {
    var f = fontBy[id];
    if (!f) return "";
    wm = WMAP[wm] ? wm : "normal";
    if (cls === "title" || cls === "serif") cls = "hangul";
    var cs = cls ? [cls] : ["digit", "latin", "symbol", "hangul"];
    var names = cs.filter(function (c) { return f.for.indexOf(c) >= 0 && clsRange[c]; }).map(function (c) { return q(alias(f, c, wm)); });
    return names.concat(['"Noto Sans KR"', '"Malgun Gothic"', '"맑은 고딕"', "sans-serif"]).join(",");
  }
  var FONT_WORD = { loading: "불러오는 중", ok: "불러옴", fail: "불러오지 못함 — 원래 글꼴로 보임", pc: "PC 글꼴", none: "이 PC 에 없음 — 원래 글꼴로 보임" };
  function paintFontStatus() {
    $$("[data-fstat]", panel).forEach(function (el) {
      var v = eff(el.getAttribute("data-fstat"), cur), f = fontBy[v];
      el.textContent = f ? f.name + " · " + f.rank + " · " + (FONT_WORD[fontState[f.id]] || "") : v === "same" ? "" : "레퍼런스 템플릿의 글꼴 줄 그대로";
    });
  }

  /* ── 설정을 화면에 입힌다 ───────────────────────────── */
  function applyRoot() {
    var g = S().global;
    putVars(root, colorVars(function (k) { return has(g, k) ? g[k] : defaults[k]; }), false);
  }
  function applyAll() {
    applyRoot();
    order.forEach(applyPage);
    root.setAttribute("data-shell", ui.dark ? "dark" : "light");
    root.style.setProperty("--sh-k", String([1, 1.12, 1.25, 1.4][ui.size] || 1));
    paintSides();
  }
  function applyPage(id) {
    var s = sec(id), st = stageOf(id);
    if (!st) return;
    function get(k) { return eff(k, id); }
    OPT.options.forEach(function (o) {
      if (!o.attr) return;
      if (applies(o, id)) st.setAttribute("data-o-" + o.attr, get(o.key)); else st.removeAttribute("data-o-" + o.attr);
    });
    var fxOn = get("fx") !== "off";
    s.setAttribute("data-turn", fxOn ? get("fxTurn") : "none");
    s.setAttribute("data-kw", get("kwStyle"));
    s.setAttribute("data-cap", get("capStyle"));
    var own = S().pages[id] || {};
    var ownColor = COLOR_KEYS.some(function (k) { return has(own, k); });
    var cv = colorVars(get);
    if (ownColor) putVars(st, cv, true); else Object.keys(cv).forEach(function (k) { st.style.removeProperty(k); });
    putVars(st, fontVars(get), false);
    fixNumbox(id);
    markKw(st);
    if (started) emit("apply", id);
  }
  /* 번호 상자의 숫자 — 숫자 글꼴을 바꾸면 그 글꼴의 실제 글자 높이를 재서 상자 한가운데에 오게 한다(글꼴마다 위아래 여백이 달라 그대로 두면 상자 밖으로 나감) */
  var inkCtx = null;
  function fixNumbox(id) {
    var st = stageOf(id), el = st && $(".a-numbox span", st);
    if (!el) return;
    st.style.removeProperty("--e-nb-top"); st.style.removeProperty("--e-nb-fs");
    if (!st.style.getPropertyValue("--ff-num")) return;       // 처음 글꼴이면 템플릿의 자리 그대로
    try {
      inkCtx = inkCtx || doc.createElement("canvas").getContext("2d");
      var cs = getComputedStyle(el), fs = parseFloat(cs.fontSize), box = el.parentNode.offsetHeight;
      inkCtx.font = cs.fontWeight + " " + fs + "px " + cs.fontFamily;
      var m = inkCtx.measureText(el.getAttribute("data-n") || el.textContent);
      if (!(m.fontBoundingBoxAscent >= 0) || !(m.actualBoundingBoxAscent > 0)) return;
      var A = m.fontBoundingBoxAscent, D = m.fontBoundingBoxDescent, up = m.actualBoundingBoxAscent, down = m.actualBoundingBoxDescent;
      var k = Math.min(1, box * 0.72 / (up + down));
      var base = (fs - (A + D)) / 2 + A, mid = base - (up - down) / 2;      // 줄 상자(높이 = 글자 크기) 안에서 글자 한가운데의 자리
      st.style.setProperty("--e-nb-top", ((fs / 2 - mid) * k).toFixed(1) + "px");
      if (k < 1) st.style.setProperty("--e-nb-fs", k.toFixed(3));
    } catch (e) { /* 잴 수 없는 브라우저에서는 템플릿의 자리 그대로 */ }
  }

  /* ── 표지의 빛 자리 · 어두운 바탕 위의 키워드 ─────────── */
  function prepStages() {   // 표지의 빛 점(.e-glow__p)은 쪽 파일에 들어 있다 — 여기서는 만들지 않고 꼴(E_opts.css)만 준다
    order.forEach(wrapKeys);
  }
  /* 키워드가 놓인 글의 색을 보고 꼴을 정한다 — 어두운 바탕 위 밝은 글이면 밝은 꼴(kw--light), 이미 색이 든 글이면 밑줄 한 가지만(kw--ink)
     밝아지기 전의 글 색을 봐야 하므로(「강조 색 글」 꼴은 밝아진 키워드의 색을 바꿈) 같은 클래스의 빈 사본을 잠깐 넣어 그 색을 잰다 */
  function markKw(st) {
    $$(".kw", st).forEach(function (el) {
      var probe = el.cloneNode(false);
      probe.classList.remove("is-lit", "kw--light", "kw--ink");
      probe.style.cssText = "position:absolute; visibility:hidden; transition:none";
      el.parentNode.insertBefore(probe, el);
      var m = getComputedStyle(probe).color.match(/[\d.]+/g);
      el.parentNode.removeChild(probe);
      if (!m) return;
      var r = Number(m[0]), g = Number(m[1]), b = Number(m[2]);
      el.classList.toggle("kw--light", (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 > 0.62);
      el.classList.toggle("kw--ink", Math.max(r, g, b) - Math.min(r, g, b) > 70);
    });
  }
  function wrapText(rootEl, word, cls, n) {
    var walker = doc.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT, null), node;
    while ((node = walker.nextNode())) {
      if (node.parentNode.closest("svg,script,style,." + cls)) continue;
      var i = node.nodeValue.indexOf(word);
      if (i < 0) continue;
      if (/flex|grid/.test(getComputedStyle(node.parentNode).display)) continue;   // flex 상자 바로 아래의 글은 감싸면 낱말이 따로 놀아 건드리지 않음
      var mid = node.splitText(i); mid.splitText(word.length);
      var span = doc.createElement("span");
      span.className = cls; span.setAttribute("data-kw", String(n));
      mid.parentNode.insertBefore(span, mid); span.appendChild(mid);
      return true;
    }
    return false;
  }
  function wrapKeys(id) {
    var s = sec(id), st = stageOf(id), cap = $(".cap", s), keys = DATA.pages[id].keys || [];
    if (!st) return;
    if (!$(".kw", st)) keys.forEach(function (w, i) { if (w) wrapText(st, w, "kw", i + 1); });   // 쪽 파일이 감싸 두지 않았으면 낱말을 찾아 감쌈
    markKw(st);
    if (cap) { keys.forEach(function (w, i) { if (w) wrapText(cap, w, "cap-kw", i + 1); }); cap.hidden = !cap.textContent.trim(); }   // 자막이 없는 쪽은 빈 자막 상자를 숨김
  }

  /* ── 자막 낱말 순서대로 키워드가 밝아진다(움직임 줄이기에서도 순서는 그대로) ── */
  var keyTimers = [];
  function stopKeys() { keyTimers.forEach(clearTimeout); keyTimers = []; }
  /* 쪽을 열 때 · 다시 보기 때 — 모듈이 keys 에 true 를 돌려주면 키워드를 꺼 두고 모듈이 DeckApp.startKeys(id) 를 부를 때까지 기다림 */
  function beginKeys(id) {
    if (!printing && ask("keys", id)) {
      stopKeys();
      var s = sec(id);
      if (s) $$(".kw,.cap-kw", s).forEach(function (el) { el.classList.remove("is-lit"); });
      return;
    }
    startKeys(id, false);
  }
  function startKeys(id, instant) {
    stopKeys();
    var s = sec(id), st = stageOf(id);
    if (!s || !st) return;
    var marks = $$(".kw", st).concat($$(".cap-kw", s)), n = (DATA.pages[id].keys || []).length;
    if (instant || printing) { marks.forEach(function (el) { el.classList.add("is-lit"); el.classList.remove("is-past"); }); return; }   // 모두 밝힌 모습 = 옅어진 것 없음
    marks.forEach(function (el) { el.classList.remove("is-lit", "is-past"); });
    var gap = { fast: 550, normal: 950, slow: 1600 }[eff("kwSpeed", id)] || 950;
    for (var i = 1; i <= n; i++) (function (k) {
      keyTimers.push(setTimeout(function () {     // k 번째가 밝아지면 앞 키워드의 면은 옅어짐(is-past — 글은 그대로) · 마지막은 밝은 채
        marks.forEach(function (el) { var j = Number(el.getAttribute("data-kw")); if (j === k) el.classList.add("is-lit"); else if (j < k && el.classList.contains("is-lit")) el.classList.add("is-past"); });
      }, 500 + (k - 1) * gap));
    })(i);
  }

  /* ── 번호 상자의 숫자 올라가기 ────────────────────────── */
  function countUp(id) {
    var st = stageOf(id), el = st && $(".a-numbox span", st);
    if (!el) return;
    if (!el.hasAttribute("data-n")) el.setAttribute("data-n", el.textContent);
    var to = parseInt(el.getAttribute("data-n"), 10);
    el.textContent = el.getAttribute("data-n");
    if (printing || mqReduce.matches || isNaN(to) || eff("fx", id) === "off" || eff("fxCount", id) !== "count") return;
    var t0 = null, pad = el.getAttribute("data-n").length;
    function tick(t) {
      if (cur !== id || printing) { el.textContent = el.getAttribute("data-n"); return; }
      if (t0 === null) t0 = t;
      var k = Math.min(1, (t - t0) / 700), v = String(Math.round(to * k));
      while (v.length < pad) v = "0" + v;
      el.textContent = v;
      if (k < 1) window.requestAnimationFrame(tick);
    }
    window.requestAnimationFrame(tick);
  }

  /* ── 무대 맞춤과 쪽 넘기기 ─────────────────────────── */
  function isFull() { return app.classList.contains("is-full"); }
  function fit() {
    var on = $(".pg.is-on", view);
    if (!on) return;
    var maxW = "";
    if (!mqNarrow.matches || isFull()) {   // 넓은 화면: 무대 + 자막 + 넘김 줄이 한 화면에 들어오게(발표 보기에서는 자막이 없으므로 그 자리를 셈하지 않음)
      var cap = $(".cap", on), nav = $(".app-nav", view), cs = getComputedStyle(view);
      var h = view.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) - (cap && cap.offsetHeight ? cap.offsetHeight + 10 : 0) - (nav ? nav.offsetHeight + 10 : 0);
      maxW = Math.max(320, Math.floor(h * 16 / 9)) + "px";
    }
    $$(".pg", view).forEach(function (s) { s.style.maxWidth = maxW; });
    $$("[data-fit]", on).forEach(function (box) {
      var w = box.clientWidth, st = $(".stage", box);
      if (w && st) st.style.setProperty("--k", (w / parseFloat(box.getAttribute("data-fit"))).toFixed(5));
    });
  }
  function runScript(id) {
    if (ran[id] || !window.DECK_SCRIPTS || !window.DECK_SCRIPTS[id]) return;
    ran[id] = true;
    try { window.DECK_SCRIPTS[id](stageOf(id)); } catch (e) { if (window.console) console.error("쪽 스크립트", id, e); }
  }
  /* 장 넘김의 사라짐 — 「서서히」 · 「옆으로 밀기」면 앞 쪽을 그 자리에 붙잡아(position:fixed) LEAVE ms 동안 옅게 한 뒤 치우고, 새 쪽은 그만큼 늦게 나타남
     움직임 줄이기: 새 쪽은 바로 보이고 앞 쪽만 그 위에서 옅어짐(겹쳐 바뀜 · 자리 이동 없음) · 빠르게 넘기면 남은 앞 쪽을 먼저 치움 */
  var LEAVE = 200, leaving = null, leaveTimer = 0;
  function endLeave() {
    clearTimeout(leaveTimer);
    if (!leaving) return;
    leaving.classList.remove("is-leaving");
    ["left", "top", "width"].forEach(function (k) { leaving.style.removeProperty(k); });
    leaving.style.removeProperty("--sf"); leaving = null;
  }
  function leave(old, next) {
    endLeave();
    var t = next && next.getAttribute("data-turn");
    if (next) next.style.removeProperty("--turn-delay");
    if (!old || !next || old === next || printing || !old.classList.contains("is-on") || (t !== "fade" && t !== "slide")) return;
    var r = old.getBoundingClientRect(), fitBox = $(".stage-fit", old);
    if (!r.width || r.bottom < 0 || r.top > window.innerHeight) return;
    old.style.setProperty("--sf", fitBox ? getComputedStyle(fitBox).opacity : "1");   // 아직 나타나는 중이던 쪽이면 그 짙기에서 옅어짐(깜빡이지 않게)
    old.style.left = r.left + "px"; old.style.top = r.top + "px"; old.style.width = r.width + "px";
    old.classList.add("is-leaving");
    leaving = old;
    if (!mqReduce.matches) next.style.setProperty("--turn-delay", LEAVE + "ms");
    leaveTimer = setTimeout(endLeave, LEAVE + 30);
  }
  function show(id, keepFocus) {
    if (order.indexOf(id) < 0) id = order[0];
    var same = cur === id;
    if (!same && pv) { pv = null; applyRoot(); if (cur) applyPage(cur); }
    var old = !same && cur ? sec(cur) : null;
    cur = id;
    if (!same) leave(old, sec(id));
    $$(".pg", view).forEach(function (s) { s.classList.toggle("is-on", s.getAttribute("data-id") === id); });
    fit();
    runScript(id);
    try { if (window.location.hash !== "#" + id) window.history.replaceState(null, "", "#" + id); } catch (e) { /* 파일로 연 곳에서 막히면 그대로 둠 */ }
    renderToc(); renderNav();
    if (!same) { renderTree(); renderPanel(); beginKeys(id); countUp(id); keepStage(); emit("show", id); }
    if (!keepFocus && !same && doc.activeElement && doc.activeElement !== doc.body && toc.contains(doc.activeElement)) { var b = $('.tc-pages [data-id="' + id + '"]', toc); if (b) b.focus(); }
  }
  /* ← → · PageUp / PageDown · 「이전」 「다음」 — 넘기기 직전에 step 을 물음(모듈이 true 면 이번 넘김을 하지 않음 · 맨 끝 쪽에서도 물음) */
  function step(d) {
    if (pv) { pv = null; live(); }          // 넘기기 전에 떠 있던 미리 보기는 되돌림(목록 · 값 단추에 포커스나 마우스가 남아 있어도)
    if (ask("step", d)) return;
    var i = order.indexOf(cur) + d;
    if (i >= 0 && i < order.length) show(order[i]);
  }
  /* 좁은 화면에서 바꾸기 서랍(아래 절반)을 펴면 무대를 화면 맨 위로 올려, 값을 누르는 동안 무대가 서랍 위에 보이게 한다 */
  function keepStage() {
    if (!mqNarrow.matches || drawer !== "panel" || isFull()) return;
    var box = $(".pg.is-on .stage-fit", view);
    if (box) window.scrollTo(0, Math.max(0, window.pageYOffset + box.getBoundingClientRect().top));
  }

  /* ── 양옆 사이드바: 펴고 접기 · 폭 ─────────────────────── */
  function sideOpen(which) { return mqNarrow.matches ? drawer === which : Boolean(ui[which]); }
  function toggleSide(which, open) {
    if (open === undefined) open = !sideOpen(which);
    if (mqNarrow.matches) drawer = open ? which : drawer === which ? null : drawer;
    else { ui[which] = open; save(); }
    paintSides(); fit(); if (which === "panel" && open) keepStage();
  }
  function widthOf(which) {     // 기억한 폭을 지금 창에 맞게 줄인 값 — 무대 자리를 360 px 이상 남김
    var other = which === "tree" ? "panel" : "tree", room = window.innerWidth - 360 - (sideOpen(other) ? widthOf0(other) : 0);
    return Math.max(W_MIN[which], Math.min(W_MAX[which], ui[which + "W"], room));
  }
  function widthOf0(which) { return Math.max(W_MIN[which], Math.min(W_MAX[which], ui[which + "W"])); }
  var grips = {};
  function paintSides() {
    var t = sideOpen("tree"), p = sideOpen("panel");
    app.classList.toggle("is-tree", t);
    app.classList.toggle("is-panel", p);
    ["tree", "panel"].forEach(function (w) {
      var px = widthOf(w);
      app.style.setProperty("--" + w + "-w", px + "px");
      if (grips[w]) { grips[w].setAttribute("aria-valuenow", String(px)); grips[w].setAttribute("aria-valuemax", String(W_MAX[w])); }
    });
    if (head.firstChild) paintHead();
    if (p && typeof hideToast === "function" && toast) hideToast();       // 패널이 펴지면 알림은 패널 줄에만
  }
  function makeGrip(which) {
    var g = doc.createElement("div"), drag = null;
    g.className = "sb-grip sb-grip--" + which;
    g.setAttribute("role", "separator"); g.setAttribute("aria-orientation", "vertical"); g.tabIndex = 0;
    g.setAttribute("aria-label", which === "tree" ? "설정 항목의 폭" : "바꾸기의 폭");
    g.setAttribute("aria-controls", which === "tree" ? "app-tree" : "app-panel");
    g.setAttribute("aria-valuemin", String(W_MIN[which]));
    g.title = "끌어서 폭 조절 · 두 번 누르면 처음 폭";
    var dir = which === "tree" ? 1 : -1;
    function setW(px, keep) { ui[which + "W"] = Math.round(Math.max(W_MIN[which], Math.min(W_MAX[which], px))); paintSides(); fit(); if (keep) save(); }
    g.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      e.preventDefault();
      try { g.setPointerCapture(e.pointerId); } catch (x) { /* 그대로 */ }
      drag = { x: e.clientX, w: widthOf(which) };
      g.classList.add("is-drag"); app.classList.add("is-resizing");
    });
    g.addEventListener("pointermove", function (e) { if (drag) setW(drag.w + dir * (e.clientX - drag.x), false); });
    function end() { if (!drag) return; drag = null; g.classList.remove("is-drag"); app.classList.remove("is-resizing"); save(); }
    g.addEventListener("pointerup", end);
    g.addEventListener("pointercancel", end);
    g.addEventListener("lostpointercapture", end);
    g.addEventListener("dblclick", function () { setW(W_DEF[which], true); });
    g.addEventListener("keydown", function (e) {
      var d = e.shiftKey ? 64 : 16, w = widthOf(which);
      if (e.key === "ArrowRight") setW(w + d * dir, true);
      else if (e.key === "ArrowLeft") setW(w - d * dir, true);
      else if (e.key === "Home") setW(W_MIN[which], true);
      else if (e.key === "End") setW(W_MAX[which], true);
      else if (e.key === "Enter") setW(W_DEF[which], true);
      else return;
      e.preventDefault();
    });
    grips[which] = g;
    return g;
  }
  var treeIn = doc.createElement("div"), panelIn = doc.createElement("div");
  treeIn.className = "sb-in"; panelIn.className = "sb-in";
  tree.innerHTML = ""; tree.appendChild(treeIn); tree.appendChild(makeGrip("tree"));
  panel.innerHTML = ""; panel.appendChild(panelIn); panel.appendChild(makeGrip("panel"));

  /* ── 위쪽 머리 줄: [자료 이름 두 줄 | 쪽 목록(교시 줄 + 쪽 줄) | 단추 두 줄] ── */
  var headExtra = [];      // 모듈이 머리 줄에 더한 단추(DeckApp.headButton) — 2줄의 「PDF 인쇄」 옆 두 칸 · 하나만 둠(뒤에 부른 것이 앞의 것을 바꿈)
  function headButton(o) {
    if (!o || !o.id || !o.label || typeof o.onClick !== "function") return false;
    headExtra = [{ id: String(o.id), label: String(o.label), title: String(o.title || ""), onClick: o.onClick }];
    renderHead();
    return true;
  }
  function renderHead() {
    head.innerHTML = '<div class="hd-title" title="' + esc([DATA.course || DATA.title, DATA.ver, DATA.tag].filter(Boolean).join(" · ")) + '"><strong>' + esc(DATA.course || DATA.title) + "</strong></div>" +
      '<div class="hd-tools' + (headExtra.length ? " hd-tools--x" : "") + '" role="group" aria-label="만드는 화면의 보기 조작(무대 · 발표 · PDF 는 그대로)">' +
      '<button type="button" data-act="undo" aria-keyshortcuts="Control+Z">되돌리기</button><button type="button" data-act="redo" aria-keyshortcuts="Control+Y Control+Shift+Z">다시 하기</button>' +
      '<button type="button" data-act="smaller">글자 작게</button><button type="button" data-act="bigger">글자 크게</button><button type="button" data-act="dark"></button>' +
      '<button type="button" data-act="tree" class="hd-side hd-side--tree" aria-controls="app-tree">설정 항목</button>' +
      '<button type="button" data-act="full" class="hd-full">발표 보기</button><button type="button" data-act="print">PDF 인쇄</button>' +
      headExtra.map(function (x) { return '<button type="button" class="hd-x" data-hx="' + esc(x.id) + '"' + (x.title ? ' title="' + esc(x.title) + '"' : "") + ">" + esc(x.label) + "</button>"; }).join("") +
      '<button type="button" data-act="panel" class="hd-side hd-side--panel" aria-controls="app-panel">바꾸기</button></div>';
    head.insertBefore(toc, $(".hd-tools", head));      // 쪽 목록을 머리 줄 가운데로 — 양옆의 자료 이름과 단추는 두 줄
    paintHead();
  }
  function paintHead() {
    var d = $('[data-act="dark"]', head);
    if (!d) return;
    d.textContent = ui.dark ? "밝게" : "어둡게";
    d.title = "만드는 화면(머리 줄 · 양옆 · 자막 · 넘김 줄)을 " + (ui.dark ? "밝게" : "어둡게") + " — 무대 · 발표 보기 · PDF 의 색은 그대로";
    ["tree", "panel"].forEach(function (w) {     // 펴 있을 때 접는 단추는 그 사이드바 머리의 「접기」 한 곳
      var b = $('.hd-tools [data-act="' + w + '"]', head), o = sideOpen(w);
      b.hidden = o; b.setAttribute("aria-expanded", o ? "true" : "false");
    });
    /* 꺼진 단추도 올리면 까닭이 보이게 disabled 대신 aria-disabled(누름은 act 에서 막음) */
    var sm = $('[data-act="smaller"]', head), bg = $('[data-act="bigger"]', head);
    var stt = window.DeckApp && window.DeckApp.sizeTarget;
    if (stt && typeof stt.step === "function") {      // 무대의 글을 맡은 모듈이 있음 — 끝 값의 알림은 그 모듈이 알림 줄로
      sm.setAttribute("aria-disabled", "false"); bg.setAttribute("aria-disabled", "false");
      sm.title = "고른 항목의 글자를 작게 — 고른 것이 없으면 이 쪽의 글 전체를 같은 비율로 작게";
      bg.title = "고른 항목의 글자를 크게 — 고른 것이 없으면 이 쪽의 글 전체를 같은 비율로 크게";
    } else {
      sm.setAttribute("aria-disabled", ui.size <= 0 ? "true" : "false");
      bg.setAttribute("aria-disabled", ui.size >= 3 ? "true" : "false");
      sm.title = ui.size <= 0 ? "가장 작은 크기 — 더 작게 할 수 없음" : "만드는 화면의 글자를 작게 — 무대 글은 그대로";
      bg.title = ui.size >= 3 ? "가장 큰 크기 — 더 크게 할 수 없음" : "만드는 화면의 글자를 크게 — 무대 글은 그대로";
    }
    paintHist();
  }
  /* 쪽 이름 바꾸기 — 모듈(고른 항목의 쪽 제목 편집)이 부름 · text 가 null 이면 조립 때의 이름 · 보관은 부른 모듈의 몫 */
  var titles = {};
  function titleOf(id) { return has(titles, id) ? titles[id] : DATA.pages[id] ? DATA.pages[id].title : ""; }
  function retitle(id, text) {
    if (!DATA.pages[id]) return false;
    if (text === null || text === undefined) delete titles[id]; else titles[id] = String(text).replace(/\s+/g, " ").trim();
    if (started) { renderToc(); if (ui.node === "page" && id === cur) renderPanel(); }
    return true;
  }
  var ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"];
  function periodParts(p) {     // 「1교시 스마트제조의 …」 → I · 스마트제조의 … (교시가 아닌 묶음은 이름 그대로)
    var m = /^(\d+)교시\s+(.*)$/.exec(p.name);
    if (m) return { r: ROMAN[Number(m[1]) - 1] || m[1], t: m[2] };
    m = /^([IVX]+)\.\s+(.*)$/.exec(p.name);
    return m ? { r: m[1], t: m[2] } : null;
  }
  function periodTab(p, on) {
    var pp = periodParts(p);
    if (!pp) return '<button type="button" role="tab" data-period="' + esc(p.id) + '" aria-selected="' + on + '" title="' + esc(p.name) + '"><b>' + esc(p.name) + "</b></button>";
    var full = pp.r + ". " + pp.t;
    return '<button type="button" role="tab" class="tc-per' + (on ? " is-wide" : "") + '" data-period="' + esc(p.id) + '" aria-selected="' + on + '" title="' + esc(full) + '"' + (on ? "" : ' aria-label="' + esc(full) + '"') + ">" +
      (on ? "<b>" + pp.r + ".</b><span>" + esc(pp.t) + "</span>" : "<b>" + pp.r + "</b>") + "</button>";
  }
  function renderToc() {
    if (!cur) return;
    var pd = periodOf[cur];
    function row(cls, label, inner) {     // 가로로 미는 줄 — 내용이 창보다 길면 양 끝에 「더 있음」 단추가 나온다
      return '<div class="tc-wrap tc-wrap--' + cls + '"><button type="button" class="tc-more tc-more--l" data-more="-1" aria-label="' + esc(label) + ' 줄의 앞쪽 보기" hidden>‹</button>' +
        '<div class="tc-row tc-' + cls + '" role="tablist" aria-label="' + esc(label) + '">' + inner + "</div>" +
        '<button type="button" class="tc-more tc-more--r" data-more="1" aria-label="' + esc(label) + ' 줄의 뒤쪽 보기" hidden>›</button></div>';
    }
    var html = row("periods", "장", DATA.periods.map(function (p) { return periodTab(p, p === pd); }).join(""));
    var pdp = periodParts(pd);
    html += row("pages", (pdp ? pdp.r + ". " + pdp.t : pd.name) + " 의 쪽", pd.pages.map(function (id) {
      var pg = DATA.pages[id], n = localCount(id), tt = titleOf(id);
      return '<button type="button" role="tab" data-id="' + esc(id) + '" aria-selected="' + (id === cur ? "true" : "false") + '" aria-label="' + esc(pg.no + " " + tt) + '" title="' + esc(pg.no + " " + tt + (n ? " — 이 쪽만 바꾼 값 " + n + "개" : "")) + '"><b>' + pg.no + "</b><span>" + esc(tt) + "</span>" + (n ? '<i class="tc-dot" aria-hidden="true"></i>' : "") + "</button>";
    }).join(""));
    var hadFocus = toc.contains(doc.activeElement) ? doc.activeElement.getAttribute("data-id") || "p:" + doc.activeElement.getAttribute("data-period") : null;
    var left = {};
    $$(".tc-row", toc).forEach(function (r, i) { left[i] = r.scrollLeft; });
    toc.innerHTML = html;
    $$(".tc-row", toc).forEach(function (r, i) {
      r.scrollLeft = left[i] || 0;
      var on = $('[aria-selected="true"]', r);
      if (on) { var a = on.offsetLeft - r.offsetLeft, b = a + on.offsetWidth; if (a < r.scrollLeft + 52) r.scrollLeft = Math.max(0, a - 56); else if (b > r.scrollLeft + r.clientWidth - 52) r.scrollLeft = b - r.clientWidth + 56; }
    });
    paintMore();
    if (hadFocus) { var f = hadFocus.indexOf("p:") === 0 ? $('[data-period="' + hadFocus.slice(2) + '"]', toc) : $('[data-id="' + hadFocus + '"]', toc); if (f) f.focus(); }
  }
  function paintMore() {
    $$(".tc-wrap", toc).forEach(function (w) {
      var r = $(".tc-row", w), l = r.scrollLeft > 6, rt = r.scrollLeft + r.clientWidth < r.scrollWidth - 6;
      $(".tc-more--l", w).hidden = !l; $(".tc-more--r", w).hidden = !rt;
    });
  }
  function slideRow(btn) {
    var r = $(".tc-row", btn.parentNode), d = Number(btn.getAttribute("data-more")) * Math.max(120, r.clientWidth * 0.7);
    try { r.scrollBy({ left: d, behavior: mqReduce.matches ? "auto" : "smooth" }); } catch (e) { r.scrollLeft += d; }
  }
  function renderNav() {
    var nav = $(".app-nav", view);
    if (!nav) {
      nav = doc.createElement("div"); nav.className = "app-nav";
      nav.innerHTML = '<button type="button" data-act="prev">← 이전</button><span class="nv-no" aria-live="polite"></span><button type="button" data-act="next">다음 →</button>' +
        '<button type="button" data-act="replay">다시 보기</button><button type="button" data-act="full" class="nv-full">발표 보기 끝</button>';
      view.appendChild(nav);
    }
    var i = order.indexOf(cur);
    $(".nv-no", nav).innerHTML = "<b>" + (i + 1) + "</b> / " + order.length;
    $('[data-act="prev"]', nav).disabled = i <= 0;
    $('[data-act="next"]', nav).disabled = i >= order.length - 1;
    $('[data-act="replay"]', nav).disabled = !(DATA.pages[cur].keys || []).length && !(hooks.replay && hooks.replay.length);
  }

  /* ── 올리면 미리 보기 · 누르면 확정하는 목록(role=listbox) ─────────
     items: [{v, label, css, hint, sample}] — css 는 글 꼴(문자열) 또는 함수(줄이 화면에 들어올 때 한 번 불림 → 그때 글꼴을 불러옴) */
  var lbSeq = 0;
  function listbox(host, o) {
    o = o || {};
    var items = o.items || [], value = o.value, active = -1, previewing = false, uid = "lb" + (++lbSeq);
    var el = doc.createElement("div");
    el.className = "lb"; el.setAttribute("role", "listbox"); el.tabIndex = 0;
    if (o.label) el.setAttribute("aria-label", o.label);
    el.setAttribute("data-lb", o.key || o.label || uid);
    el.innerHTML = items.map(function (it, i) {
      var right = it.sample ? '<span class="lb-sample">' + esc(it.sample) + "</span>" : it.hint ? '<small class="lb-hint">' + esc(it.hint) + "</small>" : "";
      return '<div class="lb-opt" role="option" id="' + uid + "-" + i + '" data-i="' + i + '" aria-selected="' + (it.v === value ? "true" : "false") + '"' + (it.hint ? ' title="' + esc(it.hint) + '"' : "") + '><span class="lb-name">' + esc(it.label) + "</span>" + right + "</div>";
    }).join("");
    host.appendChild(el);
    var opts = $$(".lb-opt", el);
    function sel() { for (var i = 0; i < items.length; i++) if (items[i].v === value) return i; return -1; }
    function paint(i) {
      var it = items[i], css = typeof it.css === "function" ? it.css(it) : it.css;
      if (css) $$(".lb-name,.lb-sample", opts[i]).forEach(function (s) { s.style.cssText = css; });
    }
    var lazy = items.some(function (it) { return typeof it.css === "function"; });
    if (lazy && window.IntersectionObserver) {
      var io = new IntersectionObserver(function (es) {
        if (!el.isConnected) { io.disconnect(); return; }
        es.forEach(function (e) { if (e.isIntersecting) { paint(Number(e.target.getAttribute("data-i"))); io.unobserve(e.target); } });
      }, { rootMargin: "60px 0px" });
      opts.forEach(function (x, i) { if (items[i].css) io.observe(x); });
    } else opts.forEach(function (x, i) { paint(i); });
    function setActive(i, pre) {
      if (i < 0 || i >= opts.length) { opts.forEach(function (x) { x.classList.remove("is-active"); }); el.removeAttribute("aria-activedescendant"); active = -1; return; }
      opts.forEach(function (x, j) { x.classList.toggle("is-active", j === i); });
      active = i; el.setAttribute("aria-activedescendant", opts[i].id);
      if (pre) { previewing = true; if (o.onPreview) o.onPreview(items[i].v); }
    }
    function revert() {
      if (previewing) { previewing = false; if (o.onPreview) o.onPreview(null); }
      setActive(doc.activeElement === el ? sel() : -1, false);
    }
    function commit(i) {
      if (i < 0) return;
      previewing = false; value = items[i].v;
      opts.forEach(function (x, j) { x.setAttribute("aria-selected", j === i ? "true" : "false"); });
      if (o.onCommit) o.onCommit(value);
    }
    el.addEventListener("pointerover", function (e) {
      if (e.pointerType === "touch") return;            // 터치 화면은 누름 = 확정(올림이 없음)
      var op = e.target.closest(".lb-opt");
      if (op && el.contains(op)) { var i = Number(op.getAttribute("data-i")); if (i !== active || !previewing) setActive(i, true); }
    });
    el.addEventListener("pointerleave", function (e) { if (e.pointerType !== "touch") revert(); });
    el.addEventListener("click", function (e) { var op = e.target.closest(".lb-opt"); if (op && el.contains(op)) commit(Number(op.getAttribute("data-i"))); });
    el.addEventListener("focus", function () { if (active < 0) setActive(sel(), false); });
    el.addEventListener("focusout", function (e) { if (!el.contains(e.relatedTarget)) revert(); });
    el.addEventListener("keydown", function (e) {
      var k = e.key, n = opts.length, i = active < 0 ? sel() : active;
      if (k === "ArrowDown") i = Math.min(n - 1, i + 1);
      else if (k === "ArrowUp") i = Math.max(0, i < 0 ? 0 : i - 1);
      else if (k === "Home") i = 0;
      else if (k === "End") i = n - 1;
      else if (k === "Enter" || k === " ") { e.preventDefault(); commit(active < 0 ? sel() : active); return; }
      else if (k === "Escape") { if (previewing) { e.preventDefault(); e.stopPropagation(); } revert(); return; }
      else return;
      e.preventDefault();
      setActive(i, true);
      if (opts[i] && opts[i].scrollIntoView) opts[i].scrollIntoView({ block: "nearest" });
    });
    return {
      el: el,
      value: function (v) {
        if (arguments.length) { value = v; opts.forEach(function (x, j) { x.setAttribute("aria-selected", items[j].v === v ? "true" : "false"); }); }
        return value;
      }
    };
  }

  /* ── 오른쪽 값 패널의 부품(마디마다 이것으로 값을 그림) ───────── */
  function vbtn(key, v, now, inner, cls, off) {
    return '<button type="button"' + (cls ? ' class="' + cls + '"' : "") + ' data-set="' + esc(key) + '" data-v="' + esc(v) + '" aria-pressed="' + (v === now ? "true" : "false") + '"' + (off ? " disabled" : "") + ">" + inner + "</button>";
  }
  function valueButtons(o, id) {
    var now = eff(o.key, id), off = blocked(o, id);
    return '<div class="pn-vals">' + o.values.map(function (x) { return vbtn(o.key, x.v, now, esc(x.label), "", off); }).join("") + "</div>" + (off ? '<p class="pn-why">' + esc(o.needs.why) + "</p>" : "");
  }
  function partButtons(o, id) {     // 그 부품이 이 쪽에 없으면 값 대신 까닭을 보인다(눌러도 무대가 달라지지 않는 값을 내놓지 않음)
    return hasPart(o, id) ? valueButtons(o, id) : '<p class="pn-why">' + esc(o.hasWhy || "이 쪽에서는 바뀌는 것이 없음") + "</p>";
  }
  /* 굵기 — 지금 고른 글꼴들이 가진 굵기에서 「보통」과 실제로 달라지는 값만 내놓는다 */
  function weightButtons(o, id) {
    var fs = [];
    ["fHangul", "fLatin", "fDigit", "fTitle", "fSerif"].forEach(function (k) { var f = fontBy[eff(k, id)]; if (f && fs.indexOf(f) < 0) fs.push(f); });
    function sig(wm) { return fs.map(function (f) { return nearest(f.weights, WMAP[wm][400]) + "/" + nearest(f.weights, WMAP[wm][700]); }).join(","); }
    if (!fs.length) return '<p class="pn-why">처음 글꼴은 굵기가 두 단계뿐이라 바꿀 수 없음 — 글꼴 갈래에서 글꼴을 고르면 쓸 수 있음</p>';
    var base = sig("normal"), shown = o.values.filter(function (x) { return x.v === "normal" || sig(x.v) !== base; });
    if (shown.length < 2) return '<p class="pn-why">고른 글꼴에는 다른 굵기가 없음</p>';
    var now = eff(o.key, id);
    if (!shown.some(function (x) { return x.v === now; })) now = "normal";
    return '<div class="pn-vals">' + shown.map(function (x) { return vbtn(o.key, x.v, now, esc(x.label)); }).join("") + "</div>";
  }
  function badge(o, id) {
    return isLocal(o.key, id) ? '<p class="pn-badge"><span>이 쪽만 바꾼 값</span><button type="button" data-reset="' + esc(o.key) + '">전체 값으로 되돌리기</button></p>' : "";
  }
  function field(o, id, body, label, quiet) {     // quiet = 패널 머리와 이름이 같아 이름을 화면에서는 숨김(읽기 이름으로만)
    return '<fieldset class="pn-opt' + (isLocal(o.key, id) ? " is-local" : "") + '"><legend' + (quiet ? ' class="pn-sr"' : "") + ">" + esc(label || o.label) + "</legend>" + badge(o, id) + body + "</fieldset>";
  }
  function chip(color) { return '<i style="background:' + esc(color) + '"></i>'; }
  function paletteBody(id) {
    var now = eff("palette", id);
    return '<div class="pn-pals">' + PAL.palettes.map(function (p) {
      var sw = swatches(colorVars(function (k) { return k === "palette" ? p.v : defaults[k]; }));
      return vbtn("palette", p.v, now, '<span class="pn-sw">' + sw.map(chip).join("") + "</span><b>" + esc(p.label) + "</b><small>" + esc(p.note || "") + "</small>", "pn-pal");
    }).join("") + "</div>";
  }
  function toneBody(id) {
    var now = eff("tone", id);
    return '<div class="pn-vals pn-hues">' + vbtn("tone", "", now, "묶음의 색") + PAL.tones.map(function (t) { return vbtn("tone", t.v, now, chip(t.tone) + esc(t.label)); }).join("") + "</div>";
  }
  function familyBody(f, id) {
    var ho = optBy["fam_" + f.key], so = optBy["sat_" + f.key], now = eff(ho.key, id);
    var body = '<p class="pn-use">' + esc(f.use) + '</p><div class="pn-vals pn-hues">' + vbtn(ho.key, "", now, "묶음의 색") + (PAL.hues[f.key] || []).map(function (h) {
      return vbtn(ho.key, h.v, now, chip("hsl(" + h.h + " " + h.s + "% " + (f.key === "o" ? 62 : 40) + "%)") + esc(h.label));
    }).join("") + "</div>";
    if (so) {
      var sn = eff(so.key, id);
      body += (isLocal(so.key, id) && !isLocal(ho.key, id) ? badge(so, id) : "") + '<p class="pn-use">채도</p><div class="pn-vals pn-sats" role="group" aria-label="' + esc(f.label) + ' 의 채도">' + PAL.sats.map(function (s) { return vbtn(so.key, s.v, sn, esc(s.label)); }).join("") + "</div>";
    }
    return body;
  }
  var SAMPLE = { digit: "0123456789", symbol: "※ · → ① ( ) %" };
  function fontRender(o) {
    return function (box, ctx) {
      var id = ctx.page, now = eff(o.key, id);
      box.innerHTML = '<p class="pn-note">줄에 마우스를 올리면 무대에 바로 입혀 보이고, 누르면 정해짐 · 고른 글꼴은 그 자리에서 인터넷으로 불러오고, 못 불러오면 원래 글꼴로 보임</p>' +
        field(o, id, '<div class="pn-lbhost"></div><p class="pn-fstat" data-fstat="' + esc(o.key) + '"></p>', null, true) +
        '<p class="pn-note">글꼴에 따라 글의 폭이 달라지므로 바꾼 뒤 쪽을 넘겨 줄이 넘치는 곳이 없는지 확인</p>';
      var items = [{ v: "base", label: "처음 글꼴 그대로", hint: "레퍼런스 템플릿의 글꼴 줄" }];
      if (o.cls !== "hangul" && o.cls !== "serif") items.push({ v: "same", label: o.cls === "digit" ? "영문 글꼴과 같게" : o.cls === "title" ? "본문 글꼴과 같게" : "한글 글꼴과 같게" });
      FONTS.fonts.filter(function (f) { return fontFits(f, o.cls); }).forEach(function (f) {
        items.push({ v: f.id, label: f.name, hint: f.rank, sample: SAMPLE[o.cls] || "", css: function () { return rowFace(f, o.cls); } });
      });
      listbox($(".pn-lbhost", box), { label: o.label + " 글꼴", key: o.key, items: items, value: now,
        onPreview: function (v) { preview(o.key, v); }, onCommit: function (v) { setValue(o.key, v, ui.scope); } });
      paintFontStatus();
    };
  }
  function keysRender(keys, kind) {   // 값 단추 묶음으로 그리는 마디(색 묶음 · 쪽별 선택지 등)
    return function (box, ctx) {
      var id = ctx.page, list = keys.map(function (k) { return optBy[k]; }).filter(function (o) { return o && (o.section !== "page" || applies(o, id)); });
      var one = list.length === 1;
      box.innerHTML = list.map(function (o) {
        if (o.type === "palette") return field(o, id, paletteBody(id), null, one);
        if (o.type === "tone") return field(o, id, toneBody(id), null, one);
        if (o.type === "family") { var f = PAL.families.filter(function (x) { return x.key === o.family; })[0]; return f ? field(o, id, familyBody(f, id), f.label, true) : ""; }
        if (o.type === "sat") return "";        // 그 계열 마디 안에 함께 그림
        if (o.key === "fWeight") return field(o, id, weightButtons(o, id), null, one);
        if (o.values) return field(o, id, o.section === "all" ? partButtons(o, id) : valueButtons(o, id), null, one);
        return "";
      }).join("") || '<p class="pn-note">' + esc(kind || "이 쪽에서는 바꿀 것이 없음") + "</p>";
    };
  }

  /* ── 왼쪽 설정 항목 나무 — 마디 등록(모듈은 DeckApp.tree.add) ───── */
  var nodes = {}, nodeSeq = 0;
  function addNode(n) {
    if (!n || typeof n.id !== "string" || !n.id) throw new Error("tree.add: id 가 필요함");
    var m = {};
    Object.keys(n).forEach(function (k) { m[k] = n[k]; });
    m.parent = m.parent || null;
    m.order = typeof m.order === "number" ? m.order : 50;
    m.seq = nodes[m.id] ? nodes[m.id].seq : nodeSeq++;
    nodes[m.id] = m;
    if (started) { renderTree(); if (ui.node === m.id) renderPanel(); }
    return m.id;
  }
  function kids(pid) {
    return Object.keys(nodes).map(function (k) { return nodes[k]; }).filter(function (n) { return n.parent === (pid || null); })
      .sort(function (a, b) { return a.order - b.order || a.seq - b.seq; });
  }
  function shown(n) {
    if (!n.visible || !cur) return true;
    try { return n.visible(cur) !== false; } catch (e) { return true; }
  }
  function visKids(pid) { return kids(pid).filter(shown); }
  function nodeKeys(n) { return typeof n.keys === "function" ? n.keys(cur) || [] : n.keys || []; }
  function nodeLocal(n) {     // 이 쪽만 바꾼 값이 이 마디(또는 그 아래)에 있는지
    if (!cur) return false;
    if (nodeKeys(n).some(function (k) { return isLocal(k, cur); })) return true;
    if (typeof n.local === "function") { try { if (n.local(cur)) return true; } catch (e) { /* 그대로 */ } }
    return visKids(n.id).some(nodeLocal);
  }
  function nodeBadge(n) {
    if (typeof n.badge !== "function" || !cur) return "";
    try { var b = n.badge(cur); return b === undefined || b === null ? "" : String(b); } catch (e) { return ""; }
  }
  function nodePath(n) { var out = []; while (n) { out.unshift(n); n = n.parent && nodes[n.parent]; } return out; }
  function isExp(id) { return Boolean(ui.exp[id]); }
  /* 고를 마디 — 값 그림(render)이 없는 갈래 마디는 그 아래 첫 마디로 */
  function landing(id) {
    var n = nodes[id], guard = 0;
    while (n && !n.render && guard++ < 20) { var k = visKids(n.id); if (!k.length) break; ui.exp[n.id] = true; n = k[0]; }
    return n;
  }
  function selectNode(id, opt) {
    var n = landing(id);
    if (!n) return;
    ui.node = n.id;
    nodePath(n).slice(0, -1).forEach(function (p) { ui.exp[p.id] = true; });
    save(); renderTree(); renderPanel();
    if (!opt || opt.open !== false) {       // 고르면 값 패널이 보이게 — 좁은 화면은 나무 서랍을 닫고 값 서랍을 엶
      if (!sideOpen("panel")) toggleSide("panel", true);
      else if (mqNarrow.matches) { drawer = "panel"; paintSides(); keepStage(); }
    }
    if (opt && opt.focus) { var li = $('[data-node="' + cssId(n.id) + '"]', tree); if (li) li.focus(); }
  }
  function cssId(id) { return String(id).replace(/["\\]/g, ""); }
  function renderTree() {
    if (!started || !cur) return;
    var body = $(".tr-body", treeIn), top = body ? body.scrollTop : 0;
    var focusId = tree.contains(doc.activeElement) && doc.activeElement.getAttribute ? doc.activeElement.getAttribute("data-node") : null;
    var selShown = nodes[ui.node] && nodePath(nodes[ui.node]).every(shown);
    var first = null;
    function items(pid, lv) {
      return visKids(pid).map(function (n) {
        var ch = visKids(n.id), open = ch.length > 0 && isExp(n.id), on = selShown && n.id === ui.node;
        if (!first) first = n.id;
        var bd = nodeBadge(n), dot = nodeLocal(n);
        return '<li role="treeitem" data-node="' + esc(n.id) + '" aria-level="' + lv + '" aria-selected="' + (on ? "true" : "false") + '"' + (ch.length ? ' aria-expanded="' + open + '"' : "") +
          ' tabindex="-1"' + (dot ? ' aria-description="이 쪽만 바꾼 값 있음"' : "") + '><div class="tr-row" style="--lv:' + lv + '">' +
          (ch.length ? '<span class="tr-tw" data-tw aria-hidden="true"></span>' : '<span class="tr-tw tr-tw--leaf" aria-hidden="true"></span>') +
          '<span class="tr-lb">' + esc(n.label) + "</span>" + (bd ? '<span class="tr-bd">' + esc(bd) + "</span>" : "") + (dot ? '<i class="tr-dot" aria-hidden="true"></i>' : "") + "</div>" +
          (open ? '<ul role="group" style="--lv:' + lv + '">' + items(n.id, lv + 1) + "</ul>" : "") + "</li>";
      }).join("");
    }
    var list = items(null, 1);
    treeIn.innerHTML = '<div class="sb-head"><h2 id="tr-h">설정 항목</h2><button type="button" data-act="tree">접기</button></div>' +
      '<div class="tr-body"><ul class="tr-list" role="tree" aria-labelledby="tr-h">' + list + "</ul></div>";
    $(".tr-body", treeIn).scrollTop = top;
    var tabTo = $('[data-node="' + cssId(focusId || (selShown ? ui.node : first) || "") + '"]', treeIn) || $('[role="treeitem"]', treeIn);
    if (tabTo) tabTo.tabIndex = 0;
    if (focusId && tabTo) tabTo.focus();
  }
  function visibleItems() { return $$('[role="treeitem"]', treeIn); }
  function focusItem(li) { if (!li) return; visibleItems().forEach(function (x) { x.tabIndex = -1; }); li.tabIndex = 0; li.focus(); }
  function toggleExp(id, open) { ui.exp[id] = open === undefined ? !isExp(id) : open; save(); renderTree(); var li = $('[data-node="' + cssId(id) + '"]', treeIn); if (li) focusItem(li); }
  treeIn.addEventListener("click", function (e) {
    var li = e.target.closest && e.target.closest('[role="treeitem"]');
    if (!li || !treeIn.contains(li)) return;
    var id = li.getAttribute("data-node"), n = nodes[id];
    if (!n) return;
    if (e.target.closest("[data-tw]") && li.hasAttribute("aria-expanded")) { e.stopPropagation(); toggleExp(id); return; }
    if (!n.render && li.hasAttribute("aria-expanded") && li.getAttribute("aria-expanded") === "true" && ui.node && nodePath(nodes[ui.node] || n).some(function (p) { return p.id === id; })) { toggleExp(id, false); return; }   // 이미 펼쳐 그 안을 보고 있으면 접음
    selectNode(id, { focus: true });
  });
  treeIn.addEventListener("keydown", function (e) {
    var li = e.target.closest && e.target.closest('[role="treeitem"]');
    if (!li) return;
    var all = visibleItems(), i = all.indexOf(li), id = li.getAttribute("data-node"), exp = li.getAttribute("aria-expanded");
    if (e.key === "ArrowDown") focusItem(all[i + 1]);
    else if (e.key === "ArrowUp") focusItem(all[i - 1]);
    else if (e.key === "Home") focusItem(all[0]);
    else if (e.key === "End") focusItem(all[all.length - 1]);
    else if (e.key === "ArrowRight") { if (exp === "false") toggleExp(id, true); else if (exp === "true") focusItem($('[role="treeitem"]', li)); }
    else if (e.key === "ArrowLeft") { if (exp === "true") toggleExp(id, false); else { var up = li.parentNode.closest('[role="treeitem"]'); if (up) focusItem(up); } }
    else if (e.key === "Enter" || e.key === " ") selectNode(id, { focus: true });
    else return;
    e.preventDefault();
  });

  /* 처음 마디들 — 모든 쪽(색 · 글꼴 · 그 밖의 묶음) / 본문 쪽의 틀 / 이 쪽 / 설정 파일 */
  var BUILTIN_KEYS = {};
  function builtin(n) { (typeof n.keys === "object" ? n.keys : []).forEach(function (k) { BUILTIN_KEYS[k] = n.id; }); addNode(n); }
  function buildNodes() {
    builtin({ id: "all", label: "모든 쪽", order: 10 });
    builtin({ id: "all.color", parent: "all", label: "색", order: 10 });
    if (optBy.palette) builtin({ id: "all.color.palette", parent: "all.color", label: "색 묶음", order: 10, keys: ["palette"], render: keysRender(["palette"]),
      badge: function (id) { var p = palBy[eff("palette", id)]; return p ? p.label : ""; } });
    var use = ["accentRole", "bandRole", "depth"].filter(function (k) { return optBy[k]; });
    if (use.length) builtin({ id: "all.color.use", parent: "all.color", label: "색의 쓰임", order: 20, keys: use, render: keysRender(use) });
    builtin({ id: "all.color.own", parent: "all.color", label: "직접 고르기", order: 30 });
    if (optBy.tone) builtin({ id: "all.color.own.tone", parent: "all.color.own", label: "틀 색", order: 10, keys: ["tone"], render: keysRender(["tone"]),
      badge: function (id) { var t = toneBy[eff("tone", id)]; return t ? t.label : ""; } });
    PAL.families.forEach(function (f, i) {
      var ks = ["fam_" + f.key, "sat_" + f.key].filter(function (k) { return optBy[k]; });
      if (ks.length) builtin({ id: "all.color.own." + f.key, parent: "all.color.own", label: f.label, order: 20 + i, keys: ks, render: keysRender(ks),
        badge: function (id) { var h = hueBy[f.key] && hueBy[f.key][eff("fam_" + f.key, id)]; return h ? h.label : ""; } });
    });
    builtin({ id: "all.font", parent: "all", label: "글꼴", order: 20 });
    OPT.options.forEach(function (o, i) {
      if (o.section !== "all" || o.group !== "글꼴") return;
      if (o.type === "font") builtin({ id: "all.font." + o.key, parent: "all.font", label: o.label, order: 10 + i, keys: [o.key], render: fontRender(o),
        badge: function (id) { var v = eff(o.key, id), f = fontBy[v]; return f ? f.name : v === "same" ? "같게" : "처음"; } });
      else builtin({ id: "all.font." + o.key, parent: "all.font", label: o.label, order: 10 + i, keys: [o.key], render: keysRender([o.key]),
        badge: o.values ? function (id) { var v = eff(o.key, id); return (o.values.filter(function (x) { return x.v === v; })[0] || {}).label || ""; } : null });
    });
    var groups = [];
    OPT.options.forEach(function (o) { if (o.section === "all" && o.group && o.group !== "색 묶음" && o.group !== "글꼴" && groups.indexOf(o.group) < 0) groups.push(o.group); });
    groups.forEach(function (g, i) {
      var ks = OPT.options.filter(function (o) { return o.section === "all" && o.group === g; }).map(function (o) { return o.key; });
      builtin({ id: "all.g" + (i + 1), parent: "all", label: g, order: 30 + i * 10, keys: ks, render: keysRender(ks) });
    });
    builtin({ id: "frame", label: "본문 쪽의 틀", order: 20, visible: hasFrame });
    var FRAME = [["numbox", "번호 상자", ["numbox", "fxCount"]], ["topband", "위 띠", ["topband"]], ["tabs", "장 탭", ["tabs", "tabon"]], ["pageno", "쪽 번호", ["pageno"]]];
    var frameKeys = OPT.options.filter(function (o) { return o.section === "frame"; }).map(function (o) { return o.key; });
    FRAME.forEach(function (fr, i) {
      var ks = fr[2].filter(function (k) { return frameKeys.indexOf(k) >= 0; });
      if (ks.length) builtin({ id: "frame." + fr[0], parent: "frame", label: fr[1], order: 10 + i * 10, keys: ks, render: keysRender(ks) });
    });
    frameKeys.forEach(function (k, i) { if (!BUILTIN_KEYS[k]) builtin({ id: "frame." + k, parent: "frame", label: optBy[k].label, order: 60 + i, keys: [k], render: keysRender([k]) }); });
    var pageKeys = OPT.options.filter(function (o) { return o.section === "page"; }).map(function (o) { return o.key; });
    builtin({ id: "page", label: "이 쪽의 꼴", order: 30, keys: pageKeys, badge: function (id) { return DATA.pages[id].kind; },
      render: function (box, ctx) {
        var id = ctx.page, n = localCount(id);
        keysRender(pageKeys, "이 쪽 종류에만 쓰는 꼴은 없음 — 「모든 쪽」 갈래의 값이 이 쪽에도 쓰임")(box, ctx);
        box.insertAdjacentHTML("beforeend", '<p class="pn-local">' + (n ? "이 쪽만 바꾼 값 " + n + '개<button type="button" data-act="clearpage">모두 지우기</button>' : "이 쪽만 바꾼 값 없음") + "</p>");
      } });
    OPT.options.forEach(function (o, i) {       // 어느 마디에도 안 든 선택지가 생기면(선택지 파일이 늘면) 그 묶음 아래 마디로
      if (BUILTIN_KEYS[o.key] || o.type === "sat" && BUILTIN_KEYS["fam_" + o.family]) return;
      builtin({ id: "more." + o.key, parent: o.section === "frame" ? "frame" : o.section === "page" ? null : "all", label: o.label || o.key, order: 80 + i, keys: [o.key], render: keysRender([o.key]) });
    });
    builtin({ id: "file", label: "설정 파일", order: 90, scope: false,
      render: function (box) {
        box.innerHTML = '<p class="pn-note">바꾼 값을 파일로 내려받아 다른 PC 에서 불러올 수 있음</p><div class="pn-vals"><button type="button" data-act="download">설정 내려받기</button><button type="button" data-act="upload">설정 불러오기</button><button type="button" data-act="resetall">처음 값으로</button></div>' +
          '<input type="file" accept=".json,application/json" hidden data-file>' +
          '<p class="pn-note">「처음 값으로」는 자료의 값만 되돌리고 양옆 폭 · 접힘은 그대로 둠 — 폭은 가장자리 손잡이를 두 번 누르면 처음 폭</p>' +
          '<fieldset class="pn-opt"><legend>만드는 화면의 글자 크기</legend><p class="pn-note">머리 줄 · 양옆 · 자막의 글자 — 무대 글은 그대로(무대 글은 머리 줄의 「글자 크게」 「글자 작게」)</p><div class="pn-vals"><button type="button" data-act="ui-smaller"' + (ui.size <= 0 ? " disabled" : "") + '>작게</button><button type="button" data-act="ui-bigger"' + (ui.size >= 3 ? " disabled" : "") + ">크게</button></div></fieldset>";
      } });
  }

  /* ── 오른쪽 값 패널 ───────────────────────────────── */
  var lastMsg = "", lastNode = null;
  function eunNeun(word) {      // 받침이 있으면 「은」, 없으면 「는」 — 끝 글자가 한글이 아니면 「은(는)」
    var c = String(word).trim().slice(-1).charCodeAt(0);
    if (!(c >= 0xAC00 && c <= 0xD7A3)) return "은(는)";
    return (c - 0xAC00) % 28 ? "은" : "는";
  }
  function renderPanel() {
    if (!started || !cur) return;
    var n = nodes[ui.node], keep = $(".pn-body", panelIn), top = keep && lastNode === ui.node ? keep.scrollTop : 0;
    var focusKey = panel.contains(doc.activeElement) ? focusName(doc.activeElement) : null;
    if (focusKey && !/[^|]/.test(focusKey)) focusKey = null;      // 이름 칸이 하나도 없는 요소는 되찾지 않음(다른 칸으로 잘못 가지 않게)
    var path = n ? nodePath(n) : [];
    var sub = path.length > 1 ? path.slice(0, -1).map(function (p) { return esc(p.label); }).join(" › ") : n && n.id === "page" ? esc(DATA.pages[cur].no + " 쪽 · " + titleOf(cur)) : "";   // 「이 쪽의 꼴」은 지금 쪽의 이름을 함께 보임
    var html = '<div class="sb-head pn-head"><h2>' + (sub ? "<small>" + sub + "</small>" : "") + esc(n ? n.label : "바꾸기") + "</h2>" +
      '<button type="button" data-act="panel">접기</button></div>';
    if (!n || n.scope !== false) html += '<div class="pn-scope" role="group" aria-label="바꾸는 범위"><span>바꾸는 범위</span>' +
      '<button type="button" data-scope="global" aria-pressed="' + (ui.scope === "global" ? "true" : "false") + '">전체에 적용</button>' +
      '<button type="button" data-scope="page" aria-pressed="' + (ui.scope === "page" ? "true" : "false") + '">이 쪽만</button></div>';
    html += '<div class="pn-body"></div><p class="pn-msg" role="status">' + esc(lastMsg) + "</p>";
    panelIn.innerHTML = html;
    var box = $(".pn-body", panelIn);
    if (!n) box.innerHTML = '<p class="pn-note">왼쪽 설정 항목에서 바꿀 것을 고름</p>';
    else if (!nodePath(n).every(shown)) box.innerHTML = '<p class="pn-note">「' + esc(n.label) + "」" + eunNeun(n.label) + " 이 쪽에는 없음 — 그 부품이 있는 쪽에서 고름</p>";
    else if (typeof n.render === "function") {
      try { n.render(box, { page: cur, scope: ui.scope, node: n.id, refresh: function () { renderTree(); renderPanel(); } }); }
      catch (e) { box.innerHTML = '<p class="pn-why">이 항목을 그리지 못함</p>'; if (window.console) console.error("tree " + n.id, e); }
    }
    box.scrollTop = top; lastNode = ui.node;
    paintFontStatus(); paintHead();
    if (focusKey) { var el = $$("button,select,summary,input,textarea,[role=listbox],[data-fk],[data-lb]", panelIn).filter(function (b) { return focusName(b) === focusKey; })[0]; if (el) el.focus(); }
  }
  function focusName(el) {      // 패널을 다시 그린 뒤 포커스를 되찾는 이름 — 모듈은 data-fk(또는 앞서 쓰던 data-lb)에 그 칸만의 이름을 줌
    return ["data-set", "data-v", "data-reset", "data-scope", "data-act", "data-sel", "data-lb", "data-fk"].map(function (a) { return el.getAttribute(a) || ""; }).join("|") + (el.tagName === "SUMMARY" ? "|" + el.textContent : "");
  }
  /* 알림 — 값 패널이 펴 있으면 패널 맨 아래 줄에만, 접혀 있거나(서랍 꼴 포함) 하면 무대 아래 알림 줄에(4초 뒤 사라짐) · 같은 글을 두 곳에 함께 보이지 않음 · 발표 보기에서는 띄우지 않음 */
  var toast = doc.createElement("p"), toastTimer = 0;
  toast.className = "app-toast"; toast.setAttribute("role", "status"); toast.setAttribute("aria-live", "polite"); toast.hidden = true;
  app.appendChild(toast);
  function hideToast() { clearTimeout(toastTimer); toast.hidden = true; toast.textContent = ""; }
  function say(msg) {
    lastMsg = String(msg || "");
    var m = $(".pn-msg", panelIn);
    if (m) m.textContent = lastMsg;
    if (!lastMsg || sideOpen("panel") || isFull()) { hideToast(); return; }
    toast.textContent = lastMsg; toast.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(hideToast, 4000);
  }

  /* ── 설정 내려받기 · 불러오기 ─────────────────────────── */
  function exportObj() {
    var o = { version: 1, deck: DATA.title, state: { global: state.global, pages: state.pages } }, m = modsOut();
    if (Object.keys(m).length) o.mods = m;
    return o;
  }
  function download() {
    var body = JSON.stringify(exportObj(), null, 1);
    var name = DATA.title.replace(/\s+/g, "_") + "_바꾸기_설정.json";
    try {
      var url = URL.createObjectURL(new Blob([body], { type: "application/json" })), a = doc.createElement("a");
      a.href = url; a.download = name; doc.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
      say("내려받음 — " + name);
    } catch (e) { say("이 브라우저에서는 내려받지 못함"); }
  }
  function importText(text) {
    var d;
    try { d = JSON.parse(String(text).replace(/^\uFEFF/, "")); } catch (e) { say("불러오지 못함 — 설정 파일의 꼴이 아님"); return false; }
    if (!d || d.version !== 1 || !d.state || typeof d.state !== "object") { say("불러오지 못함 — 이 자료의 설정 파일이 아님"); return false; }
    var c = clean(d.state), mods = d.mods && typeof d.mods === "object" ? d.mods : {}, before = snap();
    state.global = c.global; state.pages = c.pages; pv = null;
    Object.keys(stores).forEach(function (ns) { stores[ns].value = has(mods, ns) ? cleanMod(stores[ns], mods[ns]) : copy(stores[ns].initial); });
    modsRaw = {};
    Object.keys(mods).forEach(function (ns) { if (!stores[ns]) modsRaw[ns] = mods[ns]; });
    var parts = ["전체 값 " + Object.keys(c.global).length + "개", "쪽별 값이 있는 쪽 " + Object.keys(c.pages).length + "개"];
    Object.keys(stores).forEach(function (ns) {      // 모듈 값 — count 를 준 모듈은 그 수, 아니면 처음 값과 다를 때 「바뀐 값 있음」
      var s = stores[ns], n = null, nd = nodes[ns] || nodes["all." + ns];
      if (s.label === ns && nd) s.label = nd.label;     // 이름을 주지 않은 모듈은 같은 id 의 나무 마디 이름으로(info → 정보 항목)
      if (s.count) { try { n = Number(s.count(copy(s.value))); } catch (e) { n = null; } }
      if (n !== null && isFinite(n)) { if (n > 0) parts.push(s.label + " " + n + "개"); }
      else if (JSON.stringify(s.value) !== JSON.stringify(s.initial)) parts.push(s.label + " 바뀐 값 있음");
    });
    var keepN = Object.keys(modsRaw).length;
    if (keepN) parts.push("이번 자료에 없는 모듈의 값 " + keepN + "묶음은 그대로 보관");
    lastMsg = "불러옴 — " + parts.join(" · ") + (d.deck !== DATA.title ? " · 다른 자료의 설정이라 맞는 값만 씀" : "") + (c.dropped ? " · 맞지 않아 뺀 값 " + c.dropped + "개" : "");
    record("설정 불러오기", before);
    changed();
    say(lastMsg);            // 패널이 접혀 있으면 알림 줄에도
    return true;
  }
  function upload(file) {
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) { say("불러오지 못함 — 파일이 너무 큼"); return; }
    var r = new FileReader();
    r.onload = function () { importText(r.result); };
    r.onerror = function () { say("불러오지 못함 — 파일을 읽을 수 없음"); };
    r.readAsText(file, "utf-8");
  }

  /* ── 인쇄: 모든 쪽 · 모두 밝혀진 모습 ───────────────────── */
  function beforePrint() {
    if (printing) return;
    endLeave();
    printing = true; stopKeys();
    if (pv) { pv = null; applyAll(); }
    order.forEach(function (id) {
      runScript(id);
      $$(".kw", stageOf(id)).forEach(function (el) { el.classList.add("is-lit"); el.classList.remove("is-past"); });
      var n = $(".a-numbox span[data-n]", stageOf(id)); if (n) n.textContent = n.getAttribute("data-n");
    });
    emit("beforeprint");
  }
  function afterPrint() { if (!printing) return; printing = false; fit(); emit("afterprint"); }
  function printAll() {
    beforePrint();
    settleFonts(4000).then(function () { window.print(); });
  }

  /* ── 발표 보기(전체 화면) — 머리 줄 · 양옆 · 자막을 숨김. 전체 화면을 못 쓰는 곳에서는 창 안에서 같은 모습으로 ── */
  function setPresent(onOff) {
    if (isFull() === onOff) return;
    app.classList.toggle("is-full", onOff);
    if (pv) { pv = null; live(); }
    if (onOff) wake(); else sleepOff();
    fit(); setTimeout(fit, 250);
    emit("mode", onOff ? "present" : "edit");
  }
  function setFull(onOff) {
    if (onOff) {
      var p = null;
      try { if (root.requestFullscreen) p = root.requestFullscreen(); } catch (e) { p = null; }
      if (p && typeof p.then === "function") p.then(null, function () { setPresent(true); });
      else if (!doc.fullscreenElement) setPresent(true);
    } else {
      try { if (doc.fullscreenElement && doc.exitFullscreen) doc.exitFullscreen(); } catch (e) { /* 그대로 */ }
      setPresent(false);
    }
  }

  /* ── 누름 · 키 ─────────────────────────────────────── */
  function act(name) {
    if (name === "prev") step(-1);
    else if (name === "next") step(1);
    else if (name === "replay") { emit("replay", cur); beginKeys(cur); }
    else if (name === "smaller" || name === "bigger") {      // 머리 줄의 글자 크게 · 작게 = 무대의 글(고른 항목이 있으면 그 항목, 없으면 이 쪽 전체) — 맡을 모듈(DeckApp.sizeTarget)이 없을 때만 만드는 화면의 글자
      var stt = window.DeckApp && window.DeckApp.sizeTarget;
      if (stt && typeof stt.step === "function" && !isFull()) { stt.step(name); return; }
      act(name === "bigger" ? "ui-bigger" : "ui-smaller");
    }
    else if (name === "ui-smaller" || name === "ui-bigger") { ui.size = Math.max(0, Math.min(3, ui.size + (name === "ui-bigger" ? 1 : -1))); save(); applyAll(); fit(); renderPanel(); }
    else if (name === "dark") { ui.dark = !ui.dark; save(); applyAll(); }
    else if (name === "panel" || name === "tree") {
      var box = name === "tree" ? tree : panel, hadFocus = box.contains(doc.activeElement) || head.contains(doc.activeElement);
      toggleSide(name);
      if (hadFocus) {
        var to = sideOpen(name) ? (name === "tree" ? $('[role="treeitem"][tabindex="0"]', tree) || $(".sb-head [data-act]", tree) : $('.sb-head [data-act="panel"]', panel)) : $('.hd-tools [data-act="' + name + '"]', head);
        if (to) to.focus();
      }
    }
    else if (name === "full") setFull(!isFull());
    else if (name === "print") printAll();
    else if (name === "download") download();
    else if (name === "upload") { var f = $("[data-file]", panel); if (f) f.click(); }
    else if (name === "resetall") { resetAll(); say("모든 값을 처음 값으로 되돌림 — Ctrl+Z 로 앞 값으로"); }
    else if (name === "undo") travel("undo");
    else if (name === "redo") travel("redo");
    else if (name === "clearpage") clearPage(cur);
  }
  doc.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button");
    if (!b || b.disabled || b.getAttribute("aria-disabled") === "true" || !app.contains(b) || b.closest(".stage")) return;
    if (b.hasAttribute("data-act")) act(b.getAttribute("data-act"));
    else if (b.hasAttribute("data-hx")) { var hx = headExtra.filter(function (x) { return x.id === b.getAttribute("data-hx"); })[0]; if (hx) { try { hx.onClick(b); } catch (err) { if (window.console) console.error("DeckApp.headButton", err); } } }
    else if (b.hasAttribute("data-more")) slideRow(b);
    else if (b.hasAttribute("data-id")) show(b.getAttribute("data-id"));
    else if (b.hasAttribute("data-period")) { var p = DATA.periods.filter(function (x) { return x.id === b.getAttribute("data-period"); })[0]; if (p && p !== periodOf[cur]) show(p.pages[0], true); }
    else if (b.hasAttribute("data-scope")) { ui.scope = b.getAttribute("data-scope"); pv = null; live(); save(); renderPanel(); }
    else if (b.hasAttribute("data-set")) setValue(b.getAttribute("data-set"), b.getAttribute("data-v"), ui.scope);
    else if (b.hasAttribute("data-reset")) resetValue(b.getAttribute("data-reset"), cur);
  });
  /* 값 단추에 마우스를 올리면 미리 보기 · 단추 밖으로 나가면 되돌림(터치는 누름 = 확정) */
  panel.addEventListener("pointerover", function (e) {
    if (e.pointerType === "touch") return;
    var b = e.target.closest && e.target.closest("button[data-set]");
    if (b && !b.disabled) preview(b.getAttribute("data-set"), b.getAttribute("data-v"));
  });
  panel.addEventListener("pointerout", function (e) {
    if (e.pointerType === "touch") return;
    var from = e.target.closest && e.target.closest("button[data-set]"), to = e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest("button[data-set]");
    if (from && !to && !e.target.closest(".lb")) preview(null);
  });
  panel.addEventListener("pointerleave", function () { if (pv) preview(null); });

  /* 발표 보기 — 무대를 누르면 다음(→ 와 같음 · step 을 거침). 무대 안의 누르는 것 · 넘김 줄 · 끌기(글 고르기)로 끝난 누름은 넘기지 않음
     만드는 화면에서는 무대 누름을 가로채지 않음(고른 항목 모듈의 몫) */
  var downAt = null;
  view.addEventListener("pointerdown", function (e) { downAt = { x: e.clientX, y: e.clientY }; wake(e); }, true);
  view.addEventListener("click", function (e) {
    if (!isFull() || e.button !== 0 || e.defaultPrevented) return;
    var t = e.target;
    if (!t || !t.closest || !t.closest(".pg.is-on .stage-fit") || t.closest(INTERACT)) return;
    if (downAt && Math.abs(e.clientX - downAt.x) + Math.abs(e.clientY - downAt.y) > 6) return;
    var sel = window.getSelection && window.getSelection();
    if (sel && !sel.isCollapsed && String(sel).trim()) return;
    step(1);
  });
  /* 발표 보기의 넘김 줄 — 마우스가 2.5초 멈추면 은은하게 숨음(자리는 그대로) · 마우스를 움직이거나 넘김 줄에 포커스가 가면 다시 보임
     터치(올리기가 없는 기기)는 무대 밖(아래쪽)을 누르면 보임 · 숨은 동안에도 키 넘김은 그대로 */
  var IDLE = 2500, idleTimer = 0;
  function wake(e) {
    if (!isFull()) return;
    if (e && e.type === "pointerdown" && e.pointerType === "touch" && e.target && e.target.closest && e.target.closest(".pg.is-on .stage-fit")) return;   // 터치로 무대를 누름 = 넘김(넘김 줄은 그대로)
    app.classList.remove("is-idle");
    clearTimeout(idleTimer);
    idleTimer = setTimeout(function () {
      var nav = $(".app-nav", view);
      if (isFull() && !(nav && nav.contains(doc.activeElement))) app.classList.add("is-idle");
    }, IDLE);
  }
  function sleepOff() { clearTimeout(idleTimer); app.classList.remove("is-idle"); }
  doc.addEventListener("pointermove", function (e) { if (e.pointerType !== "touch") wake(e); });
  view.addEventListener("focusin", function (e) { if (e.target.closest && e.target.closest(".app-nav")) wake(); });
  panel.addEventListener("change", function (e) {
    var t = e.target;
    if (t.hasAttribute("data-sel")) setValue(t.getAttribute("data-sel"), t.value, ui.scope);
    else if (t.hasAttribute("data-file")) { upload(t.files && t.files[0]); t.value = ""; }
  });
  /* 키 — 나무(↑ ↓ ← → Home End Enter Space) · 목록(↑ ↓ Home End Enter Space Esc) · 폭 손잡이(← → Home End Enter)는 자기 키를 쓰고 preventDefault 함
     그 밖의 키(목록 안의 ← → · PageUp · PageDown 등)는 여기서 쪽 넘김으로 — 글 칸 · 고르는 칸 · 글 고치기 칸 안에서는 가로채지 않음 */
  var INTERACT = 'button,a,input,select,textarea,label,summary,[role="button"],[role="tab"],[role="option"],[role="listbox"],[role="tree"],[role="treeitem"],[role="separator"],[contenteditable="true"]';
  function plainTarget(t) {      // 포커스가 문서 · 무대(누르는 것이 아닌 곳)에 있는지 — Space 로 나아갈지
    if (!t || t === doc.body || t === root || t === doc) return true;
    return Boolean(t.closest && t.closest(".pg") && !t.closest(INTERACT));
  }
  /* Ctrl+Z = 되돌리기 · Ctrl+Y · Ctrl+Shift+Z = 다시 하기(맥은 Cmd · 한글 자판도 되게 e.code 도 봄)
     글 칸(글 종류 input · textarea · 글 편집 중인 요소)에 포커스가 있으면 브라우저의 글자 되돌리기에 맡김 · 발표 보기에서는 받지 않음 */
  var TEXT_INPUT = /^(text|search|url|email|tel|password|number|date|time|datetime-local|month|week)$/;
  function textTarget(t) {
    if (!t || !t.tagName) return false;
    if (t.isContentEditable || (t.closest && t.closest('[contenteditable="true"],[data-pk-edit]'))) return true;
    if (t.tagName === "TEXTAREA") return true;
    if (t.tagName === "INPUT") return TEXT_INPUT.test((t.getAttribute("type") || "text").toLowerCase());
    return false;
  }
  doc.addEventListener("keydown", function (e) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || e.defaultPrevented) return;
    var z = e.code === "KeyZ" || e.key === "z" || e.key === "Z", y = e.code === "KeyY" || e.key === "y" || e.key === "Y";
    if (!z && !y) return;
    if (textTarget(e.target)) return;
    if (isFull()) return;
    e.preventDefault();
    travel(y || e.shiftKey ? "redo" : "undo");
  });
  doc.addEventListener("keydown", function (e) {
    var t = e.target, tag = t && t.tagName;
    if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || (t && t.isContentEditable)) return;
    if (t && t.closest && t.closest(".stage") && (tag === "BUTTON" || tag === "A")) return;
    if (e.key === " " && plainTarget(t)) { step(e.shiftKey ? -1 : 1); e.preventDefault(); }       // Space = 다음 · Shift+Space = 앞(만드는 화면 · 발표 보기 모두)
    else if (e.key === "ArrowRight" || e.key === "PageDown") { step(1); e.preventDefault(); }
    else if (e.key === "ArrowLeft" || e.key === "PageUp") { step(-1); e.preventDefault(); }
    else if (e.key === "Home") { show(order[0]); e.preventDefault(); }
    else if (e.key === "End") { show(order[order.length - 1]); e.preventDefault(); }
    else if (e.key === "Escape" && isFull()) { setFull(false); e.preventDefault(); }
  });
  doc.addEventListener("fullscreenchange", function () { setPresent(Boolean(doc.fullscreenElement)); });
  window.addEventListener("resize", function () { paintSides(); fit(); paintMore(); });
  toc.addEventListener("scroll", paintMore, true);
  window.addEventListener("beforeprint", beforePrint);
  window.addEventListener("afterprint", afterPrint);
  window.addEventListener("hashchange", function () { var id = decodeURIComponent(window.location.hash.slice(1)); if (id && id !== cur) show(id); });
  if (window.ResizeObserver) new ResizeObserver(function () { fit(); }).observe(view);
  if (mqNarrow.addEventListener) mqNarrow.addEventListener("change", function () { drawer = null; paintSides(); fit(); });

  /* ── 창구 ──────────────────────────────────────────── */
  window.DeckApp = {
    show: show, order: order, data: DATA, current: function () { return cur; },
    state: function () { return copy(state); },
    value: eff, set: function (key, v, scope) { setValue(key, v, scope || "global"); }, reset: resetValue,
    exportText: function () { return JSON.stringify(exportObj()); },
    importText: importText, fonts: function () { return copy(fontState); }, settleFonts: settleFonts,
    tree: {
      add: addNode,
      /* select(id, {open:true}) — 넓은 화면에서 접힌 값 패널을 엶 · 서랍 꼴(900 px 아래)은 열지 않고 알림 줄로 알림 · open 을 빼면 패널을 열지 않음 */
      select: function (id, o) {
        if (!nodes[id]) return false;
        var want = Boolean(o && o.open), narrow = mqNarrow.matches;
        paintSides();          // 창 폭이 막 바뀐 때에도 서랍 꼴 · 넓은 꼴을 지금 폭대로 맞춘 뒤 판단
        selectNode(id, { open: want && !narrow });
        if (want && narrow && !sideOpen("panel")) say("값은 위의 「바꾸기」 단추를 누르면 나옴");
        return true;
      },
      current: function () { return ui.node; },
      refresh: function () { renderTree(); renderPanel(); },
      list: function () { return kids(null).length ? Object.keys(nodes).map(function (k) { var n = nodes[k]; return { id: n.id, parent: n.parent, label: n.label, order: n.order, keys: typeof n.keys === "object" ? n.keys.slice() : [] }; }) : []; }
    },
    store: store, on: on,
    mode: function () { return isFull() ? "present" : "edit"; },
    present: function (onOff) { setPresent(Boolean(onOff)); },      // 전체 화면을 청하지 않고 발표 보기만 켜고 끔(창 안에서 같은 모습) — 발표용 파일(E_present)이 발표 보기에 묶어 둘 때 씀
    source: function () { return SRC0; },                           // 처음 모습(머리 노드 · 뼈대 · 쪽 소스 · 스크립트 노드) — 발표용 파일에서는 null
    headButton: headButton,                                         // 머리 줄 2줄의 「PDF 인쇄」 옆에 단추 하나 — {id, label, title, onClick(button)}
    reduced: function () { return mqReduce.matches; },
    stage: function (id) { return stageOf(id || cur); },
    scale: function (id) { var s = sec(id || cur), box = s && $(".stage-fit", s); return box && box.clientWidth ? box.clientWidth / parseFloat(box.getAttribute("data-fit")) : 0; },
    listbox: listbox, say: say,
    sizeTarget: null,           // 머리 줄의 「글자 크게」 「글자 작게」를 맡는 모듈 — { step("bigger" | "smaller") } (고른 항목 모듈이 넣음 · 넣은 뒤 refreshHead)
    refreshHead: function () { paintHead(); },
    preview: function (key, v) { preview(key, v === undefined ? null : v); },
    startKeys: function (id) { if (id && id === cur) startKeys(id, false); },
    history: {
      undo: function () { return travel("undo"); },
      redo: function () { return travel("redo"); },
      can: function () { return { undo: undoS.length > 0, redo: redoS.length > 0 }; },
      hold: hold,
      busy: function () { return replaying; }
    },
    retitle: retitle,
    fontFamily: fontFamilyOf, fontRowCss: function (id, cls) { var f = fontBy[id]; return f ? rowFace(f, cls || (f.for.indexOf("hangul") >= 0 ? "hangul" : "latin")) : ""; }     // keys 이벤트로 미뤄 둔 키워드 차례를 모듈이 시작함(지금 쪽이 아니면 아무것도 하지 않음)
  };

  /* ── 시작 — 모듈 스크립트(이 파일 뒤에 붙음)가 마디 · 저장소 · 이벤트를 등록한 뒤에 그린다 ── */
  readBase();
  load();
  if (ui.panel === null) ui.panel = !mqNarrow.matches && window.innerWidth >= 1440;     // 1440 px 아래는 처음에 값 패널을 접어 무대를 넓게 — 나무에서 항목을 고르면 펴짐
  if (ui.tree === null) ui.tree = !mqNarrow.matches;
  prepStages();
  buildNodes();
  renderHead();
  paintSides();
  function start() {
    if (started) return;
    started = true;
    if (!nodes[ui.node]) ui.node = "page";
    applyAll();
    var first = decodeURIComponent(window.location.hash.slice(1));
    show(order.indexOf(first) >= 0 ? first : order[0]);
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(fit);
  }
  Promise.resolve().then(start);
})();
