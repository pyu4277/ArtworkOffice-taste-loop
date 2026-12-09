/* 발표자료 편집 화면 — 정보 항목 모듈(E_info): 왼쪽 나무의 「정보 항목」 갈래 · 오른쪽 값 패널 · 무대의 표지 항목(data-info)과 위 띠 두 칸(data-slot)
   읽는 것: DeckApp.data.info(app/info.json — 항목 목록 · 처음 값 · 둘 수 있는 자리) · DeckApp.data.logos(src/logo — 들어 있는 CI)
   보관: DeckApp.store("info") = { items: {키: {on, text, as, logo, dark}}, slots: {"band-l": 키, "band-r": 키}, imgs: {id: {uri, name}} }
     처음 값과 다른 것만 담음 · 사람 이름 · 날짜 같은 값은 소스에 없고 브라우저 보관과 내려받은 설정 파일에만 실림
   무대: 켬 / 끔은 상자의 hidden · 안쪽은 조립(build_deck.py 의 info_inner)과 같은 꼴(CI 그림 → 머리 글 → 글) · 값이 빈 항목은 켜도 그리지 않음
     넣은 그림은 <img> 로만 보임(SVG 안의 스크립트가 돌지 않게) · 위 띠가 진한 색 띠일 때(무대의 data-o-topband="tone") 칸에는 어두운 바탕용 CI
   위 띠 칸: 칸 폭에 맞춰 글자를 줄이고(--ei-fs) 그래도 길면 칸 안에서 말줄임 · CI 그림은 info.json 의 logo_scale 배율(--ei-ls)
   따라 쓰는 글: 무대 안 [data-info-copy="키"] 는 그 항목의 지금 글을 한 줄로(줄 나눔은 빈칸) 받음 — 꼴 · CI 와 상관없이 글만 · 항목이 꺼졌거나 글이 비면 조립 때의 글 그대로 */
(function () {
  "use strict";
  var A = window.DeckApp;
  if (!A || !A.data || !A.data.info || !A.store || !A.tree || !A.on) return;
  var doc = document;
  var INFO = A.data.info, LOGOS = A.data.logos || {};
  var ITEMS = (INFO.items || []).filter(function (it) { return it && typeof it.key === "string" && it.key; });
  var BY = {};
  ITEMS.forEach(function (it) { BY[it.key] = it; });
  var SLOTS = ["band-l", "band-r"], SLOT_LABEL = { "band-l": "위 띠 칸", "band-r": "아래 칸" };
  var AS = ["text", "logo", "both"], AS_LABEL = { text: "글", logo: "CI", both: "둘 다" };
  var MAX_TEXT = 120, MAX_LINES = 3, MAX_IMGS = 4, MAX_BYTES = 300 * 1024, MAX_URI = Math.ceil(MAX_BYTES / 3) * 4 + 40;
  var MIME = { svg: "image/svg+xml", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp" };
  var TYPES = ["image/svg+xml", "image/png", "image/jpeg", "image/webp"];
  var URI_RE = /^data:image\/(svg\+xml|png|jpeg|webp);base64,[A-Za-z0-9+\/]+=*$/, ID_RE = /^u[0-9a-z]{4,24}$/;
  var STORE_KEY = "aw-deck:" + A.data.title + ":" + A.data.ver;      // 화면 틀이 브라우저에 보관하는 이름(저장 실패를 알아보는 데만 씀)
  /* CI 그림마다 눈맞춤 배율(info.json 의 logo_scale) — 위 띠 칸의 CI 높이에 곱함(E_theme.css 의 --ei-ls) · 조립이 그린 첫 모습에도 걸리게 꼴로 넣음 */
  (function () {
    var m = INFO.logo_scale || {}, css = Object.keys(m).filter(function (k) { return /^[\w-]+$/.test(k) && typeof m[k] === "number" && m[k] > 0 && m[k] <= 3; })
      .map(function (k) { return '.stage .e-info__logo[data-logo="' + k + '"]{--ei-ls:' + m[k] + "}"; }).join("\n");
    if (css) { var s = doc.createElement("style"); s.setAttribute("data-info-scale", ""); s.textContent = css; doc.head.appendChild(s); }
  })();

  function $$(sel, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(sel)); }
  function has(o, k) { return Boolean(o) && Object.prototype.hasOwnProperty.call(o, k); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function multi(it) { return /\n/.test(it.text || ""); }                 // 처음 글에 줄 나눔이 있는 항목(큰 제목)만 여러 줄
  function onCover(it) { return (it.places || []).indexOf("cover") >= 0; }
  function canSlot(it, s) { return (it.places || []).indexOf(s) >= 0; }
  function autoDark(name) { return name && LOGOS[name + "_w"] ? name + "_w" : name; }
  function defDark(it, light) { return light === it.logo ? it.logo_dark || autoDark(it.logo) : autoDark(light); }
  function tidy(s, it) {
    s = String(s).replace(/\r\n?/g, "\n").replace(/[\u0000-\u0009\u000B-\u001F\u007F]/g, "");
    s = multi(it) ? s.split("\n").slice(0, MAX_LINES).join("\n") : s.replace(/\n/g, " ");
    return s.slice(0, MAX_TEXT).replace(/^[ \t\n]+|[ \t\n]+$/g, "");        // 고정 빈칸(편집에서 맨 앞에 넣은 빈칸)은 남김
  }
  function kb(n) { return Math.max(1, Math.round(n / 1024)) + " KB"; }

  /* ── 보관 — 처음 값과 다른 것만 · 모르는 키와 꼴이 틀린 값은 버림 ── */
  function clean(o) {
    var out = { items: {}, slots: {}, imgs: {} };
    if (!o || typeof o !== "object") return out;
    var imgs = o.imgs && typeof o.imgs === "object" ? o.imgs : {}, n = 0;
    Object.keys(imgs).forEach(function (id) {
      var g = imgs[id];
      if (n >= MAX_IMGS || !ID_RE.test(id) || !g || typeof g.uri !== "string" || g.uri.length > MAX_URI || !URI_RE.test(g.uri)) return;
      out.imgs[id] = { uri: g.uri, name: typeof g.name === "string" && g.name ? g.name.slice(0, 80) : "넣은 그림" };
      n++;
    });
    function known(name) { return typeof name === "string" && (has(LOGOS, name) || has(out.imgs, name)); }
    var items = o.items && typeof o.items === "object" ? o.items : {};
    Object.keys(items).forEach(function (key) {
      var it = BY[key], src = items[key], t = {};
      if (!it || !src || typeof src !== "object") return;
      if (typeof src.on === "boolean" && src.on !== Boolean(it.on) && onCover(it)) t.on = src.on;
      if (typeof src.text === "string") { var s = tidy(src.text, it); if (s !== tidy(it.text || "", it)) t.text = s; }
      if (it.logo) {
        if (AS.indexOf(src.as) >= 0 && src.as !== it.kind) t.as = src.as;
        if (known(src.logo) && src.logo !== it.logo) t.logo = src.logo;
        if (known(src.dark) && src.dark !== defDark(it, t.logo || it.logo)) t.dark = src.dark;
      }
      if (Object.keys(t).length) out.items[key] = t;
    });
    var slots = o.slots && typeof o.slots === "object" ? o.slots : {};
    SLOTS.forEach(function (s) {
      var v = slots[s];
      if (typeof v !== "string" || (v !== "" && !(BY[v] && canSlot(BY[v], s)))) return;
      if (v !== baseSlot(s)) out.slots[s] = v;
    });
    return out;
  }
  function baseSlot(s) { var k = (INFO.slots || {})[s]; return typeof k === "string" && BY[k] && canSlot(BY[k], s) ? k : ""; }
  var st = A.store("info", { initial: { items: {}, slots: {}, imgs: {} }, clean: clean });

  var cache = null;                     // 한 번의 그림 묶음(applyAll)에서 보관 값을 한 번만 꺼냄
  function V() {
    if (!cache) { cache = st.get() || { items: {}, slots: {}, imgs: {} }; Promise.resolve().then(function () { cache = null; }); }
    return cache;
  }
  var draft = {}, flushT = 0, pv = null, pvPage = null;   // draft = 타자 중인 글(곧 보관) · pv = 올린 동안의 미리 보기(보관하지 않음)
  function commit(v) { pv = null; pvPage = null; cache = null; st.set(v); cache = null; }
  function fresh() { cache = null; return st.get(); }

  /* 쓰이는 값 = 처음 값 ← 보관 ← 타자 중인 글 ← 미리 보기 (base 면 처음 값만) */
  function eff(key, base) {
    var it = BY[key], o = base ? {} : (V().items || {})[key] || {};
    var e = { on: Boolean(it.on), text: it.text || "", as: it.logo ? (AS.indexOf(it.kind) >= 0 ? it.kind : "logo") : "text", logo: it.logo || null };
    if (typeof o.on === "boolean") e.on = o.on;
    if (typeof o.text === "string") e.text = o.text;
    if (it.logo && o.as) e.as = o.as;
    if (it.logo && o.logo) e.logo = o.logo;
    e.dark = it.logo ? o.dark || defDark(it, e.logo) : null;
    if (!base) {
      if (has(draft, key)) e.text = draft[key];
      if (pv && pv.key === key) {
        if (pv.f === "logo") { e.logo = pv.v; e.dark = defDark(it, pv.v); }
        else e[pv.f] = pv.v;
      }
    }
    e.text = tidy(e.text, it);
    return e;
  }
  function slotVal(s, base) {
    if (!base && pv && pv.slot === s) return pv.v;
    var sl = base ? {} : V().slots || {};
    return has(sl, s) && (sl[s] === "" || BY[sl[s]]) ? sl[s] : baseSlot(s);
  }
  function logoUri(name, base) {
    if (!name) return null;
    if (has(LOGOS, name)) return LOGOS[name];
    var g = !base && (V().imgs || {})[name];
    return g ? g.uri : null;
  }
  function logoName(name) {
    var g = (V().imgs || {})[name];
    if (g) return g.name;
    for (var i = 0; i < ITEMS.length; i++) {
      var it = ITEMS[i], who = it.text ? tidy(it.text, it) : it.label;
      if (it.logo === name) return who;
      if (it.logo_dark === name) return who + " 어두운 바탕용";
    }
    return name;
  }
  /* 무대에 그릴 모습 — dark 는 어두운 띠의 칸 */
  function look(key, dark, base) {
    var it = BY[key], e = eff(key, base), as = it.logo ? e.as : "text";
    var name = it.logo ? (dark ? e.dark : e.logo) : null, uri = logoUri(name, base);
    if (it.logo && !uri) { name = dark ? defDark(it, it.logo) : it.logo; uri = logoUri(name, true); }
    var show = as === "text" ? Boolean(e.text) : as === "logo" ? Boolean(uri) : Boolean(uri || e.text);
    return { it: it, e: e, as: as, name: name, uri: uri, text: e.text, show: show };
  }
  function slotsOf(key) { return SLOTS.filter(function (s) { return slotVal(s) === key; }); }

  /* ── 무대에 입힘 — 바뀐 상자만 다시 그림(처음 모습은 조립이 그려 둔 것을 그대로 씀) ── */
  function sigOf(key, oneLine, dark, cover, base) {
    if (!key || !BY[key]) return { sig: "-", L: null, hide: true };
    var L = look(key, dark, base), hide = !L.show || (cover && !L.e.on);
    return { sig: [key, hide ? 1 : 0, L.as, L.name || "", L.text, oneLine ? 1 : 0].join("\u0001"), L: L, hide: hide };
  }
  function fill(el, key, oneLine, dark, cover) {
    var now = sigOf(key, oneLine, dark, cover, false);
    if (el.__infoSig === undefined) {
      var bk = cover ? key : baseSlot(el.getAttribute("data-slot"));
      el.__infoSig = sigOf(bk, oneLine, dark, cover, true).sig;       // 조립이 처음 값으로 그려 둔 모습
    }
    if (el.__infoSig === now.sig) return;
    el.__infoSig = now.sig;
    el.textContent = "";
    if (!now.L) {
      if (!cover) { el.setAttribute("data-info", ""); el.removeAttribute("data-info-as"); }
      el.hidden = true;
      return;
    }
    var L = now.L, it = L.it;
    if (it.logo && L.uri) {
      var img = doc.createElement("img");
      img.className = "e-info__logo" + (has(LOGOS, L.name) ? "" : " e-info__logo--own");
      img.setAttribute("data-logo", L.name);
      img.alt = L.text || it.label;
      img.src = L.uri;
      el.appendChild(img);
    }
    if (it.tag) { var k = doc.createElement("span"); k.className = "e-info__k a-chip"; k.textContent = it.tag; el.appendChild(k); }
    var t = doc.createElement("span");
    t.className = "e-info__text";
    if (L.text) L.text.split("\n").forEach(function (line, i) {
      if (i) t.appendChild(oneLine ? doc.createTextNode(" ") : doc.createElement("br"));
      t.appendChild(doc.createTextNode(line));
    });
    el.appendChild(t);
    if (!cover) el.setAttribute("data-info", key);
    el.setAttribute("data-info-as", L.as);
    el.hidden = now.hide;
  }
  /* 고른 항목 모듈이 그 자리에서 글을 고치는 중인 상자(안에 [data-pk-edit])는 건드리지 않음 — 끝난 뒤 다음 칠할 때 맞춰짐 */
  function editing(el) { return el.hasAttribute("data-pk-edit") || Boolean(el.querySelector("[data-pk-edit]")); }
  function paint(id) {
    var stg = A.stage(id);
    if (!stg) return;
    var dark = stg.getAttribute("data-o-topband") === "tone";
    $$("[data-info]:not([data-slot])", stg).forEach(function (el) {
      var key = el.getAttribute("data-info");
      if (BY[key] && !editing(el)) fill(el, key, false, false, true);
    });
    $$("[data-slot]", stg).forEach(function (el) {
      var s = el.getAttribute("data-slot");
      if (SLOTS.indexOf(s) >= 0 && !editing(el)) { fill(el, slotVal(s), true, dark && s !== "band-r", false); fitSlot(el, stg); }
    });
    $$("[data-info-copy]", stg).forEach(function (el) {
      var key = el.getAttribute("data-info-copy"), it = BY[key];
      if (!it || editing(el)) return;
      if (el.__infoOrig === undefined) el.__infoOrig = el.textContent;      // 조립 때의 글(처음 한 번만 잡음)
      var t = eff(key).text.replace(/\n/g, " ");
      var want = t || el.__infoOrig;                                         // 켬 / 끔과 상관없이 지금 글 · 비었을 때만 조립 때의 글
      if (el.textContent !== want) el.textContent = want;                   // 같으면 손대지 않음(처음 값이면 조립 그대로)
    });
    if (id === A.current()) notes();
  }
  /* ── 위 띠 칸을 넘지 않게 — 칸 폭에 맞춰 글자를 줄임(--ei-fs) · 그래도 길면 CSS 가 칸 안에서 말줄임 ──
     보이지 않는 쪽은 크기가 0 이라, 그 쪽 무대의 꼴을 옮긴 잠깐 쓰는 무대(화면 밖 · 보이지 않음)에 칸 사본을 넣어 잼
     CI 그림의 폭은 그림의 가로세로 비율로 셈(사본의 그림은 아직 안 그려졌을 수 있음) · 같은 모습이면 잰 값을 다시 씀 */
  var fitMemo = {}, ratio = {}, measHost = null, refitT = 0;
  var PRINT_ZOOM = 2 / 3;                         // 인쇄 꼴의 무대 배율(css/E_core.css 의 @media print — .stage-fit > .stage{zoom:0.666667})
  function refitSoon() {
    clearTimeout(refitT);
    refitT = setTimeout(function () {
      fitMemo = {};
      A.order.forEach(function (id) { var s = A.stage(id); if (s) $$("[data-slot]", s).forEach(function (el) { fitSlot(el, s); }); });
      if (A.current()) notes();
    }, 60);
  }
  if (doc.fonts && doc.fonts.addEventListener) doc.fonts.addEventListener("loadingdone", refitSoon);
  function ratioOf(img) {
    var k = (img.getAttribute("data-logo") || "") + ":" + img.src.length;
    if (has(ratio, k)) return ratio[k];
    ratio[k] = null;
    var im = new Image();
    im.onload = function () { ratio[k] = im.naturalWidth && im.naturalHeight ? im.naturalWidth / im.naturalHeight : 0; refitSoon(); };
    im.onerror = function () { ratio[k] = 0; };
    im.src = img.src;
    return null;
  }
  function measure(el, stg) {
    if (!measHost) { measHost = doc.createElement("div"); measHost.setAttribute("aria-hidden", "true"); }
    var h = measHost;
    Array.prototype.slice.call(h.attributes).forEach(function (a) { if (a.name !== "aria-hidden") h.removeAttribute(a.name); });
    Array.prototype.slice.call(stg.attributes).forEach(function (a) { if (/^data-o-/.test(a.name)) h.setAttribute(a.name, a.value); });
    h.className = stg.className;
    h.setAttribute("style", (stg.getAttribute("style") || "") + ";position:fixed;left:-40000px;top:0;visibility:hidden;pointer-events:none;transform:none;contain:layout style");
    var c = el.cloneNode(true);
    c.style.removeProperty("--ei-fs");             // 처음 글자 크기에서 시작
    var t = c.querySelector(".e-info__text");
    if (t) { t.style.flex = "none"; t.style.overflow = "visible"; }
    h.appendChild(c);
    doc.body.appendChild(h);
    var sure = true;
    /* 글자 배율 f · 무대 배율 z 에서 칸 안에 드는지 — 인쇄 꼴은 무대를 zoom 으로 줄여(E_core.css) 글 폭 · 칩 폭이 화면과 조금 달라 둘 다 잼 */
    function at(f, z) {
      c.style.setProperty("--ei-fs", String(f));
      h.style.zoom = String(z);
      var q = h.getBoundingClientRect().width / (h.offsetWidth || 1) || 1;      // 화면 px ÷ 무대 px
      var cs = getComputedStyle(c), avail = c.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      var kids = Array.prototype.slice.call(c.children).filter(function (k) { return getComputedStyle(k).display !== "none"; });
      var need = (parseFloat(cs.columnGap) || 0) * Math.max(0, kids.length - 1), tw = 0;
      kids.forEach(function (k) {
        var w = k.getBoundingClientRect().width / q;
        if (k.tagName === "IMG") {
          var r = ratioOf(k);
          if (r) w = parseFloat(getComputedStyle(k).height) * r;
          else if (r === null) sure = false;
        }
        need += w;
        if (k.tagName !== "IMG") tw += w;          // 글과 머리 글 칩은 함께 줄어듦(CI 그림은 그대로)
      });
      avail -= Math.max(3, avail * 0.01);         // 반올림 여유
      return { need: need, tw: tw, avail: avail, ok: need <= avail + 0.5 };
    }
    var base = t ? parseFloat(getComputedStyle(t).fontSize) : 0, floor = base > 0 ? Math.max(0.7, 14 / base) : 1;
    var out = { f: 1, over: false, sure: true };
    var a = at(1, 1), b = at(1, PRINT_ZOOM);
    if (!(a.ok && b.ok)) {
      if (!(a.tw > 0 && b.tw > 0)) out.over = true;
      else {
        var f = Math.min((a.avail - (a.need - a.tw)) / a.tw, (b.avail - (b.need - b.tw)) / b.tw);
        f = Math.max(floor, Math.min(1, Math.floor(f * 100) / 100));
        for (var n = 0; n < 12; n++) {               // 줄인 뒤 다시 재어 두 꼴 모두 들어갈 때까지 조금씩 더 줄임
          if (at(f, 1).ok && at(f, PRINT_ZOOM).ok) break;
          if (f <= floor) { out.over = true; break; }
          f = Math.max(floor, Math.round((f - 0.02) * 100) / 100);
        }
        out.f = f;
      }
    }
    out.sure = sure;
    h.style.zoom = "";
    h.removeChild(c);
    h.remove();                                   // 다른 모듈이 .stage 를 셀 때 섞이지 않게 바로 뺌
    return out;
  }
  function fitSlot(el, stg) {
    if (el.hidden || !el.getAttribute("data-info")) { el.style.removeProperty("--ei-fs"); el.__fit = null; return; }
    var key = [el.__infoSig, stg.className, stg.getAttribute("style") || "", Array.prototype.slice.call(stg.attributes).filter(function (a) { return /^data-o-/.test(a.name); }).map(function (a) { return a.name + "=" + a.value; }).join(","),
      (el.getAttribute("style") || "").replace(/--ei-fs:[^;]*;?/, "")].join("\u0002");
    var r = fitMemo[key];
    if (!r) { r = measure(el, stg); if (r.sure) fitMemo[key] = r; }
    if (r.f < 1) el.style.setProperty("--ei-fs", String(r.f)); else el.style.removeProperty("--ei-fs");
    el.__fit = r;
  }
  /* 칸 목록의 줄마다 — 그 항목을 넣으면 칸보다 긴지(줄임 · 말줄임) */
  function slotFitOf(s, key) {
    var id = bandPage(), stg = id && A.stage(id), tpl = stg && stg.querySelector('[data-slot="' + s + '"]');
    if (!tpl || !key) return null;
    var c = tpl.cloneNode(false);
    c.style.removeProperty("--ei-fs");
    c.__infoSig = "";                            // 늘 새로 그리게
    fill(c, key, true, stg.getAttribute("data-o-topband") === "tone", false);
    return c.hidden ? null : measure(c, stg);
  }
  function setPv(p) {
    var id = A.current();
    if (pvPage && pvPage !== id) { var old = pvPage; pv = null; paint(old); }
    pv = p; pvPage = id;
    if (id) paint(id);
  }
  function clearPv() {
    if (!pv) return;
    var id = pvPage;
    pv = null; pvPage = null;
    if (id) paint(id);
  }
  function flush() {
    clearTimeout(flushT); flushT = 0;
    var keys = Object.keys(draft);
    if (!keys.length) return;
    var d = draft;
    draft = {};
    putText(d);
  }
  /* 글 보관 — 패널 글 칸 · DeckApp.info.setText 가 같은 길을 씀
     묶음 이름(group: "info:키")을 함께 넘겨 이어 쓴 글이 되돌리기의 한 단계가 되게 함(둘째 인자를 모르는 화면 틀에서는 무시됨) */
  function putText(d) {
    var keys = Object.keys(d);
    if (!keys.length) return;
    pv = null; pvPage = null; cache = null;
    st.patch(function (v) { keys.forEach(function (k) { var o = v.items[k] || (v.items[k] = {}); o.text = d[k]; }); }, { group: "info:" + keys[0] });
    cache = null;
  }
  /* 되돌림 · 다시 함(화면 틀의 history 이벤트) 뒤 · 설정 불러오기 뒤와 같게 — 잠깐 값(타자 중 글 · 미리 보기)을 버리고 보관 값으로 무대 · 나무 · 패널을 다시 그림 */
  function fromStore() {
    cache = null; draft = {}; pv = null; pvPage = null; clearTimeout(flushT); flushT = 0;
    A.order.forEach(paint);
    if (A.current()) A.tree.refresh();
  }
  /* 보관(store.set)은 왼쪽 나무를 다시 그린다 — 누르는 도중(누름과 뗌 사이)에 나무가 바뀌면 그 누름이 사라지므로, 누르는 중이면 뗀 뒤에 보관 */
  var ptrDown = false, flushWant = false;
  function soonFlush() { if (ptrDown) { flushWant = true; return; } flush(); }
  doc.addEventListener("pointerdown", function () { ptrDown = true; }, true);
  function ptrEnd() { setTimeout(function () { ptrDown = false; if (flushWant) { flushWant = false; flush(); } }, 0); }
  doc.addEventListener("pointerup", ptrEnd, true);
  doc.addEventListener("pointercancel", ptrEnd, true);
  A.on("apply", paint);
  A.on("show", function () { clearPv(); flush(); });
  A.on("reset", function () { cache = null; draft = {}; pv = null; pvPage = null; clearTimeout(flushT); });
  A.on("beforeprint", function () { flush(); clearPv(); A.order.forEach(paint); });
  A.on("history", fromStore);                     // 화면 틀이 이 이벤트를 아직 내지 않는 조립에서는 불리지 않을 뿐
  window.addEventListener("pagehide", flush);

  /* 저장이 실제로 되었는지 — 화면 틀은 저장 실패를 조용히 넘기므로 넣은 그림 뒤에 브라우저 보관을 다시 읽어 봄 */
  function checkSaved(id) {
    var raw;
    try { raw = window.localStorage.getItem(STORE_KEY); } catch (e) { raw = null; }
    if (raw === null) { A.say("이 브라우저에서는 값을 보관하지 못함 — 「설정 파일」에서 내려받아 보관"); return false; }
    if (id && raw.indexOf('"' + id + '"') < 0) { A.say("브라우저 저장 공간이 모자라 이번 값을 보관하지 못함 — 「설정 파일」에서 내려받아 보관하거나 넣은 그림을 지움"); return false; }
    return true;
  }

  /* ── 값 패널 ─────────────────────────────────────── */
  var lastBox = null;
  function nodeOf(key) { return (onCover(BY[key]) ? "info.cover." : "info.band.only.") + key; }
  function coverPage() { return firstPage(function (s) { return s.querySelector("[data-info]:not([data-slot])"); }); }
  function bandPage() { return firstPage(function (s) { return s.querySelector("[data-slot]"); }); }
  function firstPage(test) {
    var o = A.order, i0 = Math.max(0, o.indexOf(A.current()));
    for (var j = 0; j < o.length; j++) { var id = o[(i0 + j) % o.length], s = A.stage(id); if (s && test(s)) return id; }
    return null;
  }
  function btn(ia, iv, label, pressed, opt) {
    opt = opt || {};
    return '<button type="button" data-ia="' + ia + '"' + (iv !== undefined ? ' data-iv="' + esc(iv) + '"' : "") + ' data-lb="i:' + esc(ia + ":" + (iv === undefined ? "" : iv)) + '"' +
      (opt.pv ? " data-ipv" : "") + (pressed !== undefined && pressed !== null ? ' aria-pressed="' + (pressed ? "true" : "false") + '"' : "") + (opt.off ? " disabled" : "") + ">" + esc(label) + "</button>";
  }
  function note(kind, cls) { return '<p class="' + (cls || "pn-why") + '" data-inote="' + kind + '" role="status" hidden></p>'; }

  function drawItem(box, key) {
    var it = BY[key], e = eff(key), cover = onCover(it), inS = slotsOf(key), o = (V().items || {})[key];
    var where = cover ? "표지에 보이는 항목" : "위 띠 칸에 넣으면 보임";
    var inLabel = "위 띠 " + inS.map(function (s) { return SLOT_LABEL[s]; }).join(" · ");
    if (inS.length) where += cover ? " · " + inLabel + "에도 들어 있어 함께 바뀜" : " · 지금 " + inLabel + "에 들어 있음";
    else if (!cover) where += " · 지금은 어느 칸에도 넣지 않음";
    var h = '<p class="pn-note">' + esc(where) + "</p>";
    var cp = coverPage();
    if (cover && cp && A.current() !== cp) h += '<div class="pn-vals ei-go">' + btn("go", "cover", "표지 보기") + "</div>";
    if (cover) h += '<fieldset class="pn-opt"><legend>표지에 보이기</legend><div class="pn-vals">' + btn("on", "1", "켬", e.on, { pv: true }) + btn("on", "0", "끔", !e.on, { pv: true }) + "</div></fieldset>";
    var tid = "ei-t-" + key, ph = it.label + " 작성";
    h += '<fieldset class="pn-opt"><legend><label for="' + tid + '">글</label></legend>' +
      (multi(it) ? '<textarea class="ei-text" id="' + tid + '" data-ik="text" rows="3" maxlength="' + MAX_TEXT + '" placeholder="' + esc(ph) + '">' + esc(e.text) + "</textarea>" +
        '<p class="pn-use ei-hint">Enter 로 줄을 나눔' + ((it.places || []).some(function (p) { return p !== "cover"; }) ? " · 위 띠에서는 한 줄로 보임" : "") + "</p>"
        : '<input class="ei-text" id="' + tid + '" data-ik="text" type="text" maxlength="' + MAX_TEXT + '" autocomplete="off" placeholder="' + esc(ph) + '" value="' + esc(e.text) + '">') +
      note("empty") + note("over") + "</fieldset>";
    if (it.logo) {
      h += '<fieldset class="pn-opt"><legend>보이는 꼴</legend><div class="pn-vals">' + AS.map(function (a) { return btn("as", a, AS_LABEL[a], e.as === a, { pv: true }); }).join("") + "</div></fieldset>";
      h += '<fieldset class="pn-opt ei-cis"><legend>CI</legend>' +
        '<p class="pn-use">밝은 바탕용</p><div data-ilb="logo"></div><div class="pn-vals">' + btn("pick", "logo", "그림 파일 넣기") + "</div>" +
        '<p class="pn-use">어두운 바탕용 — 위 띠가 진한 색 띠일 때 위 띠 칸에 씀</p><div data-ilb="dark"></div><div class="pn-vals">' + btn("pick", "dark", "그림 파일 넣기") + "</div>" +
        '<input type="file" hidden data-ifile accept=".svg,.png,.jpg,.jpeg,.webp,image/svg+xml,image/png,image/jpeg,image/webp">' +
        '<p class="pn-note">svg · png · jpg · webp 그림 · 한 장 ' + kb(MAX_BYTES) + " 까지 · " + MAX_IMGS + "장까지 · 넣은 그림은 이 브라우저와 내려받은 설정 파일에만 보관</p></fieldset>";
      var imgs = V().imgs || {}, ids = Object.keys(imgs);
      if (ids.length) h += '<fieldset class="pn-opt"><legend>넣은 그림</legend><div class="ei-imgs">' + ids.map(function (id) {
        return '<div class="ei-img"><img class="ei-th" alt="" src="' + esc(imgs[id].uri) + '"><span title="' + esc(imgs[id].name) + '">' + esc(imgs[id].name) + " · " + kb(imgs[id].uri.length * 3 / 4) + "</span>" + btn("del", id, "지우기") + "</div>";
      }).join("") + "</div></fieldset>";
    }
    h += '<div class="pn-vals ei-reset">' + btn("reset", key, "처음 값으로", null, { off: !o && !has(draft, key) }) + "</div>";
    box.innerHTML = h;
    if (it.logo) {
      ciList(box.querySelector('[data-ilb="logo"]'), key, "logo", e.logo);
      ciList(box.querySelector('[data-ilb="dark"]'), key, "dark", e.dark);
    }
  }
  function ciList(host, key, f, now) {
    if (!host) return;
    var imgs = V().imgs || {}, names = Object.keys(LOGOS).filter(function (n) {
      return f === "dark" || !(/_w$/.test(n) && has(LOGOS, n.slice(0, -2)));      // 밝은 바탕용 목록에는 어두운 바탕용 짝을 넣지 않음
    }).concat(Object.keys(imgs));
    if (now && names.indexOf(now) < 0) names.unshift(now);
    var items = names.map(function (n) { return { v: n, label: has(imgs, n) ? "넣은 그림 · " + logoName(n) : logoName(n) }; });
    var lb = A.listbox(host, { label: (f === "dark" ? "어두운 바탕용" : "밝은 바탕용") + " CI", key: "i:ci:" + f, items: items, value: now,
      onPreview: function (v) { if (v === null) clearPv(); else setPv({ key: key, f: f, v: v }); },
      onCommit: function (v) { change(key, f === "logo" ? { logo: v } : { dark: v }); } });
    $$(".lb-opt", lb.el).forEach(function (row, i) {
      var uri = logoUri(names[i]);
      if (!uri) return;
      var th = doc.createElement("img");
      th.className = "ei-th" + (f === "dark" ? " ei-th--dark" : "");
      th.alt = ""; th.src = uri;
      row.insertBefore(th, row.firstChild);
    });
  }
  function summary(key) {
    var L = look(key, false);
    if (L.as === "logo") return "CI";
    if (L.as === "both") return L.text ? "CI와 글" : "CI";
    return L.text ? (L.text.length > 16 ? L.text.replace(/\n/g, " ").slice(0, 15) + "…" : L.text.replace(/\n/g, " ")) : "글 없음";
  }
  function drawSlot(box, s) {
    var now = slotVal(s), stg = A.stage(), here = Boolean(stg && stg.querySelector("[data-slot]"));
    var h = '<p class="pn-note">본문 쪽의 ' + (s === "band-l" ? "위 띠 오른쪽 끝 칸" : "쪽 아래 오른쪽 칸") + " · 모든 본문 쪽에 함께 보임</p>";
    if (!here && bandPage()) h += '<p class="pn-why">이 쪽에는 위 띠가 없음</p><div class="pn-vals ei-go">' + btn("go", "band", "본문 쪽 보기") + "</div>";
    h += '<fieldset class="pn-opt"><legend>넣을 항목</legend><div data-ilb="slot"></div>' + note("slot") + note("over") + "</fieldset>";
    h += '<div class="pn-vals ei-reset">' + btn("edit", now, "고른 항목 고치기", null, { off: !now }) + btn("sreset", s, "처음 값으로", null, { off: !has(V().slots || {}, s) }) + "</div>";
    box.innerHTML = h;
    var items = [{ v: "", label: "비움", hint: "칸을 비워 둠" }].concat(ITEMS.filter(function (it) { return canSlot(it, s); }).map(function (it) {
      var r = slotFitOf(s, it.key);                // 그 항목을 넣으면 칸보다 긴지
      return { v: it.key, label: it.label, hint: r && r.over ? "칸보다 긺 · " + summary(it.key) : summary(it.key) };
    }));
    A.listbox(box.querySelector('[data-ilb="slot"]'), { label: "위 띠 " + SLOT_LABEL[s] + "에 넣을 항목", key: "i:slot:" + s, items: items, value: now,
      onPreview: function (v) { if (v === null) clearPv(); else setPv({ slot: s, v: v }); },
      onCommit: function (v) { var o = fresh(); o.slots[s] = v; commit(o); redraw(); } });
  }
  function draw(box, kind, ref) {
    var a = doc.activeElement, inBox = a && a !== doc.body && box.contains(a);
    var fk = inBox ? a.getAttribute("data-lb") || (a.getAttribute("data-ik") ? "ik:" + a.getAttribute("data-ik") : "") : "";
    var s0 = inBox && fk.indexOf("ik:") === 0 ? a.selectionStart : null, s1 = inBox && fk.indexOf("ik:") === 0 ? a.selectionEnd : null;
    clearPv();                     // 패널을 다시 그리면 올려 두었던 목록 줄이 사라지므로 미리 보기도 끝냄
    box.__ikind = kind; box.__iref = ref; lastBox = box;
    bind(box);
    if (kind === "item") drawItem(box, ref); else drawSlot(box, ref);
    if (fk) {
      var t = fk.indexOf("ik:") === 0 ? box.querySelector('[data-ik="' + fk.slice(3) + '"]') : box.querySelector('[data-lb="' + fk.replace(/["\\]/g, "") + '"]');
      if (t && !t.disabled) { t.focus(); if (s0 !== null && t.setSelectionRange) { try { t.setSelectionRange(s0, s1); } catch (e) { /* 그대로 */ } } }
    }
    notes();
  }
  function redraw() { if (lastBox && lastBox.isConnected) draw(lastBox, lastBox.__ikind, lastBox.__iref); }

  /* 패널의 알림 줄(빈 값 · 넘침) — 타자할 때마다 글 칸은 그대로 두고 이 줄만 바꿈 */
  /* 넘침 — 한 줄 항목은 가로만 잼(글 한 줄이 상자 높이보다 조금 큰 것은 잘림이 아님) · 여러 줄 항목(큰 제목)은 세로도 잼 */
  function over(el, tall, frame) {
    if (!el || el.hidden || !el.getClientRects().length) return 0;
    var k = A.scale();
    if (!k) return 0;
    var br = (frame || el).getBoundingClientRect(), rg = doc.createRange();
    rg.selectNodeContents(el);
    var tr = rg.getBoundingClientRect();
    if (!tr.width && !tr.height) return 0;
    var d = Math.max(tr.right - br.right, br.left - tr.left);
    if (tall) d = Math.max(d, tr.bottom - br.bottom, br.top - tr.top);
    return d / k;
  }
  function putNote(box, kind, msg) { var p = box.querySelector('[data-inote="' + kind + '"]'); if (p) { p.textContent = msg || ""; p.hidden = !msg; } }
  function notes() {
    var box = lastBox;
    if (!box || !box.isConnected) return;
    var key = box.__ikind === "item" ? box.__iref : slotVal(box.__iref), stg = A.stage();
    if (box.__ikind === "item") {
      var it = BY[key], L = look(key, false), e = L.e, where = [];
      if (onCover(it) && e.on && !L.show) where.push("표지");
      if (slotsOf(key).length && !L.show) where.push("위 띠");
      putNote(box, "empty", where.length ? (L.as === "logo" ? "CI 를 고르면 " : "글을 작성하면 ") + where.join("와 ") + "에 보임" : "");
    } else {
      putNote(box, "slot", key && !look(key, false).show ? "고른 항목에 보일 글이 없어 칸이 비어 보임 — 「고른 항목 고치기」에서 작성" : "");
    }
    var worst = 0, cut = false, shrunk = false;
    if (key) $$('.stage [data-slot][data-info="' + key + '"]').forEach(function (el) {     // 위 띠 칸 — 모든 쪽에서 잰 값(보이지 않는 쪽도)
      if (box.__ikind === "slot" && el.getAttribute("data-slot") !== box.__iref) return;
      if (el.__fit) { cut = cut || el.__fit.over; shrunk = shrunk || el.__fit.f < 1; }
    });
    if (stg && key && box.__ikind === "item") {
      $$('[data-info="' + key + '"]:not([data-slot])', stg).forEach(function (el) { worst = Math.max(worst, over(el, multi(BY[key]))); });
      $$('[data-info-copy="' + key + '"]', stg).forEach(function (el) { worst = Math.max(worst, over(el, true, el.closest(".abs"))); });   // 따라 쓰는 글은 그 글이 든 상자를 넘는지
    }
    var m = "";
    if (box.__ikind === "item") m = worst > 3 ? "글이 자리보다 길어 넘침 — 짧게 줄임" + (multi(BY[key]) ? " 또는 줄을 나눔" : "") : cut ? "위 띠 칸보다 길어 끝이 말줄임으로 잘림 — 짧게 줄임" : shrunk ? "위 띠 칸에 맞춰 글자를 줄여 보임" : "";
    else m = cut ? "칸보다 길어 끝이 말줄임으로 잘림 — 고른 항목의 글을 짧게 줄임" : shrunk ? "칸에 맞춰 글자를 줄여 보임" : "";
    putNote(box, "over", m);
  }

  /* ── 누름 · 타자 · 올림 ─────────────────────────────── */
  function change(key, patch) {
    flush();
    var v = fresh(), o = v.items[key] || (v.items[key] = {});
    Object.keys(patch).forEach(function (k) { o[k] = patch[k]; });
    if (has(patch, "logo")) delete o.dark;           // 밝은 바탕용을 고르면 어두운 바탕용은 그 짝으로 따라감
    commit(v);
    redraw();
  }
  function pvOf(b) {
    var key = lastBox && lastBox.__iref, ia = b.getAttribute("data-ia"), iv = b.getAttribute("data-iv");
    if (!key || !BY[key]) return null;
    if (ia === "on") return { key: key, f: "on", v: iv === "1" };
    if (ia === "as") return { key: key, f: "as", v: iv };
    return null;
  }
  function bind(box) {
    if (box.__ib) return;
    box.__ib = true;
    box.addEventListener("click", function (ev) {
      var b = ev.target.closest && ev.target.closest("button[data-ia]");
      if (!b || b.disabled || !box.contains(b)) return;
      var ia = b.getAttribute("data-ia"), iv = b.getAttribute("data-iv"), key = box.__iref;
      if (ia === "on") change(key, { on: iv === "1" });
      else if (ia === "as") change(key, { as: iv });
      else if (ia === "pick") { var f = box.querySelector("[data-ifile]"); if (f) { f.setAttribute("data-ifor", iv); f.click(); } }
      else if (ia === "del") {
        var v = fresh(), name = v.imgs[iv] ? v.imgs[iv].name : "";
        delete v.imgs[iv];
        commit(v); redraw();
        A.say("넣은 그림을 지움 — " + name + " · 이 그림을 쓰던 곳은 처음 CI 로");
      } else if (ia === "reset") {
        delete draft[key];
        var w = fresh(); delete w.items[key];
        commit(w); redraw();
        A.say("처음 값으로 되돌림 — " + BY[key].label);
      } else if (ia === "sreset") { var x = fresh(); delete x.slots[iv]; commit(x); redraw(); A.say("처음 값으로 되돌림 — 위 띠 " + SLOT_LABEL[iv]); }
      else if (ia === "edit") { if (BY[iv]) A.tree.select(nodeOf(iv)); }
      else if (ia === "go") { var id = iv === "cover" ? coverPage() : bandPage(); if (id) A.show(id); }
    });
    box.addEventListener("input", function (ev) {
      var t = ev.target;
      if (!t.hasAttribute || t.getAttribute("data-ik") !== "text") return;
      var key = box.__iref;
      draft[key] = t.value;
      var id = A.current();
      if (id) paint(id);
      var r = box.querySelector('[data-ia="reset"]'); if (r) r.disabled = false;
      clearTimeout(flushT);
      flushT = setTimeout(soonFlush, 400);
    });
    box.addEventListener("focusout", function (ev) { if (ev.target.hasAttribute && ev.target.hasAttribute("data-ik")) soonFlush(); });
    box.addEventListener("change", function (ev) {
      var t = ev.target;
      if (!t.hasAttribute || !t.hasAttribute("data-ifile")) return;
      var file = t.files && t.files[0], f = t.getAttribute("data-ifor") === "dark" ? "dark" : "logo";
      t.value = "";
      upload(file, f, box.__iref);
    });
    box.addEventListener("pointerover", function (ev) {
      if (ev.pointerType === "touch") return;                          // 터치는 누름 = 확정
      var b = ev.target.closest && ev.target.closest("button[data-ipv]");
      if (b && !b.disabled && box.contains(b)) { var p = pvOf(b); if (p) setPv(p); }
    });
    box.addEventListener("pointerout", function (ev) {
      if (ev.pointerType === "touch") return;
      var from = ev.target.closest && ev.target.closest("button[data-ipv]"), to = ev.relatedTarget && ev.relatedTarget.closest && ev.relatedTarget.closest("button[data-ipv]");
      if (from && !to && pv && (pv.f === "on" || pv.f === "as")) clearPv();
    });
  }

  /* ── 그림 파일 넣기 — 종류 · 크기 · 열리는지 본 뒤 data URI 로 보관 ── */
  function upload(file, f, key) {
    if (!file || !BY[key]) return;
    var ext = String(file.name || "").split(".").pop().toLowerCase();
    var mime = TYPES.indexOf(file.type) >= 0 ? file.type : MIME[ext];
    if (!mime || (file.type && TYPES.indexOf(file.type) < 0 && file.type !== "application/octet-stream")) { A.say("넣지 못함 — svg · png · jpg · webp 그림만 넣을 수 있음"); return; }
    if (file.size > MAX_BYTES) { A.say("넣지 못함 — 그림이 " + kb(MAX_BYTES) + " 보다 큼(지금 " + kb(file.size) + ") · 크기를 줄여 다시 넣음"); return; }
    if (Object.keys(V().imgs || {}).length >= MAX_IMGS) { A.say("넣지 못함 — 넣은 그림은 " + MAX_IMGS + "장까지 · 쓰지 않는 그림을 지운 뒤 넣음"); return; }
    var r = new FileReader();
    r.onerror = function () { A.say("넣지 못함 — 파일을 읽을 수 없음"); };
    r.onload = function () {
      var res = String(r.result || ""), cut = res.indexOf(";base64,");
      var uri = cut > 0 ? "data:" + mime + res.slice(cut) : "";
      if (!URI_RE.test(uri) || uri.length > MAX_URI) { A.say("넣지 못함 — 그림 파일의 꼴이 맞지 않음"); return; }
      var im = new Image();
      im.onerror = function () { A.say("넣지 못함 — 그림으로 열리지 않는 파일"); };
      im.onload = function () {
        var id = "u" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6).replace(/[^0-9a-z]/g, "");
        var v = fresh(), o = v.items[key] || (v.items[key] = {}), it = BY[key], turned = false;
        v.imgs[id] = { uri: uri, name: String(file.name || "넣은 그림").slice(0, 80) };
        if (f === "logo") { o.logo = id; delete o.dark; } else o.dark = id;       // 밝은 바탕용으로 넣으면 어두운 바탕용도 같은 그림
        if (eff(key).as === "text") { o.as = "logo"; turned = true; }
        commit(v); redraw();
        if (!has((V().imgs || {}), id)) { A.say("넣지 못함 — 그림을 보관하지 못함"); return; }
        if (checkSaved(id)) A.say("그림을 넣음 — " + v.imgs[id].name + (f === "logo" ? " · 어두운 바탕용도 같은 그림" : "") + (turned ? " · 보이는 꼴을 CI 로 바꿈" : "") + " · " + it.label);
      };
      im.src = uri;
    };
    r.readAsDataURL(file);
  }

  /* ── 왼쪽 나무 — 정보 항목 > 표지(항목마다) · 위 띠(왼쪽 칸 · 오른쪽 칸 · 위 띠에만 두는 항목) ── */
  function badgeOf(key) {
    var it = BY[key];
    if (!onCover(it)) { var s = slotsOf(key); return s.length ? s.map(function (x) { return SLOT_LABEL[x]; }).join(" · ") : "넣지 않음"; }
    var L = look(key, false);
    return !L.e.on ? "끔" : L.show ? "보임" : "글 없음";
  }
  A.tree.add({ id: "info", label: "정보 항목", order: 15, scope: false });
  A.tree.add({ id: "info.cover", parent: "info", label: "표지", order: 10, scope: false });
  A.tree.add({ id: "info.band", parent: "info", label: "위 띠", order: 20, scope: false });
  /* 위 띠 아래: 자리(왼쪽 칸 · 오른쪽 칸)와, 칸에 넣을 글 가운데 표지에 없는 것(과정 전체 이름)을 한 층 아래 갈래로 나눔 — 세 번째 칸처럼 읽히지 않게 */
  if (ITEMS.some(function (it) { return !onCover(it); })) A.tree.add({ id: "info.band.only", parent: "info.band", label: "칸에만 넣는 글", order: 30, scope: false });
  ITEMS.forEach(function (it, i) {
    var key = it.key;
    A.tree.add({ id: nodeOf(key), parent: onCover(it) ? "info.cover" : "info.band.only", label: it.label, order: 10 + i, scope: false,
      badge: function () { return badgeOf(key); },
      render: function (box) { draw(box, "item", key); } });
  });
  SLOTS.forEach(function (s, i) {
    A.tree.add({ id: "info.band." + (s === "band-l" ? "l" : "r"), parent: "info.band", label: SLOT_LABEL[s], order: 10 + i, scope: false,
      badge: function () { var k = slotVal(s); return k && BY[k] ? BY[k].label : "비움"; },
      render: function (box) { draw(box, "slot", s); } });
  });

  /* ── 창구 — 다른 모듈(고른 항목의 무대 글 편집)이 정보 항목의 글을 읽고 고침 ──
     text(key)       지금 보이는 글(고친 글이 없으면 조립 때의 글 · 여러 줄은 줄 나눔 기호) · 모르는 키는 null
     setText(key, t) 패널 글 칸과 같은 길로 보관(같은 다듬기 · 묶음 이름 · 무대 · 나무 꼬리표 · 열린 패널을 다시 그림) · 빈 글이면 글을 비운 것과 같음 · 모르는 키는 false, 한 일이 있으면 true
     as(key)         보이는 꼴 "text" / "logo" / "both" · 모르는 키는 null
     keys()          항목 키 목록 */
  A.info = {
    text: function (key) { return BY[key] ? eff(key).text : null; },
    setText: function (key, text) {
      if (!BY[key]) return false;
      delete draft[key];
      var d = {};
      d[key] = text === null || text === undefined ? "" : String(text);
      putText(d);
      var box = lastBox;
      if (box && box.isConnected && ((box.__ikind === "item" && box.__iref === key) || (box.__ikind === "slot" && slotVal(box.__iref) === key))) redraw();
      return true;
    },
    as: function (key) { return BY[key] ? look(key, false).as : null; },
    keys: function () { return ITEMS.map(function (it) { return it.key; }); }
  };
})();
