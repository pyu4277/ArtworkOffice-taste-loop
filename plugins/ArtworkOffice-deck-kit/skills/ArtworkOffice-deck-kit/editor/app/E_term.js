/* 전문용어 → 사전 부록 — 발표 보기에서 무대의 용어(.e-term[data-term])를 누르면 그 낱말이 실린 사전 쪽으로 가고, 돌아오기 단추나 Backspace 로 이전 화면으로 돌아옴
   붙는 곳: 화면 틀의 창구 window.DeckApp(app/README.md) — show · current · mode · on("show" · "mode") · say
   쪽 소스의 약속: 본문 쪽 = <span class="e-term" data-term="낱말">…</span> · 사전 쪽 = 낱말이 실린 줄에 data-term-def="낱말"
   만드는 화면에서는 무대 누름이 고른 항목 모듈의 몫이라 가로채지 않고, 용어에 마우스를 올리면 실린 쪽만 알림(title)
   사전에 없는 낱말은 아무 표시도 누름도 없음 · 인쇄에는 아무것도 더하지 않음 */
(function () {
  "use strict";
  var D = window.DeckApp, doc = document;
  if (!D || !D.show || !D.on) return;
  var view = doc.getElementById("app-view");
  if (!view) return;

  var DEF = {};                                   // 낱말 → { page: 쪽 id, el: 그 줄 }
  Array.prototype.forEach.call(view.querySelectorAll("[data-term-def]"), function (el) {
    var sec = el.closest(".pg"), k = norm(el.getAttribute("data-term-def"));
    if (sec && k && !DEF[k]) DEF[k] = { page: sec.getAttribute("data-id"), el: el };
  });
  function norm(s) { return String(s || "").replace(/\s+/g, " ").trim(); }
  var TITLES = (D.data && D.data.pages) || {};
  var terms = Array.prototype.filter.call(view.querySelectorAll(".e-term[data-term]"), function (el) {
    var d = DEF[norm(el.getAttribute("data-term"))], sec = el.closest(".pg");
    if (!d || !sec || sec.getAttribute("data-id") === d.page) return false;
    el.classList.add("is-linked");
    el.setAttribute("title", "전문용어사전 " + ((TITLES[d.page] && TITLES[d.page].no) || "") + " 쪽에 풀이");
    return true;
  });
  if (!terms.length) return;

  var back = null, btn = null, mark = null, markT = 0;
  function clearMark() { if (mark) { mark.classList.remove("is-term-hit"); mark = null; } clearTimeout(markT); }
  function showBack(on) {
    if (!btn) {
      btn = doc.createElement("button");
      btn.type = "button"; btn.className = "tm-back"; btn.textContent = "이전 화면으로";
      btn.addEventListener("click", function (e) { e.stopPropagation(); goBack(); });
      doc.body.appendChild(btn);
    }
    btn.hidden = !on;
  }
  function goBack() {
    if (!back) return false;
    var id = back; back = null; clearMark(); showBack(false);
    D.show(id);
    return true;
  }
  function jump(el) {
    var d = DEF[norm(el.getAttribute("data-term"))];
    if (!d) return;
    back = D.current();
    D.show(d.page);
    clearMark();
    mark = d.el; mark.classList.add("is-term-hit");
    markT = setTimeout(clearMark, 6000);
    showBack(true);
  }
  // 발표 보기에서만 누름을 받음 — 화면 틀의 「무대를 누르면 다음」보다 먼저(잡는 단계) 받고 그 누름은 넘김으로 가지 않게 함
  view.addEventListener("click", function (e) {
    if (D.mode() !== "present" || e.button !== 0) return;
    var t = e.target && e.target.closest ? e.target.closest(".e-term.is-linked") : null;
    if (!t || !t.closest(".pg.is-on")) return;
    e.preventDefault(); e.stopPropagation();
    jump(t);
  }, true);
  doc.addEventListener("keydown", function (e) {
    if (e.key !== "Backspace" || !back || D.mode() !== "present") return;
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || (t && t.isContentEditable)) return;
    if (goBack()) e.preventDefault();
  });
  // 사전 쪽을 떠나면(다음 쪽으로 넘김 등) 돌아오기 단추를 치움 · 발표 보기를 끝내도 치움
  D.on("show", function (id) { if (back && mark && !mark.closest(".pg.is-on")) { back = null; clearMark(); showBack(false); } });
  D.on("mode", function (m) { if (m !== "present") { back = null; clearMark(); showBack(false); } });
})();
