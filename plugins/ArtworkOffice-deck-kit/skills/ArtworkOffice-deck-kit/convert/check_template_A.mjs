// 양식 A 템플릿을 실제 브라우저에서 열어 ① 요소 자리 · 크기 · 글자 크기 · 색을 재고 ② 360 · 768 · 1280 px 가로 넘침을 보고 ③ 인쇄 PDF 를 뽑는다
// 쓰는 법: ego-browser nodejs -e "globalThis.__OUT='<작업자료 폴더/>'; globalThis.__VER='V002'; await import('file:///<이 파일>')" — __VER 를 주지 않으면 V001
// 다른 양식은 globalThis.__FORM='B' 를 더함(파일 이름 · 출력 이름의 양식 글자가 바뀜) · 요소 찾아보기 쪽(무대 없는 쪽)은 요소 재기를 건너뛰고 이동 동작을 따로 본다
const fs = await import("node:fs/promises");
const out = globalThis.__OUT;
const MODE = globalThis.__MODE || "all";
const VER = globalThis.__VER || "V001";
const FORM = globalThis.__FORM || "A";
const task = await taskSpace("양식" + FORM + " 템플릿 확인 " + Date.now());
const page = task.page("p1");
const name = globalThis.__NAME || ("양식" + FORM + "_" + VER + ".html");   // 서버 기준 결과물 경로 — globalThis.__NAME 으로 줌
const url = "http://127.0.0.1:8795/" + encodeURI(name) + "?t=" + Date.now();
const result = { url: name, widths: {}, pages: {} };
try {
  await page.goto(url, { timeout: 30000 });
  await page.waitForFunction(() => Boolean(window.TemplateA), undefined, { timeout: 15000 });
  await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });
  await page.waitForTimeout(600);
  await page.evaluate(async () => { try { await document.fonts.ready; } catch (e) {} });
  result.base = await page.evaluate(() => ({
    title: document.title, pages: TemplateA.pages,
    reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
    fonts: ["태나다체", "Malgun Gothic", "함초롬바탕", "Batang", "Times New Roman", "Noto Sans KR", "Noto Serif KR"].map(f => f + ":" + document.fonts.check("700 20px '" + f + "'")),
  }));
  for (const id of result.base.pages) {
    await page.evaluate(id => TemplateA.show(id, false), id);
    await page.waitForTimeout(250);
    result.pages[id] = await page.evaluate(([id, FORM]) => {
      const stage = document.querySelector("#page-" + id + " .stage-fit > .stage");
      if (!stage) {
        // 요소 찾아보기 쪽 — 요소 칸 · 가는 길 · 없는 대상 · 표본 크기만
        const pn = document.querySelector("#page-" + id);
        const links = [...pn.querySelectorAll("a[data-go]")];
        return { find: true, stage: "없음", items: [], outside: [], clipped: [], slots: [], docEls: 0, cards: pn.querySelectorAll(".fi").length, links: links.length,
          missing: links.filter(a => !document.getElementById(a.dataset.el) || !document.getElementById("page-" + a.dataset.go)).map(a => a.dataset.el),
          noSample: pn.querySelectorAll(".fi__none").length, tableRows: pn.querySelectorAll("table.vals--find tr").length,
          samples: [...pn.querySelectorAll(".sample")].map(s => { const r = s.getBoundingClientRect(); return Math.round(r.width) + "x" + Math.round(r.height); }),
          sampleMaxH: Math.max(0, ...[...pn.querySelectorAll(".sample")].map(s => Math.round(s.getBoundingClientRect().height))) };
      }
      const sr = stage.getBoundingClientRect();
      const k = sr.width / 1920;
      const hex = c => { const m = (c || "").match(/[\d.]+/g); if (!m) return c; const a = m.length > 3 ? parseFloat(m[3]) : 1; return m.slice(0, 3).map(v => Math.round(parseFloat(v)).toString(16).padStart(2, "0")).join("").toUpperCase() + (a < 1 ? "@" + a : ""); };
      const items = [...stage.querySelectorAll("[data-m]")].map(el => {
        const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
        const cl = el.classList;
        const rule = cl.contains("abs") ? (cl.contains("vv") ? "vv" : cl.contains("vl") ? "vl" : cl.contains("vr") ? "vr" : cl.contains("v") ? "v" : cl.contains("g") ? "g" : "h") : "o";
        return {
          m: el.dataset.m, rule, b: el.dataset.b || el.dataset.o || "", gx: cs.getPropertyValue("--gx").trim(),
          x: (r.left - sr.left) / k, y: (r.top - sr.top) / k, w: r.width / k, h: r.height / k,
          pt: el.dataset.pt || "", fs: parseFloat(cs.fontSize), c: el.dataset.c || "", color: hex(cs.color), bg: el.dataset.bg || "", bgc: hex(cs.backgroundColor), bgi: cs.backgroundImage.slice(0, 60),
          ff: cs.fontFamily.slice(0, 50), fw: cs.fontWeight, lh: cs.lineHeight, ls: cs.letterSpacing,
        };
      });
      // 무대 밖으로 나간 글 · 넘친 한 줄 글
      const leaves = [...stage.querySelectorAll("*")].filter(el => !el.children.length && el.textContent.trim() && el.getClientRects().length);
      const outside = leaves.filter(el => { const r = el.getBoundingClientRect(); return r.left < sr.left - 1 || r.right > sr.right + 1 || r.top < sr.top - 1 || r.bottom > sr.bottom + 1; }).map(el => el.textContent.trim().slice(0, 24));
      const clipped = [...stage.querySelectorAll(FORM !== "A" ? "[data-m],[class^='" + FORM.toLowerCase() + "-'],[class*=' " + FORM.toLowerCase() + "-']" : ".a-td,.a-td2,.a-th,.a-label,.a-tab span,.a-numline,.a-rowtext,.a-title,.a-project,.a-cover-title,.a-cover-band,.a-logo-slot,.a-chip,.a-glabel,.a-gval,.a-boxhead,.a-navybox,.a-steppill,.a-step,.a-yearhead,.a-phase,.a-plate,.a-blist,.a-pill,.a-pill2,.a-titlebar,.a-index-item,.a-index-title,.a-part-title,.a-part-list,.a-part-project,.a-darkband,.a-redhead,.a-checkline,.a-midlist,.a-dotlist,.a-end-phrase,.a-end-thanks,.a-pic,.a-art--empty,.a-node,.a-pillhead,.a-syscell,.a-systag,.a-sysnode,.a-fxhead,.a-fxbody,.a-orangeband,.a-descband,.a-headarrow-t,.a-updown,.a-arrowhead,.a-sidelabel,.a-ycell,.a-catwords,.a-goalcard,.a-downlabel,.a-goalline,.a-olist,.a-headnote,.a-photocap,.a-labelnote,.a-colortag,.a-colortext,.a-stepchev,.a-stepbox,.a-bigline,.a-chevband,.a-colhead,.a-colcell,.a-headtext,.a-sidelist,.a-leadname,.a-leadval,.a-legend,.a-fhead,.a-ftable > *,.a-unit,.a-doc,.a-doctitle,.a-doctag,.a-docname,.a-doccap,.a-dtbl,.a-dbox")].filter(el => el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1).map(el => (el.className + "").slice(0, 30) + "|" + el.textContent.trim().slice(0, 18) + "|" + el.scrollWidth + ">" + el.clientWidth + "," + el.scrollHeight + ">" + el.clientHeight);
      const slots = [...stage.querySelectorAll("[data-art],[data-pic]")].map(el => { const r = el.getBoundingClientRect(); return { kind: el.dataset.art ? "art:" + el.dataset.art : "pic:" + el.dataset.pic, b: el.dataset.b, x: Math.round((r.left - sr.left) / k), y: Math.round((r.top - sr.top) / k), w: Math.round(r.width / k), h: Math.round(r.height / k), img: el.classList.contains("a-art--img") }; });
      void 0;
      const samples = [...document.querySelectorAll("#page-" + id + " .sample")].map(s => { const r = s.getBoundingClientRect(); return Math.round(r.width) + "x" + Math.round(r.height); });
      return { k, stage: Math.round(sr.width) + "x" + Math.round(sr.height), items, outside, clipped, slots, samples, docEls: document.querySelectorAll("#page-" + id + " .el").length };
    }, [id, FORM]);
  }
  if (MODE === "all") {
    for (const w of [360, 768, 1280]) {
      await page.cdp("Emulation.setDeviceMetricsOverride", { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 700 });
      await page.waitForTimeout(400);
      const per = {};
      for (const id of result.base.pages) {
        await page.evaluate(id => TemplateA.show(id, false), id);
        await page.waitForTimeout(200);
        per[id] = await page.evaluate(() => {
          const de = document.documentElement;
          const panel = document.querySelector(".panel.is-on");
          const wide = [...panel.querySelectorAll("*")].filter(el => !el.closest(".stage") && !el.closest(".sample-wrap") && !el.closest(".tbl-scroll") && !el.closest("pre") && el.getBoundingClientRect().right > innerWidth + 1).map(el => el.tagName + "." + (el.className + "").slice(0, 20)).slice(0, 5);
          const body = parseFloat(getComputedStyle(panel.querySelector(".el dd") || panel.querySelector(".fi__what") || document.body).fontSize);
          const smallText = [...panel.querySelectorAll(".doc *")].filter(el => !el.closest(".stage") && !el.children.length && el.textContent.trim() && parseFloat(getComputedStyle(el).fontSize) < 14).length;
          const btn = [...document.querySelectorAll(".menu button,.menu-groups button,.tool,details.code summary,a[data-go],.el-back")].filter(b => b.getClientRects().length).map(b => Math.round(b.getBoundingClientRect().height));
          const sf = panel.querySelector(".stage-fit");
          const st = sf ? sf.getBoundingClientRect() : { width: 0, height: 0 };
          const mn = document.querySelector(".menu"), on = mn.querySelector("button.is-on,button[aria-selected='true']"), mr = mn.getBoundingClientRect(), or = on ? on.getBoundingClientRect() : null;
          const gr = document.querySelector(".menu-groups");
          const menu = { n: mn.querySelectorAll("button").length, shown: [...mn.querySelectorAll("button")].filter(b => b.getClientRects().length).length, groups: gr ? { n: gr.querySelectorAll("button").length, scrollW: gr.scrollWidth, clientW: gr.clientWidth } : null, scrollW: mn.scrollWidth, clientW: mn.clientWidth, h: Math.round(mr.height), right: Math.round(mr.right), onVisible: or ? (or.left >= mr.left - 1 && or.right <= mr.right + 1) : null };
          return { scrollW: de.scrollWidth, clientW: de.clientWidth, overflow: de.scrollWidth > de.clientWidth, wide, body, smallText, minBtn: Math.min(...btn), stage: Math.round(st.width) + "x" + Math.round(st.height), menu };
        });
      }
      result.widths[w] = per;
    }
    // 요소 찾아보기 — 가는 길을 모두 눌러 그 쪽의 그 꼭지가 보이는지, 돌아가기 단추로 그 칸에 돌아오는지(1280 · 360 px)
    const finders = result.base.pages.filter(id => result.pages[id].find);
    result.finder = {};
    for (const w of finders.length ? [1280, 360] : []) {
      await page.cdp("Emulation.setDeviceMetricsOverride", { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 700 });
      await page.waitForTimeout(400);
      const sum = { links: 0, ok: 0, backOk: 0, bad: [] };
      for (const id of finders) {
        const n = await page.evaluate(id => { TemplateA.show(id, false); return document.querySelectorAll("#page-" + id + " a[data-go]").length; }, id);
        for (let i = 0; i < n; i++) {
          const r = await page.evaluate(async ([id, i]) => {
            const wait = () => new Promise(res => setTimeout(res, 90));   // 화면이 가려진 작업 공간에서는 requestAnimationFrame 이 1초에 한 번쯤만 돎
            TemplateA.show(id, false);
            const a = document.querySelectorAll("#page-" + id + " a[data-go]")[i];
            a.click();
            await wait();
            const el = document.getElementById(a.dataset.el), on = document.querySelector(".panel.is-on");
            const head = document.querySelector(".shell-head").getBoundingClientRect().bottom;
            const er = el ? el.getBoundingClientRect() : null;
            const back = el ? el.querySelector(".el-back") : null;
            const go = Boolean(el) && on.id === "page-" + a.dataset.go && el.classList.contains("is-target") && er.top >= head - 2 && er.top < innerHeight - 40 && Boolean(back)
              && document.querySelector(".menu [aria-selected=true]").dataset.page === a.dataset.go;
            let backOk = false, why = "";
            if (back) {
              const bh = Math.round(back.getBoundingClientRect().height);
              back.click();
              await wait();
              const on2 = document.querySelector(".panel.is-on");
              const card = a.dataset.card ? document.getElementById(a.dataset.card) : a;
              const cr = card.getBoundingClientRect();
              backOk = on2.id === "page-" + id && cr.bottom > head && cr.top < innerHeight && !document.querySelector(".el-back") && bh >= 40;
              if (!backOk) why = "돌아가기 " + on2.id + " " + Math.round(cr.top) + " " + bh;
            }
            return { go, backOk, what: a.dataset.el, why: go ? why : "가는 길 " + (on ? on.id : "") + " " + (er ? Math.round(er.top) : "없음") + " 머리 " + Math.round(head) };
          }, [id, i]);
          sum.links++; if (r.go) sum.ok++; if (r.backOk) sum.backOk++;
          if (!r.go || !r.backOk) sum.bad.push(id + ":" + r.what + ":" + r.why);
        }
      }
      result.finder[w] = sum;
    }
    // 넓은 화면에서 메뉴 탭이 몇 줄로 접히는지
    result.menuRows = {};
    for (const w of [900, 1024, 1280, 1600, 1920]) {
      await page.cdp("Emulation.setDeviceMetricsOverride", { width: w, height: 1000, deviceScaleFactor: 1, mobile: false });
      await page.waitForTimeout(300);
      // 묶음 단추가 있는 판은 묶음마다 눌러 보고, 보이는 단추만 센다(메뉴 줄 수 = 묶음 단추 줄 + 그 묶음의 쪽 단추 줄)
      result.menuRows[w] = await page.evaluate(() => {
        const mn = document.querySelector(".menu"), gbs = [...document.querySelectorAll(".menu-groups button")];
        const rowsOf = list => new Set(list.map(b => Math.round(b.getBoundingClientRect().top))).size;
        const measure = () => { const bs = [...document.querySelectorAll(".menu button")].filter(b => b.getClientRects().length); return { shown: bs.length, rows: rowsOf(bs), minH: Math.min(...bs.map(b => Math.round(b.getBoundingClientRect().height))), menuScroll: mn.scrollWidth > mn.clientWidth + 1 }; };
        const all = document.querySelectorAll(".menu button").length;
        if (!gbs.length) return { n: all, ...measure(), pageOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth };
        const per = gbs.map(g => { g.click(); const pressed = gbs.filter(x => x.getAttribute("aria-pressed") === "true").length; return { g: g.textContent.trim(), pressed, ...measure() }; });
        gbs[0].click();
        const groupRows = rowsOf(gbs);
        return { n: all, groupRows, groupMinH: Math.min(...gbs.map(b => Math.round(b.getBoundingClientRect().height))), rows: groupRows + Math.max(...per.map(p => p.rows)), per, pageOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth };
      });
    }
  }
  await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });
  await page.waitForTimeout(300);
  const res = await page.cdp("Page.printToPDF", { printBackground: true, preferCSSPageSize: true }, { timeout: 90000 });
  const buf = Buffer.from(res.data, "base64");
  await fs.writeFile(out + "print_" + FORM + "_" + VER + ".pdf", buf);
  result.pdfBytes = buf.length;
  await fs.writeFile(out + "measure_" + FORM + "_" + VER + ".json", JSON.stringify(result, null, 1));
  console.log(JSON.stringify({ base: result.base, pdf: buf.length, finder: result.finder, menuRows: result.menuRows, widths: result.widths, pages: Object.fromEntries(Object.entries(result.pages).map(([k, v]) => [k, { stage: v.stage, n: v.items.length, outside: v.outside, clipped: v.clipped, samples: v.samples, docEls: v.docEls }])) }, null, 1));
} finally {
  console.log("space", task.spaceId); try { await task.finish({ keep: [] }); } catch (e) { console.log("finish 실패", String(e).slice(0, 200)); }
}
