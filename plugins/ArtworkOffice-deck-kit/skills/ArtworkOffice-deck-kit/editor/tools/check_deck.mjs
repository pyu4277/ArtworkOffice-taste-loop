// 편집 화면 발표자료를 실제 브라우저에서 열어 ① 쪽마다 무대 밖으로 나간 글 · 넘친 글을 재고 ② 360 · 768 · 1280 px 가로 넘침을 보고 ③ 인쇄 PDF 를 뽑는다
// 쓰는 법: ego-browser nodejs -e "globalThis.__OUT='<작업자료 폴더/>'; globalThis.__FILE='<materials 기준 HTML 경로>'; await import('file:///<이 파일>')"
//   globalThis.__PAGES=['1-02','1-03'] 를 주면 그 쪽만 잼(인쇄 PDF 는 늘 모든 쪽) · globalThis.__NAME='이름' 은 출력 머리 이름(기본 deck)
//   결과 = <OUT><이름>_print.pdf · <OUT><이름>_measure.json — PDF 를 쪽 그림으로 뽑는 것은 도구/pdf_pages.py
//   materials 폴더를 여는 로컬 서버(8795 · 이 PC 안에서만)가 떠 있어야 함
const fs = await import("node:fs/promises");
const out = globalThis.__OUT;
const NAME = globalThis.__NAME || "deck";
const task = await taskSpace("발표자료 확인 " + Date.now());
const page = task.page("p1");
// 로컬 서버 없이 파일을 바로 열려면 globalThis.__URL 에 file:/// 주소(퍼센트 인코딩)를 넣음 — 그때 __FILE 은 기록용 이름
const url = globalThis.__URL ? globalThis.__URL + "?t=" + Date.now() : "http://127.0.0.1:8795/" + encodeURI(globalThis.__FILE) + "?t=" + Date.now();
const result = { file: globalThis.__FILE, widths: {}, pages: {} };
try {
  await page.goto(url, { timeout: 30000 });
  await page.waitForFunction(() => Boolean(document.querySelector(".pg.is-on")), undefined, { timeout: 15000 });
  await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });
  await page.waitForTimeout(600);
  await page.evaluate(async () => { try { await document.fonts.ready; } catch (e) {} });
  result.base = await page.evaluate(() => ({
    title: document.title, ids: [...document.querySelectorAll(".pg")].map(s => s.dataset.id),
    reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
  }));
  const ids = (globalThis.__PAGES && globalThis.__PAGES.length) ? globalThis.__PAGES : result.base.ids;
  for (const id of ids) {
    await page.evaluate(id => { location.hash = "#" + id; window.dispatchEvent(new HashChangeEvent("hashchange")); if (window.DeckApp && DeckApp.show) DeckApp.show(id); }, id);
    await page.waitForTimeout(300);
    result.pages[id] = await page.evaluate(id => {
      const sec = document.getElementById("pg-" + id);
      const stage = sec && sec.querySelector(".stage");
      if (!stage || !sec.classList.contains("is-on")) return { shown: false };
      const sr = stage.getBoundingClientRect(), k = sr.width / 1920;
      const leaves = [...stage.querySelectorAll("*")].filter(el => !el.children.length && el.textContent.trim() && el.getClientRects().length && !el.closest("svg"));
      const outside = leaves.filter(el => { const r = el.getBoundingClientRect(); return r.left < sr.left - 1 || r.right > sr.right + 1 || r.top < sr.top - 1 || r.bottom > sr.bottom + 1; }).map(el => el.textContent.trim().slice(0, 24));
      // 상자보다 넘친 글 — 자리 잡힌 상자(.abs)마다 안쪽 글의 범위가 상자를 벗어났는지
      const spill = [];
      for (const box of stage.querySelectorAll(".abs")) {
        if (box.querySelector(".abs") || !box.textContent.trim() || box.closest("svg")) continue;
        const br = box.getBoundingClientRect();
        if (!br.width || !br.height) continue;
        const rg = document.createRange(); rg.selectNodeContents(box);
        const tr = rg.getBoundingClientRect();
        const dx = Math.max(tr.right - br.right, br.left - tr.left) / k, dy = Math.max(tr.bottom - br.bottom, br.top - tr.top) / k;
        if (dx > 3 || dy > 3) spill.push({ t: box.textContent.trim().replace(/\s+/g, " ").slice(0, 26), cls: box.className.replace(/abs\s*/, "").slice(0, 40), dx: Math.round(dx), dy: Math.round(dy) });
      }
      // 서로 겹친 글 상자(글이 든 맨 끝 상자끼리 글 범위가 겹침)
      const texts = [...stage.querySelectorAll(".abs")].filter(b => !b.querySelector(".abs") && b.textContent.trim() && !b.closest("svg")).map(b => { const rg = document.createRange(); rg.selectNodeContents(b); const r = rg.getBoundingClientRect(); return { t: b.textContent.trim().replace(/\s+/g, " ").slice(0, 16), l: r.left, r: r.right, tp: r.top, b: r.bottom }; }).filter(t => t.r > t.l);
      const overlap = [];
      for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
        const a = texts[i], b = texts[j];
        const w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.tp, b.tp);
        if (w > 6 * k && h > 6 * k) overlap.push(a.t + " ↔ " + b.t);
      }
      const slots = [...stage.querySelectorAll(".a-art--empty,.a-pic")].map(el => (el.dataset.art || el.dataset.pic || "").slice(0, 30));
      const minFont = Math.min(...leaves.map(el => parseFloat(getComputedStyle(el).fontSize)));
      const cap = sec.querySelector(".cap");
      return { shown: true, outside, spill, overlap: overlap.slice(0, 12), slots, minFontPx: Math.round(minFont * 10) / 10, cap: cap ? cap.textContent.trim().slice(0, 40) : "" };
    }, id);
  }
  for (const w of [360, 768, 1280]) {
    await page.cdp("Emulation.setDeviceMetricsOverride", { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 700 });
    await page.waitForTimeout(400);
    result.widths[w] = await page.evaluate(() => {
      const de = document.documentElement;
      const small = [...document.querySelectorAll("button,a,select,input,summary,[role=tab],[role=button]")].filter(el => { const r = el.getBoundingClientRect(); return r.width && r.height && (r.height < 40 || r.width < 40) && !el.closest(".stage"); }).length;
      return { scrollW: de.scrollWidth, clientW: de.clientWidth, over: de.scrollWidth - de.clientWidth, smallTargets: small };
    });
  }
  await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });
  await page.waitForTimeout(300);
  const res = await page.cdp("Page.printToPDF", { printBackground: true, preferCSSPageSize: true }, { timeout: 120000 });
  const buf = Buffer.from(res.data, "base64");
  await fs.writeFile(out + NAME + "_print.pdf", buf);
  result.pdfBytes = buf.length;
  await fs.writeFile(out + NAME + "_measure.json", JSON.stringify(result, null, 1));
  console.log(JSON.stringify({ base: result.base, pdf: buf.length, widths: result.widths,
    pages: Object.fromEntries(Object.entries(result.pages).map(([k, v]) => [k, v.shown ? { outside: v.outside, spill: v.spill, overlap: v.overlap, slots: v.slots, minFontPx: v.minFontPx } : "안 보임"])) }, null, 1));
} finally {
  console.log("space", task.spaceId); try { await task.finish({ keep: [] }); } catch (e) { console.log("finish 실패", String(e).slice(0, 200)); }
}
