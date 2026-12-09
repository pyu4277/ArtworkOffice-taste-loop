// 템플릿의 「설명 쪽」(무대 아래의 요소 설명 · 견본 · HTML 보기)과 요소 찾아보기를 화면 꼴 그대로 PDF 로 뽑는다
//   — 인쇄 PDF(check_template_A.mjs)는 무대만 담아, 견본이 비거나 HTML 보기 글이 안 보이는 흠을 놓쳤다(2026-11-22). 설명 쪽은 이 도구로 뽑아 그림으로 본다
// 쓰는 법: ego-browser nodejs -e "globalThis.__OUT='<작업자료 폴더/>'; globalThis.__VER='V009'; globalThis.__PAGES=['A06','F2']; await import('file:///<이 파일>')"
//   다른 양식은 globalThis.__FORM='B' · __PAGES 를 주지 않으면 모든 쪽 · 결과 = <OUT>doc_<양식>_<판>_<쪽>.pdf 와 doc_<양식>_<판>.json(쪽마다 견본 수 · 빈 견본 · HTML 보기 글 색)
const fs = await import("node:fs/promises");
const out = globalThis.__OUT;
const VER = globalThis.__VER || "V001";
const FORM = globalThis.__FORM || "A";
const task = await taskSpace("양식" + FORM + " 설명 쪽 확인 " + Date.now());
const page = task.page("p1");
const name = globalThis.__NAME || ("양식" + FORM + "_" + VER + ".html");   // 서버 기준 결과물 경로 — globalThis.__NAME 으로 줌
const url = "http://127.0.0.1:8795/" + encodeURI(name) + "?t=" + Date.now();
const report = {};
try {
  await page.goto(url, { timeout: 30000 });
  await page.waitForFunction(() => Boolean(window.TemplateA), undefined, { timeout: 15000 });
  await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await page.cdp("Emulation.setEmulatedMedia", { media: "screen" });
  await page.waitForTimeout(500);
  await page.evaluate(async () => { try { await document.fonts.ready; } catch (e) {} });
  const all = await page.evaluate(() => TemplateA.pages);
  const want = globalThis.__PAGES && globalThis.__PAGES.length ? globalThis.__PAGES : all;
  for (const id of want) {
    if (!all.includes(id)) { report[id] = { error: "없는 쪽" }; continue; }
    await page.evaluate(id => TemplateA.show(id, false), id);
    await page.waitForTimeout(300);
    report[id] = await page.evaluate(id => {
      const pn = document.querySelector("#page-" + id);
      pn.querySelectorAll("details.code").forEach(d => { d.open = true; });
      window.dispatchEvent(new Event("resize"));
      // 견본이 「비었는지」 — 견본 안에서 보이는 것(크기가 있고 칠 · 글 · 테두리가 있는 요소)의 수, SVG 채움이 url(#…) 인데 그 정의가 지금 숨은 곳에 있는지
      const samples = [...pn.querySelectorAll(".sample")].map((s, i) => {
        const r = s.getBoundingClientRect();
        const els = [...s.querySelectorAll(".stage *")];
        const seen = els.filter(e => { const b = e.getBoundingClientRect(); return b.width > 1 && b.height > 1 && b.right > r.left && b.left < r.right && b.bottom > r.top && b.top < r.bottom; }).length;
        const badFill = [];
        s.querySelectorAll("[fill^='url('],[stroke^='url('],[marker-end^='url('],[filter^='url('],[clip-path^='url('],[mask^='url(']").forEach(e => {
          for (const a of ["fill", "stroke", "marker-end", "filter", "clip-path", "mask"]) {
            const v = e.getAttribute(a); const m = v && v.match(/url\(#([^)]+)\)/);
            if (!m) continue;
            const t = document.getElementById(m[1]);
            if (!t) badFill.push(m[1] + ":없음");
            else if (!s.contains(t)) badFill.push(m[1] + ":견본 밖");
            else if (document.querySelectorAll("[id='" + m[1] + "']").length > 1) badFill.push(m[1] + ":여럿");
          }
        });
        return { i, size: Math.round(r.width) + "x" + Math.round(r.height), seen, badFill: [...new Set(badFill)] };
      });
      const stage = pn.querySelector(".stage-fit > .stage");
      const stageBad = [];
      if (stage) stage.querySelectorAll("[fill^='url('],[stroke^='url('],[marker-end^='url(']").forEach(e => {
        for (const a of ["fill", "stroke", "marker-end"]) {
          const v = e.getAttribute(a); const m = v && v.match(/url\(#([^)]+)\)/);
          if (!m) continue;
          const t = document.getElementById(m[1]);
          if (!t || !stage.contains(t)) stageBad.push(m[1]);
        }
      });
      const codes = [...pn.querySelectorAll("details.code pre code")].map(c => { const cs = getComputedStyle(c), ps = getComputedStyle(c.parentElement); return cs.color + " / " + cs.backgroundColor + " / 판 " + ps.backgroundColor; });
      return { samples: samples.length, empty: samples.filter(s => s.seen === 0).map(s => s.i), badFill: samples.filter(s => s.badFill.length), stageBad: [...new Set(stageBad)], codes: codes.length, codeStyle: [...new Set(codes)],
        height: Math.round(document.documentElement.scrollHeight) };
    }, id);
    if (globalThis.__NOPDF && !globalThis.__NOPDF.includes(id)) continue;      // __NOPDF = PDF 를 뽑을 쪽만 적은 목록(빈 목록이면 재기만)
    await page.waitForTimeout(400);
    const res = await page.cdp("Page.printToPDF", { printBackground: true, preferCSSPageSize: true }, { timeout: 90000 });
    await fs.writeFile(out + "doc_" + FORM + "_" + VER + "_" + id + ".pdf", Buffer.from(res.data, "base64"));
  }
  await fs.writeFile(out + "doc_" + FORM + "_" + VER + ".json", JSON.stringify(report, null, 1));
  console.log(JSON.stringify(Object.fromEntries(Object.entries(report).map(([k, v]) => [k, v.error || { 견본: v.samples, 빈견본: v.empty, 채움문제: v.badFill, 무대채움문제: v.stageBad, HTML보기: v.codes, 글색: v.codeStyle }]))));
} finally {
  console.log("space", task.spaceId); try { await task.finish({ keep: [] }); } catch (e) { console.log("finish 실패", String(e).slice(0, 200)); }
}
