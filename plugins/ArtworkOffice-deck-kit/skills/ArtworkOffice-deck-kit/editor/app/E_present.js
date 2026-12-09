/* DECK_PRESENT_MODULE — 발표용(E_present): 「발표용 최종 변환」과 발표용 파일의 발표 설정
   ① 만드는 화면 — 머리 줄 「발표용 최종 변환」 단추: 지금 값(고친 글 · 고른 색 · 정보 항목 등 설정 파일에 실리는 값 모두)을 담은 발표용 HTML 을 내려받음(<원래 이름>_발표용.html)
   ② 발표용 파일(html 에 data-present-only) — 발표 보기에 묶어 두고(Esc 로 만드는 화면에 돌아가지 않음) 넘김 줄에 「설정」 단추를 붙임
      전체 화면 · PDF 인쇄 · 특수효과 없이 넘기기 · 자동 넘김 · 쪽 바로 가기(번호 · 차례) · 화면 잠시 가리기 · 넘김 줄 표시 · 발표 경과 시간 · 둘레 바탕 · 단축키 안내 · 고른 값은 브라우저에 기억
   이 파일 하나를 두 곳이 함께 씀 — 조립(build_deck.py: app/E_*.js 로 저절로 들어감)과 명령줄 도구(도구/present_only.py: 앞 판 최종본에 이 파일과 E_present.css 를 넣음)
     그래서 ②는 앞 판 화면 틀(present · source · headButton 이 없는 E_app.js)에서도 돌게 on · show · order · data · current · importText 와 화면의 단추(.hd-full · [data-act])만 씀
     이 파일에는 꺾쇠가 붙은 스크립트 · 머리 · 몸 닫는 태그 글을 그대로 쓰지 않음(문서 안의 스크립트로 들어가고, 도구가 그 글자로 넣을 자리를 찾음) */
(function () {
  "use strict";
  var A = window.DeckApp, doc = document, root = doc.documentElement;
  if (!A || typeof A.on !== "function" || !A.data || !A.order || window.DeckPresent) return;
  var ONLY = root.hasAttribute("data-present-only");
  var LT = "<";

  function $(sel, el) { return (el || doc).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(sel)); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function two(n) { return (n < 10 ? "0" : "") + n; }
  function say(msg) { try { if (typeof A.say === "function") A.say(msg); } catch (e) { /* 그대로 */ } }

  /* ── ① 발표용 최종 변환(만드는 화면) ─────────────────────── */
  function fileStem() {
    var n = "";
    try { n = decodeURIComponent(String(window.location.pathname || "").split("/").pop() || ""); } catch (e) { n = ""; }
    n = n.replace(/\.html?$/i, "");
    if (!n) n = String(A.data.title || "발표자료").replace(/\s+/g, "_");
    return n.replace(/_발표용$/, "");
  }
  function stamp() { var d = new Date(); return d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()) + " " + two(d.getHours()) + ":" + two(d.getMinutes()); }
  /* 치던 글 · 미뤄 둔 값을 모듈이 정해 두게 함 — 모듈은 인쇄 직전(beforeprint)에 그 일을 하므로 그 알림을 빌림(끝나면 바로 afterprint) */
  function settle() {
    try { if (doc.activeElement && doc.activeElement !== doc.body && typeof doc.activeElement.blur === "function") doc.activeElement.blur(); } catch (e) { /* 그대로 */ }
    try { window.dispatchEvent(new Event("beforeprint")); window.dispatchEvent(new Event("afterprint")); } catch (e2) { /* 그대로 */ }
  }
  /* 발표용 문서의 조각들 — 처음 모습(DeckApp.source: 조립이 만든 그대로의 머리 · 뼈대 · 쪽 소스 · 스크립트)에 지금 값(data.present.state)만 실음
     발표용 파일은 열릴 때 그 값을 설정 불러오기와 같은 길(importText)로 입힘 · 브라우저 보관은 하지 않음(화면 틀이 data-present-only 를 보고 끔) */
  function buildParts() {
    var src = typeof A.source === "function" ? A.source() : null;
    if (!src) return null;
    var ds = src.scripts.filter(function (s) { return s.id === "deck-data"; })[0];
    var data = JSON.parse(ds.textContent), stem = fileStem();
    data.present = { v: 1, from: stem, made: stamp(), state: JSON.parse(A.exportText()) };
    var parts = [LT + "!doctype html>\n" + LT + 'html lang="' + esc(src.lang) + '" data-present-only="app">\n' + LT + "head>\n"];
    src.head.forEach(function (n) {
      parts.push(n.tagName === "TITLE" ? LT + "title>" + esc("[발표용] " + n.textContent) + LT + "/title>" : n.outerHTML, "\n");
    });
    parts.push(LT + "/head>\n" + LT + "body>\n", src.app.replace(/<\/[a-zA-Z0-9]+>$/, ""), "\n");
    src.kids.forEach(function (k) {
      if (!k.view) { parts.push(k.html, "\n"); return; }
      var m = /<\/[a-zA-Z0-9]+>$/.exec(k.html);
      parts.push(k.html.slice(0, m.index), "\n", src.view, "\n", m[0], "\n");
    });
    parts.push(LT + "/div>\n");
    src.scripts.forEach(function (s) {
      if (s.id === "deck-data") parts.push(LT + 'script id="deck-data" type="application/json">', JSON.stringify(data).replace(/<\//g, "<\\/"), LT + "/script>\n");
      else parts.push(s.outerHTML, "\n");
    });
    parts.push(LT + "/body>\n" + LT + "/html>\n");
    return { name: stem + "_발표용.html", parts: parts };
  }
  function convert() {
    var out = null;
    settle();
    try { out = buildParts(); } catch (e) { out = null; if (window.console) console.error("발표용 최종 변환", e); }
    if (!out) { say("변환하지 못함 — 이 파일에서 처음 모습을 찾지 못함"); return false; }
    try {
      var url = URL.createObjectURL(new Blob(out.parts, { type: "text/html;charset=utf-8" })), a = doc.createElement("a");
      a.href = url; a.download = out.name; doc.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
      say("내려받음 — " + out.name + " · 지금 값을 담은 발표용 파일(편집 틀 없음 · 넘김 줄의 「설정」에서 발표 설정)");
      return true;
    } catch (e2) { say("이 브라우저에서는 내려받지 못함"); return false; }
  }
  if (!ONLY) {
    if (typeof A.headButton === "function" && typeof A.source === "function") {
      A.headButton({ id: "present", label: "발표용 최종 변환", onClick: convert,
        title: "지금 값(고친 글 · 고른 색 · 정보 항목)을 담은 발표용 HTML 을 내려받음 — 편집 틀 없이 발표 보기로 열리고, 넘김 줄의 「설정」에 전체 화면 · PDF 인쇄 · 특수효과 없이 넘기기 · 쪽 바로 가기 등이 있음" });
    }
    window.DeckPresent = { only: false, convert: convert, build: buildParts };
    return;
  }

  /* ── ② 발표용 파일 ─────────────────────────────────── */
  var N = A.order.length;
  var LS = "deck-present:" + A.data.title;
  var cfg = { nofx: false, auto: false, sec: 20, nav: "auto", clock: false, theme: "" };
  function clampSec(v) { v = Math.round(Number(v)); return isFinite(v) ? Math.max(3, Math.min(600, v)) : 20; }
  (function loadCfg() {
    try {
      var d = JSON.parse(window.localStorage.getItem(LS) || "null");
      if (!d || typeof d !== "object") return;
      cfg.nofx = d.nofx === true; cfg.auto = d.auto === true; cfg.clock = d.clock === true;
      cfg.sec = clampSec(d.sec);
      if (d.nav === "show" || d.nav === "hide") cfg.nav = d.nav;
      if (d.theme === "light" || d.theme === "dark") cfg.theme = d.theme;
    } catch (e) { /* 보관을 못 쓰는 곳에서는 처음 값으로 */ }
  })();
  function saveCfg() { try { window.localStorage.setItem(LS, JSON.stringify(cfg)); } catch (e) { /* 기억하지 못해도 이번 발표에는 그대로 쓰임 */ } }

  /* 발표 보기에 묶어 둠 — 풀리면(전체 화면을 끔 등) 곧바로 다시 들어감 · 전체 화면은 청하지 않음(사용자가 끈 전체 화면이 다시 켜지지 않게) */
  function appEl() { return $(".app"); }
  function isFull() { var a = appEl(); return Boolean(a && a.classList.contains("is-full")); }
  function enter() {
    if (isFull()) return;
    if (typeof A.present === "function") { A.present(true); return; }
    var b = $(".hd-full");          // 앞 판 화면 틀 — 「발표 보기」 단추를 누르되 그동안 전체 화면 청하기를 가려 둠
    if (!b) return;
    var had = Object.prototype.hasOwnProperty.call(root, "requestFullscreen");
    try { root.requestFullscreen = undefined; b.click(); } catch (e) { /* 그대로 */ }
    if (!had) { try { delete root.requestFullscreen; } catch (e2) { /* 그대로 */ } }
  }
  A.on("mode", function (m) { if (m !== "present") Promise.resolve().then(enter); });

  /* ── 화면에 붙이는 것 ─────────────────────────────── */
  var openBtn = null, statEl = null, menu = null, tocDlg = null, helpDlg = null, blankEl = null, tagEl = null;
  var blank = "", t0 = Date.now(), clockTimer = 0, autoTimer = 0, tagTimer = 0, peekTimer = 0, numBuf = "", numTimer = 0, fxArmed = false;
  function isOpen(el) { return Boolean(el && !el.hidden); }
  function anyDialog() { return isOpen(tocDlg) || isOpen(helpDlg); }

  function sw(name, label, key) {
    return '<button type="button" class="pr-sw" role="switch" aria-checked="false" data-pr="' + name + '"><span>' + label + (key ? " <kbd>" + key + "</kbd>" : "") + "</span><b></b></button>";
  }
  function buildMenu() {
    menu = doc.createElement("div");
    menu.className = "pr-ui pr-menu"; menu.id = "pr-menu"; menu.hidden = true;
    menu.setAttribute("role", "dialog"); menu.setAttribute("aria-label", "발표 설정");
    menu.innerHTML =
      '<div class="pr-hd"><h2>발표 설정</h2><button type="button" data-pr="close" aria-label="발표 설정 닫기">닫기</button></div>' +
      '<div class="pr-sec pr-sec--top">' +
        '<div class="pr-row pr-row--eq"><button type="button" data-pr="full" aria-pressed="false">전체 화면 <kbd>F</kbd></button><button type="button" data-pr="print">PDF 인쇄</button></div>' +
        '<p class="pr-note" data-pr-note="full" hidden>이 기기의 브라우저는 전체 화면을 지원하지 않음</p>' +
        '<p class="pr-note">PDF 는 쪽마다 한 장 · 다 나타난 모습 — 인쇄 창의 대상에서 「PDF 로 저장」 선택</p>' +
      "</div>" +
      '<div class="pr-sec"><h3>넘김</h3>' +
        sw("nofx", "특수효과 없이 넘기기", "E") +
        '<p class="pr-note">켜면 쪽 안의 차례 등장과 장 넘김 움직임 없이, 완성된 쪽이 한 번에 나옴</p>' +
        sw("auto", "자동 넘김", "A") +
        '<div class="pr-row"><label for="pr-sec">쪽마다</label><input id="pr-sec" type="number" inputmode="numeric" min="3" max="600" step="1" aria-describedby="pr-sec-n"><span id="pr-sec-n">초 뒤 다음으로(3 ~ 600)</span></div>' +
      "</div>" +
      '<div class="pr-sec"><h3>쪽 바로 가기</h3>' +
        '<div class="pr-row"><label for="pr-go">쪽 번호</label><input id="pr-go" type="number" inputmode="numeric" min="1" max="' + N + '" step="1"><span>/ ' + N + '</span><button type="button" data-pr="go">이동</button></div>' +
        '<button type="button" class="pr-wide" data-pr="toc">차례에서 고르기 <kbd>T</kbd></button>' +
        '<p class="pr-note">발표 중에는 쪽 번호를 누른 뒤 Enter 로도 이동</p>' +
      "</div>" +
      '<div class="pr-sec"><h3>화면 잠시 가리기</h3>' +
        '<div class="pr-row pr-row--eq"><button type="button" data-pr="black">검게 <kbd>B</kbd></button><button type="button" data-pr="white">하얗게 <kbd>W</kbd></button></div>' +
        '<p class="pr-note">아무 키나 누르거나 화면을 누르면 돌아옴</p>' +
      "</div>" +
      '<div class="pr-sec"><h3>넘김 줄 <kbd>N</kbd></h3>' +
        '<div class="pr-row pr-row--eq" role="group" aria-label="넘김 줄 표시"><button type="button" data-pr-nav="auto">멈추면 숨김</button><button type="button" data-pr-nav="show">늘 보이기</button><button type="button" data-pr-nav="hide">늘 숨기기</button></div>' +
        '<p class="pr-note" data-pr-note="nav"></p>' +
      "</div>" +
      '<div class="pr-sec"><h3>발표 경과 시간</h3>' +
        '<div class="pr-row">' + sw("clock", "넘김 줄에 표시", "C") + '<button type="button" data-pr="clock0">다시 시작</button></div>' +
      "</div>" +
      '<div class="pr-sec"><h3>둘레 바탕</h3>' +
        '<div class="pr-row pr-row--eq" role="group" aria-label="무대 둘레와 발표 설정의 바탕"><button type="button" data-pr-theme="">PC 설정 따름</button><button type="button" data-pr-theme="light">밝게</button><button type="button" data-pr-theme="dark">어둡게</button></div>' +
      "</div>" +
      '<div class="pr-sec"><button type="button" class="pr-wide" data-pr="help">단축키 안내 <kbd>?</kbd></button></div>';
    doc.body.appendChild(menu);
    menu.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("button");
      if (!b || b.disabled) return;
      if (b.hasAttribute("data-pr-nav")) { setNav(b.getAttribute("data-pr-nav")); return; }
      if (b.hasAttribute("data-pr-theme")) { setTheme(b.getAttribute("data-pr-theme")); return; }
      var k = b.getAttribute("data-pr");
      if (k === "close") closeMenu(true);
      else if (k === "full") toggleFs();
      else if (k === "print") printPdf();
      else if (k === "nofx") setNofx(!cfg.nofx);
      else if (k === "auto") setAuto(!cfg.auto);
      else if (k === "go") goNumber($("#pr-go", menu).value);
      else if (k === "toc") openToc();
      else if (k === "black" || k === "white") { closeMenu(false); blankOn(k); }
      else if (k === "clock") setClock(!cfg.clock);
      else if (k === "clock0") { t0 = Date.now(); paintStat(); note("발표 경과 시간을 0:00 부터 다시 셈"); }
      else if (k === "help") openHelp();
    });
    $("#pr-sec", menu).addEventListener("change", function () { cfg.sec = clampSec(this.value); this.value = cfg.sec; saveCfg(); paint(); armAuto(); });
  }
  function build() {
    var nav = $(".app-nav");
    if (!nav) return false;
    if (!openBtn || !nav.contains(openBtn)) {
      statEl = doc.createElement("span"); statEl.className = "pr-stat";
      openBtn = doc.createElement("button"); openBtn.type = "button"; openBtn.className = "pr-open"; openBtn.textContent = "설정";
      openBtn.setAttribute("aria-haspopup", "dialog"); openBtn.setAttribute("aria-expanded", "false"); openBtn.setAttribute("aria-controls", "pr-menu");
      openBtn.title = "발표 설정 — 전체 화면 · PDF 인쇄 · 특수효과 없이 넘기기 · 쪽 바로 가기 · 화면 가리기 (M)";
      openBtn.addEventListener("click", function () { if (isOpen(menu)) closeMenu(true); else openMenu(); });
      nav.appendChild(statEl); nav.appendChild(openBtn);
    }
    if (!menu) buildMenu();
    paint();
    return true;
  }

  /* ── 그리기 ──────────────────────────────────────── */
  function fsOn() { return Boolean(doc.fullscreenElement || doc.webkitFullscreenElement); }
  function fsCan() { return Boolean((doc.fullscreenEnabled || doc.webkitFullscreenEnabled) && (root.requestFullscreen || root.webkitRequestFullscreen)); }
  function clockText() {
    var s = Math.max(0, Math.floor((Date.now() - t0) / 1000)), h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
    return (h ? h + ":" + two(m) : String(m)) + ":" + two(s % 60);
  }
  function paintStat() {
    if (!statEl) return;
    var h = "";
    if (cfg.clock) h += '<b class="pr-clock" title="발표 경과 시간">' + clockText() + "</b>";
    if (cfg.auto) h += "<b>자동 " + cfg.sec + "초</b>";
    if (cfg.nofx) h += "<b>효과 없이</b>";
    if (statEl.innerHTML !== h) statEl.innerHTML = h;
  }
  function setSw(name, on) {
    var b = menu && $('[data-pr="' + name + '"]', menu);
    if (!b) return;
    b.setAttribute("aria-checked", on ? "true" : "false");
    $("b", b).textContent = on ? "켬" : "끔";
  }
  function paint() {
    if (cfg.nofx) root.setAttribute("data-pr-nofx", ""); else root.removeAttribute("data-pr-nofx");
    root.setAttribute("data-pr-nav", cfg.nav);
    if (cfg.theme) root.setAttribute("data-pr-theme", cfg.theme); else root.removeAttribute("data-pr-theme");
    paintStat();
    if (!menu) return;
    setSw("nofx", cfg.nofx); setSw("auto", cfg.auto); setSw("clock", cfg.clock);
    var sec = $("#pr-sec", menu);
    if (doc.activeElement !== sec) sec.value = cfg.sec;
    var go = $("#pr-go", menu), i = A.order.indexOf(A.current());
    if (doc.activeElement !== go) go.value = i >= 0 ? i + 1 : 1;
    var fb = $('[data-pr="full"]', menu), can = fsCan();
    fb.setAttribute("aria-pressed", fsOn() ? "true" : "false"); fb.disabled = !can;
    $('[data-pr-note="full"]', menu).hidden = can;
    $$("[data-pr-nav]", menu).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-pr-nav") === cfg.nav ? "true" : "false"); });
    $$("[data-pr-theme]", menu).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-pr-theme") === cfg.theme ? "true" : "false"); });
    $('[data-pr-note="nav"]', menu).textContent = cfg.nav === "auto" ? "마우스가 2.5초 멈추면 숨고, 움직이면 다시 보임"
      : cfg.nav === "show" ? "발표 내내 넘김 줄이 보임"
      : "마우스를 움직여도 나오지 않음 — 설정은 M 키, 무대 바깥을 누르면 잠시 보임";
  }
  function note(msg, ms) {
    if (!tagEl) { tagEl = doc.createElement("p"); tagEl.className = "pr-tag"; tagEl.setAttribute("role", "status"); tagEl.hidden = true; doc.body.appendChild(tagEl); }
    tagEl.textContent = msg; tagEl.hidden = false;
    clearTimeout(tagTimer);
    tagTimer = setTimeout(function () { tagEl.hidden = true; }, ms || 2600);
  }

  /* ── 메뉴 열고 닫기 ───────────────────────────────── */
  function openMenu() {
    if (!build()) return;
    menu.hidden = false; root.setAttribute("data-pr-open", "");
    openBtn.setAttribute("aria-expanded", "true");
    paint();
    var f = $('[data-pr="close"]', menu); if (f) f.focus();
  }
  function closeMenu(refocus) {
    if (!isOpen(menu)) return;
    menu.hidden = true; root.removeAttribute("data-pr-open");
    openBtn.setAttribute("aria-expanded", "false");
    // 넘김 줄 「늘 숨기기」에서는 포커스를 「설정」 단추에 돌려주지 않음 — 포커스가 넘김 줄에 남으면 줄이 계속 보임(잠시 보였다 숨음)
    if (refocus && openBtn && cfg.nav !== "hide") { try { openBtn.focus(); } catch (e) { /* 그대로 */ } }
    else if (doc.activeElement && (menu.contains(doc.activeElement) || cfg.nav === "hide") && doc.activeElement !== doc.body) { try { doc.activeElement.blur(); } catch (e2) { /* 그대로 */ } }
    if (cfg.nav === "hide") peek();
    armAuto();
  }

  /* ── 전체 화면 · PDF ──────────────────────────────── */
  function toggleFs() {
    if (!fsCan()) { note("이 기기의 브라우저는 전체 화면을 지원하지 않음"); return; }
    try {
      if (fsOn()) (doc.exitFullscreen || doc.webkitExitFullscreen).call(doc);
      else {
        var p = (root.requestFullscreen || root.webkitRequestFullscreen).call(root);
        if (p && typeof p.then === "function") p.then(null, function () { note("전체 화면으로 바꾸지 못함 — 브라우저의 F11 로도 됨"); });
      }
    } catch (e) { note("전체 화면으로 바꾸지 못함 — 브라우저의 F11 로도 됨"); }
  }
  function onFs() { paint(); }
  doc.addEventListener("fullscreenchange", onFs);
  doc.addEventListener("webkitfullscreenchange", onFs);
  function printPdf() {
    closeDialogs(); closeMenu(false); blankOff();
    var b = $('#app-head [data-act="print"]') || $('[data-act="print"]');      // 화면 틀의 「PDF 인쇄」 그대로(모든 쪽 · 다 나타난 모습 · 글꼴을 기다린 뒤 인쇄 창)
    if (b) b.click(); else window.print();
  }

  /* ── 특수효과 없이 넘기기 ─────────────────────────────
     화면 틀과 모듈은 인쇄 직전(beforeprint)에 「다 나타난 모습」으로 바꾸고 그동안 나타나는 효과 · 키워드 차례 · 번호 올라가기 · 장 넘김을 하지 않음
     → 켜는 동안 그 상태에 머물게 하고(beforeprint 알림), 끄면 풂(afterprint 알림) · 실제 인쇄가 끝나 풀리면 다시 걺 */
  function armFx(on) {
    if (on === fxArmed) return;
    fxArmed = on;
    try { window.dispatchEvent(new Event(on ? "beforeprint" : "afterprint")); } catch (e) { /* 그대로 */ }
  }
  window.addEventListener("afterprint", function () {
    if (!fxArmed) return;
    fxArmed = false;
    setTimeout(function () { if (cfg.nofx) armFx(true); }, 0);
  });
  function setNofx(on, quiet) {
    cfg.nofx = Boolean(on); saveCfg();
    armFx(cfg.nofx);
    paint();
    if (!quiet) note(cfg.nofx ? "특수효과 없이 넘기기 켬 — 완성된 쪽이 한 번에 나옴" : "특수효과 없이 넘기기 끔 — 다음 쪽부터 효과가 나옴");
  }

  /* ── 자동 넘김 ─────────────────────────────────────── */
  function paused() { return Boolean(blank || isOpen(menu) || anyDialog() || doc.hidden); }
  function armAuto() {
    clearTimeout(autoTimer); autoTimer = 0;
    if (!cfg.auto) return;
    autoTimer = setTimeout(function () {
      if (!paused()) {       // → 키와 같은 길(화면 틀의 step — 「누를 때마다」 꼴이면 다음 덩어리)
        try { doc.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", code: "ArrowRight", bubbles: true, cancelable: true })); } catch (e) { var b = $('.app-nav [data-act="next"]'); if (b && !b.disabled) b.click(); }
      }
      armAuto();
    }, cfg.sec * 1000);
  }
  function setAuto(on, quiet) {
    cfg.auto = Boolean(on); saveCfg(); paint(); armAuto();
    if (!quiet) note(cfg.auto ? "자동 넘김 켬 — 쪽마다 " + cfg.sec + "초 · 설정 · 차례 · 가림 중에는 멈춤" : "자동 넘김 끔");
  }

  /* ── 쪽 바로 가기 ─────────────────────────────────── */
  function goNumber(v) {
    var n = Math.round(Number(v));
    if (!isFinite(n) || n < 1 || n > N) { note("쪽 번호는 1 ~ " + N); return false; }
    A.show(A.order[n - 1]);
    return true;
  }
  function pageTitle(id) {
    var st = doc.getElementById("pg-" + id), t = st && $(".a-title", st), s = t ? t.textContent.replace(/\s+/g, " ").trim() : "";
    return s || (A.data.pages[id] && A.data.pages[id].title) || (A.data.pages[id] && A.data.pages[id].kind) || "";
  }
  function dialog(cls, title, bodyHtml) {
    var d = doc.createElement("div");
    d.className = "pr-ui pr-dlg " + cls; d.hidden = true;
    d.innerHTML = '<div class="pr-dlg__box" role="dialog" aria-modal="true" aria-label="' + esc(title) + '"><div class="pr-dlg__hd"><h2>' + esc(title) + '</h2><button type="button" data-pr="close">닫기</button></div><div class="pr-dlg__body">' + bodyHtml + "</div></div>";
    doc.body.appendChild(d);
    d.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("button");
      if (e.target === d || (b && b.getAttribute("data-pr") === "close")) { closeDialogs(); return; }
      if (b && b.hasAttribute("data-pr-id")) { var id = b.getAttribute("data-pr-id"); closeDialogs(); closeMenu(false); A.show(id); }
    });
    return d;
  }
  function openToc() {
    if (tocDlg) { tocDlg.parentNode.removeChild(tocDlg); tocDlg = null; }
    if (isOpen(helpDlg)) helpDlg.hidden = true;
    var cur = A.current(), h = "";
    A.data.periods.forEach(function (p) {
      h += "<h3>" + esc(p.name) + "</h3><ol>";
      p.pages.forEach(function (id) {
        var i = A.order.indexOf(id);
        if (i < 0) return;
        h += '<li><button type="button" data-pr-id="' + esc(id) + '"' + (id === cur ? ' aria-current="page"' : "") + "><b>" + (i + 1) + "</b><span>" + esc(pageTitle(id)) + "</span></button></li>";
      });
      h += "</ol>";
    });
    tocDlg = dialog("pr-dlg--toc", "차례 — 쪽을 누르면 그 쪽으로", '<div class="pr-toc">' + h + "</div>");
    tocDlg.hidden = false;
    var on = $('[aria-current="page"]', tocDlg) || $("[data-pr-id]", tocDlg);
    if (on) { try { on.focus({ preventScroll: true }); on.scrollIntoView({ block: "center" }); } catch (e) { on.focus(); } }
  }
  function openHelp() {
    if (isOpen(tocDlg)) tocDlg.hidden = true;
    if (!helpDlg) {
      var rows = [
        ["→ · PageDown · Space", "다음(무대를 눌러도 다음)"],
        ["← · PageUp · Shift+Space", "이전"],
        ["Home · End", "맨 앞 쪽 · 맨 뒤 쪽"],
        ["쪽 번호 + Enter", "그 쪽으로 이동"],
        ["T", "차례 열기"],
        ["F", "전체 화면 켜기 · 끄기"],
        ["E", "특수효과 없이 넘기기 켜기 · 끄기"],
        ["A", "자동 넘김 켜기 · 끄기"],
        ["B · W", "화면을 검게 · 하얗게 가리기(아무 키나 누르면 돌아옴)"],
        ["N", "넘김 줄 — 멈추면 숨김 · 늘 보이기 · 늘 숨기기 차례로"],
        ["C", "발표 경과 시간 표시 켜기 · 끄기"],
        ["M", "발표 설정 열기 · 닫기"],
        ["Ctrl+P", "PDF 인쇄(쪽마다 한 장)"],
        ["?", "이 안내 열기 · 닫기"],
        ["Esc", "열린 설정 · 차례 · 안내 닫기"]
      ];
      if ($(".e-term")) rows.splice(4, 0, ["Backspace", "용어를 눌러 사전 쪽으로 간 뒤 이전 화면으로"]);
      helpDlg = dialog("pr-dlg--help", "단축키 안내", '<dl class="pr-keys">' + rows.map(function (r) { return "<dt>" + esc(r[0]) + "</dt><dd>" + esc(r[1]) + "</dd>"; }).join("") + "</dl>");
    }
    helpDlg.hidden = false;
    var f = $('[data-pr="close"]', helpDlg); if (f) f.focus();
  }
  function closeDialogs() {
    var was = anyDialog();
    if (tocDlg) tocDlg.hidden = true;
    if (helpDlg) helpDlg.hidden = true;
    if (was) { if (isOpen(menu)) { var f = $('[data-pr="close"]', menu); if (f) f.focus(); } else if (doc.activeElement && doc.activeElement !== doc.body) { try { doc.activeElement.blur(); } catch (e) { /* 그대로 */ } } armAuto(); }
  }
  doc.addEventListener("focusin", function (e) {      // 차례 · 안내가 떠 있는 동안 포커스가 그 밖으로 나가지 않게
    var d = isOpen(tocDlg) ? tocDlg : isOpen(helpDlg) ? helpDlg : null;
    if (d && e.target && !d.contains(e.target)) { var f = $("button", d); if (f) f.focus(); }
  });

  /* ── 화면 잠시 가리기 ─────────────────────────────── */
  function blankOn(c) {
    if (!blankEl) {
      blankEl = doc.createElement("div"); blankEl.className = "pr-blank"; blankEl.hidden = true;
      blankEl.setAttribute("role", "button"); blankEl.setAttribute("tabindex", "-1"); blankEl.setAttribute("aria-label", "화면 가림 — 아무 키나 누르거나 화면을 누르면 돌아옴");
      blankEl.innerHTML = "<span></span>";
      blankEl.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); blankOff(); });
      doc.body.appendChild(blankEl);
    }
    blank = c; blankEl.setAttribute("data-c", c); blankEl.hidden = false;
    var hint = $("span", blankEl);
    hint.textContent = "아무 키나 누르거나 화면을 누르면 돌아옴";
    setTimeout(function () { if (blank === c) hint.textContent = ""; }, 2500);
    try { blankEl.focus({ preventScroll: true }); } catch (e) { /* 그대로 */ }
  }
  function blankOff() {
    if (!blank) return;
    blank = ""; blankEl.hidden = true;
    armAuto();
  }

  /* ── 넘김 줄 · 경과 시간 · 둘레 바탕 ────────────────────── */
  function setNav(v, quiet) {
    cfg.nav = v === "show" || v === "hide" ? v : "auto"; saveCfg(); paint();
    if (!quiet) note(cfg.nav === "show" ? "넘김 줄 늘 보이기" : cfg.nav === "hide" ? "넘김 줄 늘 숨기기 — 설정은 M 키, 무대 바깥을 누르면 잠시 보임" : "넘김 줄 — 마우스가 멈추면 숨김");
  }
  function peek() {
    root.setAttribute("data-pr-peek", "");
    clearTimeout(peekTimer);
    peekTimer = setTimeout(function () { root.removeAttribute("data-pr-peek"); }, 4000);
  }
  function setClock(on, quiet) {
    cfg.clock = Boolean(on); saveCfg();
    clearInterval(clockTimer); clockTimer = 0;
    if (cfg.clock) clockTimer = setInterval(paintStat, 1000);
    paint();
    if (!quiet) note(cfg.clock ? "발표 경과 시간을 넘김 줄에 표시 — " + clockText() : "발표 경과 시간 표시 끔");
  }
  function setTheme(v) { cfg.theme = v === "light" || v === "dark" ? v : ""; saveCfg(); paint(); }

  /* ── 키 · 누름 — 화면 틀보다 먼저 받음(capture) ───────────── */
  function stop(e) { e.preventDefault(); e.stopImmediatePropagation(); }
  function clearNum() { numBuf = ""; clearTimeout(numTimer); }
  doc.addEventListener("keydown", function (e) {
    if (!e.isTrusted && e.key === "ArrowRight") return;                    // 자동 넘김이 낸 키
    if (/^(Shift|Control|Alt|Meta|CapsLock|Tab)$/.test(e.key) && !blank) return;
    if (blank) { if (!/^(Shift|Control|Alt|Meta|CapsLock)$/.test(e.key)) { stop(e); blankOff(); } return; }
    var t = e.target, tag = t && t.tagName, typing = tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || Boolean(t && t.isContentEditable);
    if (e.key === "Escape") {                                              // Esc 는 만드는 화면으로 돌아가는 데 쓰이지 않음 — 열린 것만 닫음
      e.stopImmediatePropagation();
      if (anyDialog()) { closeDialogs(); e.preventDefault(); }
      else if (isOpen(menu)) { closeMenu(true); e.preventDefault(); }
      else if (numBuf) { clearNum(); if (tagEl) tagEl.hidden = true; e.preventDefault(); }
      return;
    }
    if (typing) {
      if (menu && menu.contains(t) && e.key === "Enter") {
        if (t.id === "pr-go") { if (goNumber(t.value)) closeMenu(false); stop(e); }
        else if (t.id === "pr-sec") { t.blur(); stop(e); }
      }
      return;
    }
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    if (anyDialog()) {                                                     // 차례 · 안내가 떠 있는 동안 — 뒤의 쪽이 넘어가지 않게 하고, 차례에서는 ↑ ↓ 로 옮김
      var d = isOpen(tocDlg) ? tocDlg : helpDlg;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        var list = $$("button[data-pr-id]", d), i = list.indexOf(doc.activeElement);
        if (list.length) { stop(e); list[Math.max(0, Math.min(list.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)))].focus(); }
        return;
      }
      if (e.key === "?" || (e.code === "Slash" && e.shiftKey) || (e.code === "KeyT" && d === tocDlg)) { stop(e); closeDialogs(); return; }
      if (e.key !== "Enter" && e.key !== " ") e.stopImmediatePropagation();
      return;
    }
    if (/^[0-9]$/.test(e.key)) {                                           // 쪽 번호를 누른 뒤 Enter
      stop(e);
      numBuf = (numBuf + e.key).slice(-4);
      clearTimeout(numTimer); numTimer = setTimeout(clearNum, 4000);
      note("쪽 " + Number(numBuf) + " / " + N + " — Enter 로 이동 · Esc 로 취소", 4000);
      return;
    }
    if (numBuf && e.key === "Enter") { stop(e); var v = numBuf; clearNum(); if (tagEl) tagEl.hidden = true; goNumber(v); return; }
    if (numBuf && e.key === "Backspace") { stop(e); numBuf = numBuf.slice(0, -1); if (numBuf) note("쪽 " + Number(numBuf) + " / " + N + " — Enter 로 이동 · Esc 로 취소", 4000); else if (tagEl) tagEl.hidden = true; return; }
    if (e.key === "?" || (e.code === "Slash" && e.shiftKey)) { stop(e); openHelp(); return; }
    var c = e.code;
    if (c === "KeyF") { stop(e); toggleFs(); }
    else if (c === "KeyE") { stop(e); setNofx(!cfg.nofx); }
    else if (c === "KeyA") { stop(e); setAuto(!cfg.auto); }
    else if (c === "KeyT") { stop(e); openToc(); }
    else if (c === "KeyB") { stop(e); closeMenu(false); blankOn("black"); }
    else if (c === "KeyW") { stop(e); closeMenu(false); blankOn("white"); }
    else if (c === "KeyN") { stop(e); setNav(cfg.nav === "auto" ? "show" : cfg.nav === "show" ? "hide" : "auto"); }
    else if (c === "KeyC") { stop(e); setClock(!cfg.clock); }
    else if (c === "KeyM") { stop(e); if (isOpen(menu)) closeMenu(true); else openMenu(); }
  }, true);
  doc.addEventListener("click", function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (isOpen(menu) && !anyDialog() && !t.closest(".pr-ui") && !t.closest(".app-nav")) { closeMenu(false); stop(e); return; }     // 메뉴 밖(무대)을 누르면 닫기만 — 쪽은 넘기지 않음
    if (cfg.nav === "hide" && !isOpen(menu) && !t.closest(".pg.is-on .stage-fit") && !t.closest(".pr-ui")) peek();
  }, true);

  /* ── 시작 ─────────────────────────────────────────── */
  function boot() {
    enter();
    var P = A.data.present;
    if (P && P.state && typeof A.importText === "function") {             // 「발표용 최종 변환」으로 만든 파일 — 실려 온 값을 설정 불러오기와 같은 길로 입힘
      try {
        A.importText(JSON.stringify(P.state));
        var r = $('.app-nav [data-act="replay"]'); if (r && !r.disabled) r.click();      // 첫 쪽을 실려 온 값(나타나는 효과 등)으로 다시 엶
      } catch (e) { if (window.console) console.error("발표용 값 입히기", e); }
    }
    build();
    if (cfg.nofx) armFx(true);
    if (cfg.clock) clockTimer = setInterval(paintStat, 1000);
    paint(); armAuto();
  }
  A.on("show", function () { if (!openBtn) build(); else paint(); armAuto(); });
  Promise.resolve().then(boot);
  doc.addEventListener("DOMContentLoaded", enter);
  window.addEventListener("load", function () { enter(); if (!openBtn) build(); setTimeout(enter, 300); setInterval(function () { enter(); if (!openBtn || !openBtn.isConnected) build(); }, 1000); });
  doc.addEventListener("visibilitychange", function () { if (!doc.hidden) armAuto(); });

  window.DeckPresent = {
    only: true,
    cfg: function () { return JSON.parse(JSON.stringify(cfg)); },
    open: openMenu, close: function () { closeDialogs(); closeMenu(false); blankOff(); },
    set: function (k, v) {
      if (k === "nofx") setNofx(v, true); else if (k === "auto") setAuto(v, true); else if (k === "nav") setNav(v, true); else if (k === "clock") setClock(v, true);
      else if (k === "theme") setTheme(v); else if (k === "sec") { cfg.sec = clampSec(v); saveCfg(); paint(); armAuto(); }
    },
    go: goNumber, toc: openToc, help: openHelp, blank: function (c) { if (c) blankOn(c === "white" ? "white" : "black"); else blankOff(); }
  };
})();
