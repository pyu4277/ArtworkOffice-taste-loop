#!/usr/bin/env node
// 동작·보안 회귀 검사. 실제 배치와 글꼴은 브라우저에서 별도 확인
'use strict';
const fs=require('fs');
// Run this probe in a real browser at 1280 first, then at 360/768/900/901.
// jsdom has no layout engine; its zero dimensions are never layout evidence.
async function layoutProbe(baseline){
 const K=window.TPLKIT;await K.assetsReady;await document.fonts.ready;
 const result={width:innerWidth,pages:[],failures:[]};
 const viewport=document.querySelector('meta[name="viewport"]')?.content||'';
 if(!/width=device-width/.test(viewport)||/user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=/.test(viewport))result.failures.push('viewport zoom');
 for(let i=0;i<K.pages().length;i++){
  K.go(i,false);
  const pg=document.querySelector('#stage .pg, #stage .cv, #stage .sec, #stage .end'),stage=document.querySelector('#stage');
  const nodes=[pg,...pg.querySelectorAll('*')];
  const row={id:K.pages()[i][0],width:stage.clientWidth,height:pg.clientHeight,scrollHeight:pg.scrollHeight,
   overflow:nodes.filter(e=>e.clientHeight>0&&/auto|scroll/.test(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight).map(e=>({tag:e.tagName,cls:e.className,extra:e.scrollHeight-e.clientHeight})),
   fonts:nodes.filter(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())).map(e=>parseFloat(getComputedStyle(e).fontSize)),
   body:parseFloat(getComputedStyle(pg.querySelector('.bd')||pg).fontSize)};
  if(row.scrollHeight>row.height||pg.scrollWidth>pg.clientWidth)result.failures.push(row.id+': page overflow');
  const prior=baseline?.pages.find(p=>p.id===row.id);
  if(prior){
   if(!prior.overflow.length&&row.overflow.length)result.failures.push(row.id+': inner overflow');
   if(row.fonts.length!==prior.fonts.length||row.fonts.some((f,j)=>Math.abs(f/row.width-prior.fonts[j]/prior.width)>.00015))result.failures.push(row.id+': font ratio');
  }
  const list=pg.querySelector('.qna-list');if(list&&list.scrollHeight>list.clientHeight+1&&!pg.classList.contains('qna-reader'))result.failures.push(row.id+': Q&A overflow');
  if(pg.classList.contains('qna-reader')&&(!list||[...pg.children].some(e=>(e.scrollHeight>e.clientHeight||e.scrollWidth>e.clientWidth)&&(e.tabIndex!==0||e.getAttribute('role')!=='region'))||parseFloat(getComputedStyle(list).fontSize)<=0))result.failures.push(row.id+': Q&A reader inaccessible');
  result.pages.push(row);
 }
 result.horizontalOverflow=Math.max(0,document.documentElement.scrollWidth-document.documentElement.clientWidth);
 if(result.horizontalOverflow)result.failures.push('document horizontal overflow');
 result.smallControls=[...document.querySelectorAll('button,select,input,textarea,summary,.chk label')].filter(e=>!e.closest('.pg')&&!e.matches('input[type=checkbox]')&&e.getClientRects().length&&e.getBoundingClientRect().height<39.9).map(e=>e.id||e.className||e.tagName);
 if(result.smallControls.length)result.failures.push('UI target height');
 result.smallUIText=[...document.querySelectorAll('body *')].filter(e=>!e.closest('#stage,#printarea')&&e.getClientRects().length&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&parseFloat(getComputedStyle(e).fontSize)<13.9).map(e=>e.className||e.tagName);
 if(result.smallUIText.length)result.failures.push('UI text size');
 return result;
}
if(process.argv[2]==='--layout-probe'){console.log('('+layoutProbe.toString()+')');process.exit(0);}
let JSDOM,VirtualConsole;
try{({JSDOM,VirtualConsole}=require('jsdom'));}catch(e){console.error('jsdom 없음 — 시험 못 함');process.exit(2);}
if(!process.argv[2]){console.error('사용법: node check_kit.js <양식.html>');process.exit(1);}
const html=fs.readFileSync(process.argv[2],'utf8'),errors=[];
let fails=0;
const ok=(c,m)=>{console.log((c?'OK   ':'FAIL ')+m);if(!c)fails++;};
const wait=()=>new Promise(r=>setTimeout(r,40));
// jsdom에 없는 IndexedDB의 비동기 요청과 트랜잭션을 재현하는 저장 대역
function memoryDB(options={}){
 const keyOf=k=>Array.isArray(k)?JSON.stringify(k):k;
 const records=new class extends Map{get(k){return super.get(keyOf(k));}set(k,v){return super.set(keyOf(k),v);}has(k){return super.has(keyOf(k));}delete(k){return super.delete(keyOf(k));}}(),clone=x=>x===undefined?undefined:JSON.parse(JSON.stringify(x));
 let tail=Promise.resolve();
 const db={objectStoreNames:{contains:()=>true},createObjectStore(){},close(){},transaction(){
  const tx={};let pending=0,failed=false,dirty=false,release,backup;
  const ready=tail;tail=new Promise(r=>release=r);
  ready.then(()=>{backup=new Map(records);});
  const fail=e=>{if(failed)return;failed=true;if(dirty){records.clear();for(const [k,v]of backup)records.set(k,v);}tx.error=e;if(tx.onerror)tx.onerror({target:tx});release();};
  tx.abort=()=>fail(new Error('Transaction aborted'));
  const req=(action,delay=0)=>{const r={};pending++;ready.then(()=>setTimeout(()=>{if(failed)return;try{r.result=action();if(r.onsuccess)r.onsuccess({target:r});if(!--pending)setTimeout(()=>{if(!failed){if(tx.oncomplete)tx.oncomplete();release();}},0);}catch(e){pending--;r.error=e;if(r.onerror)r.onerror({target:r});fail(e);}},delay));return r;};
  tx.objectStore=()=>({put:(v,k)=>req(()=>{if(options.failWrites)throw new Error('IndexedDB write failed');dirty=true;records.set(k,clone(v));return k;},options.writeDelay||0),get:k=>req(()=>{if(options.beforeRead)options.beforeRead(k,records);return clone(records.get(k));},options.readDelay||0),delete:k=>req(()=>{if(options.failDeletes||options.failOverlayDeletes&&Array.isArray(k))throw new Error('IndexedDB delete failed');dirty=true;const result=records.delete(k);if(options.afterDelete)options.afterDelete(k,records);return result;}),clear:()=>req(()=>{dirty=true;records.clear();})});return tx;
 }};
 return{records,open(){const r={};setTimeout(()=>{r.result=db;if(r.onupgradeneeded)r.onupgradeneeded({target:r});if(r.onsuccess)r.onsuccess({target:r});},0);return r;}};
}
const idb=memoryDB(),vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
function create(saved,options={}){return new JSDOM(options.html||html,{url:'https://kit.test/',runScripts:'dangerously',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){options.beforeParse?.(w);if(options.shared)Object.defineProperty(w,'localStorage',{value:options.shared});if(options.db!==null)w.indexedDB=options.db||idb;if(options.now){const NativeDate=w.Date;w.Date=class extends NativeDate{constructor(...args){super(...(args.length?args:[options.now]));}static now(){return new NativeDate(options.now).getTime();}};}w.HTMLCanvasElement.prototype.getContext=()=>({font:'',measureText:s=>({width:String(s).length*10})});if(saved)for(const[k,v]of Object.entries(saved))w.localStorage.setItem(k,v);}});}
const storage=w=>Object.fromEntries(Array.from({length:w.localStorage.length},(_,i)=>{const k=w.localStorage.key(i);return[k,w.localStorage.getItem(k)];}));
const specHTML=(spec,source=html)=>source.replace(/(<script\b[^>]*\bid="spec"[^>]*>)[\s\S]*?(<\/script>)/,(_,a,b)=>a+JSON.stringify(spec).replace(/</g,'\\u003c')+b);
// 저장 소유와 비동기 복원 회귀 검사
const storageSpec={id:'Storage',name:'Storage fixture',storage_namespace:'owned',storage_legacy_keys:['tplkit:Storage'],content:{project:'Fixture'}},storageKey='tplkit:Storage:owned',storageOld='tplkit:Storage',storageImage='data:image/png;base64,AAAA';
function storageWindow(source,record,options={}){return create(record,{...options,html:specHTML(storageSpec,source)});}
function sharedSettings(){
 const records=new Map();return {get length(){return records.size;},key:i=>[...records.keys()][i],getItem:k=>records.get(k)??null,setItem:(k,v)=>records.set(k,String(v)),removeItem:k=>records.delete(k)};
}
const storageCases={
 async unavailableJournal(source){
  const db=memoryDB({beforeRead(key){if(Array.isArray(key))throw Error('Journal unavailable');}});
  db.records.set(storageKey,{storage_owner:storageKey,logo:storageImage});
  const saved=JSON.stringify({storage_owner:storageKey,hasAssets:true,assetOverlay:true});
  const x=storageWindow(source,{[storageKey]:saved},{db});
  try{
   const w=x.window,k=w.TPLKIT;await k.assetsReady;await k.save();
   return !!w.document.getElementById('discard-assets')&&JSON.parse(w.localStorage.getItem(storageKey)).assetOverlay===true;
  }finally{x.window.close();}
 },
 async pendingJournalFlag(source){
  const db=memoryDB({readDelay:80});
  db.records.set(storageKey,{storage_owner:storageKey,logo:storageImage});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})},{db});
  try{
   const k=x.window.TPLKIT,saving=k.save();
   const pending=JSON.parse(x.window.localStorage.getItem(storageKey));
   await saving;
   return pending.assetOverlay===true;
  }finally{x.window.close();}
 },
 async uploadStartsAfterRestore(source){
  const db=memoryDB({readDelay:80});
  db.records.set(storageKey,{storage_owner:storageKey,logo:storageImage});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),w=x.window;
  try{
   let reads=0;
   w.FileReader=class{readAsDataURL(){reads++;this.result=storageImage;this.onload();}};
   const input=w.document.querySelector('details[data-g="assets"] input[type="file"]');
   Object.defineProperty(input,'files',{value:[{}]});
   const upload=input.onchange(),early=reads;
   await upload;await w.TPLKIT.save();
   return early===0&&reads===1;
  }finally{w.close();}
 },
 async contentAfterConcurrentSave(source){
  const shared=sharedSettings(),x=storageWindow(source,null,{shared});
  try{
   const k=x.window.TPLKIT;await k.assetsReady;await k.save();
   const remote=JSON.parse(shared.getItem(storageKey));
   remote.content.title=123;remote.content.sections=null;
   shared.setItem(storageKey,JSON.stringify(remote));
   k.content().subtitle='Current local subtitle';await k.save();
   const content=JSON.parse(shared.getItem(storageKey)).content;
   return content.title==='123'&&Array.isArray(content.sections)&&content.subtitle==='Current local subtitle';
  }finally{x.window.close();}
 },
 async committedImageBaseline(source){
  const db=memoryDB(),x=storageWindow(source,null,{db});
  try{
   const k=x.window.TPLKIT;await k.assetsReady;
   k.state().assets.logo=storageImage;await k.save();
   const newer='data:image/png;base64,BBBB';
   db.records.set(storageKey,{storage_owner:storageKey,logo:newer});
   k.content().title='Text only';await k.save();
   return db.records.get(storageKey)?.logo===newer;
  }finally{x.window.close();}
 },
 async mergedPageIdentity(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{const ak=a.window.TPLKIT,bk=b.window.TPLKIT,d=b.window.document;await Promise.all([ak.assetsReady,bk.assetsReady]);
   bk.state().pages.end={wm_text:'Keep end'};await bk.save();
   bk.go(bk.pages().findIndex(p=>p[0]==='end'));
   const input=d.querySelector('[data-k="wm_text"]');input.focus();input.value='Draft';input.setSelectionRange(1,3);
   ak.go(ak.pages().findIndex(p=>p[0]==='end'));ak.setVal('end_split','separate',true);await ak.save();await bk.save();
   const current=()=>bk.pages()[Number(d.querySelector('#pagesel').value)][0];
   if(current()!=='end'||d.activeElement!==input||!input.isConnected||input.value!=='Draft'||input.selectionStart!==1||input.selectionEnd!==3)return false;
   bk.go(bk.pages().findIndex(p=>p[0]==='qna'));bk.setVal('wm_text','Clear Q&A',true);await bk.save();
   d.querySelector('[data-page-reset]').click();await bk.save();
   const stored=JSON.parse(shared.getItem(storageKey));
   if(stored.pages.qna||stored.pages.end?.wm_text!=='Keep end'||stored.pages.end?.end_split!=='separate')return false;
   ak.setVal('end_split','together',true);await ak.save();await bk.save();
   return Number(d.querySelector('#pagesel').value)===0&&!bk.pages().some(p=>p[0]==='qna');
  }finally{a.window.close();b.window.close();}
 },
 async currentPageActions(source){
  source=source.replace('editHint();save();','editHint();');
  const x=storageWindow(source,null,{db:memoryDB()});
  try{const k=x.window.TPLKIT,d=x.window.document;await k.assetsReady;
   k.state().pages.end={wm_text:'Keep end'};k.state().pages.body={wm_text:'Clear body'};
   k.go(k.pages().findIndex(p=>p[0]==='end'));
   const reset=d.querySelector('[data-page-reset]'),color=d.querySelector('input[type="color"]');
   [...d.querySelectorAll('.scope button')].find(b=>b.textContent==='이 쪽만').click();
   const localText=d.querySelector('[data-k="wm_text"]'),preset=d.querySelector('[data-group="type"][data-preset="rich"]');
   k.go(k.pages().findIndex(p=>p[0]==='body'),false);
   localText.value='Body edited';localText.dispatchEvent(new x.window.Event('change'));await k.save();
   if(k.state().pages.body?.wm_text!=='Body edited'||k.state().pages.end?.wm_text!=='Keep end')return false;
   color.value='#123456';color.dispatchEvent(new x.window.Event('input'));await k.save();
   if(k.state().pages.body?.colors?.[color.dataset.k]!=='#123456'||k.state().pages.end?.colors)return false;
   if(preset){preset.click();await k.save();}
   reset.click();await k.save();
   return !k.state().pages.body&&k.state().pages.end?.wm_text==='Keep end';
  }finally{x.window.close();}
 },
 async mergedResetAvailability(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{const ak=a.window.TPLKIT,bk=b.window.TPLKIT,d=b.window.document;await Promise.all([ak.assetsReady,bk.assetsReady]);
   bk.go(bk.pages().findIndex(p=>p[0]==='end'));const reset=d.querySelector('[data-page-reset]');
   if(!reset?.hidden)return false;
   ak.state().pages.end={wm_text:'Remote override'};await ak.save();await bk.save();
   if(reset.hidden||!reset.textContent.endsWith('(1)'))return false;
   delete ak.state().pages.end;await ak.save();await bk.save();
   return reset.hidden&&reset.isConnected;
  }finally{a.window.close();b.window.close();}
 },
 async mergedBaseline(source){
  source=source.replace('editHint();save();','editHint();').replace('window.TPLKIT = {','window.TPLKIT = {storeSettings,');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{const ak=a.window.TPLKIT,bk=b.window.TPLKIT;await Promise.all([ak.assetsReady,bk.assetsReady]);
   ak.content().title='First title';ak.storeSettings(ak.exportObj(false));bk.content().subtitle='Subtitle';bk.storeSettings(bk.exportObj(false));
   ak.content().title='Second title';ak.storeSettings(ak.exportObj(false));bk.storeSettings(bk.exportObj(false));
   return bk.content().title==='Second title'&&JSON.parse(shared.getItem(storageKey)).content.title==='Second title';
  }finally{a.window.close();b.window.close();}
 },
 async mergedView(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{const ak=a.window.TPLKIT,bk=b.window.TPLKIT,d=b.window.document;await Promise.all([ak.assetsReady,bk.assetsReady]);
   bk.go(bk.pages().findIndex(p=>p[0]==='cover'));
   const input=d.querySelector('[data-k="wm_text"]');input.focus();input.value='Unfinished draft';input.setSelectionRange(2,7);
   ak.content().title='Remote title';await ak.save();bk.content().subtitle='Local subtitle';await bk.save();
   if(bk.exportObj(false).content.title!=='Remote title'||!d.querySelector('#stage').textContent.includes('Remote title')||d.querySelector('[data-content="title"]').value!=='Remote title')return false;
   if(d.activeElement!==input||!input.isConnected||input.value!=='Unfinished draft'||input.selectionStart!==2||input.selectionEnd!==7)return false;
   ak.state().base.aux_use=['table'];await ak.save();await bk.save();
   const choices=[...d.querySelectorAll('input[data-k="aux_use"]')];
   const remoteChoice=choices[0].dataset.choice;ak.state().base.aux_use=[remoteChoice];await ak.save();await bk.save();
   if(!choices[0].checked)return false;
   choices[1].click();await bk.save();if(!bk.state().base.aux_use.includes(remoteChoice))return false;
   ak.content().title='New remote title';await ak.save();await bk.save();
   return bk.content().title==='New remote title'&&JSON.parse(shared.getItem(storageKey)).content.subtitle==='Local subtitle';
  }finally{a.window.close();b.window.close();}
 },
 async mergedRules(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{const ak=a.window.TPLKIT,bk=b.window.TPLKIT;await Promise.all([ak.assetsReady,bk.assetsReady]);
   ak.state().base.mode='light';ak.state().base.end='both';await ak.save();await bk.save();
   ak.setVal('mode','dark');await ak.save();bk.setVal('end','light');bk.state().pages.end={end:'light'};await bk.save();
   const stored=JSON.parse(shared.getItem(storageKey));
   if(bk.violated(stored.base).length||Object.values(stored.pages).some(p=>bk.violated({...stored.base,...p}).length))return false;
   if(JSON.stringify(stored.base)!==JSON.stringify(bk.state().base)||b.window.document.querySelector('select[data-k="end"]').value!==stored.base.end)return false;
   const c=storageWindow(source,null,{shared,db});try{await c.window.TPLKIT.assetsReady;return JSON.stringify(c.window.TPLKIT.state().base)===JSON.stringify(stored.base)&&JSON.stringify(c.window.TPLKIT.state().pages)===JSON.stringify(stored.pages);}finally{c.window.close();}
  }finally{a.window.close();b.window.close();}
 },
 async colorBundle(source){
  source=source.replace('editHint();save();','editHint();');
  for(const reverse of [false,true]){
   const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
   try{const ak=a.window.TPLKIT,bk=b.window.TPLKIT;await Promise.all([ak.assetsReady,bk.assetsReady]);
    ak.state().palette=2;ak.setColors(ak.palettes[2]);bk.setColors({a:'#123456'});
    const bundle=s=>JSON.stringify([s.palette,...ak.keyColors.map(([key])=>s.colors[key])]);
    const winner=reverse?ak:bk,loser=reverse?bk:ak,expected=bundle(winner.state());
    await loser.save();await winner.save();const record=JSON.parse(shared.getItem(storageKey));
    if(bundle(record)!==expected||bundle(winner.state())!==expected)return false;
    await loser.save();if(bundle(loser.state())!==expected)return false;
   }finally{a.window.close();b.window.close();}
  }return true;
 },
 async restoringSettingsMerge(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db});let b,c;
  try{const ak=a.window.TPLKIT;await ak.assetsReady;ak.state().assets.logo=storageImage;await ak.save();
   const slow=memoryDB({readDelay:100});slow.records.set(storageKey,db.records.get(storageKey));
   b=storageWindow(source,null,{shared,db:slow});const bk=b.window.TPLKIT;
   ak.content().title='Title during restore';await ak.save();
   bk.content().subtitle='Subtitle during restore';const pending=bk.save();
   const immediate=JSON.parse(shared.getItem(storageKey));if(immediate.content.title!=='Title during restore'||!immediate.hasAssets)return false;
   await pending;c=storageWindow(source,null,{shared,db:slow});await c.window.TPLKIT.assetsReady;
   return c.window.TPLKIT.content().title==='Title during restore'&&c.window.TPLKIT.content().subtitle==='Subtitle during restore'&&c.window.TPLKIT.state().assets.logo===storageImage;
  }finally{a.window.close();if(b)b.window.close();if(c)c.window.close();}
 },

 async settingsMapKeys(source){
  source=source.replace('window.TPLKIT = {','window.TPLKIT = {mergeSettings,');
  const x=storageWindow(source,null);
  try{await x.window.TPLKIT.assetsReady;const result=x.window.TPLKIT.mergeSettings({},JSON.parse('{"constructor":"changed","prototype":"changed","__proto__":{"changed":true},"wm_text":"valid"}'),{});
   return result.wm_text==='valid'&&!Object.hasOwn(result,'constructor')&&!Object.hasOwn(result,'prototype')&&!result.changed;
  }finally{x.window.close();}
 },
 async sequentialSettings(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);
   const ak=a.window.TPLKIT,bk=b.window.TPLKIT;
   // B is already typing before A writes; there is deliberately no storage event.
   bk.content().subtitle='Draft subtitle';bk.state().pages.body={bw:'900'};
   await storagePick(b.window,'bg_img','data:image/png;base64,BBBB');
   ak.content().title='First title';ak.state().base.wm_text='First setting';ak.state().pages.body={hw:'900'};ak.state().colors.p='#123456';
   await storagePick(a.window,'logo',storageImage);await ak.save();
   if(bk.content().subtitle!=='Draft subtitle'||bk.state().assets.bg_img!=='data:image/png;base64,BBBB')return false;
   await bk.save();await ak.save();await bk.save();
   const c=storageWindow(source,null,{shared,db});try{await c.window.TPLKIT.assetsReady;const k=c.window.TPLKIT,s=k.state();
    if(k.content().title!=='First title'||k.content().subtitle!=='Draft subtitle'||s.base.wm_text!=='First setting'||s.pages.body.hw!=='900'||s.pages.body.bw!=='900'||s.colors.p!=='#123456'||s.assets.logo!==storageImage||s.assets.bg_img!=='data:image/png;base64,BBBB')return false;
   }finally{c.window.close();}
   // A deletion of one override preserves the other window's neighboring override.
   delete bk.state().pages.body.bw;await bk.save();
   return JSON.parse(shared.getItem(storageKey)).pages.body.hw==='900'&&!Object.hasOwn(JSON.parse(shared.getItem(storageKey)).pages.body,'bw');
  }finally{a.window.close();b.window.close();}
 },
 async settingsReplacement(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db}),b=storageWindow(source,null,{shared,db});
  try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);
   a.window.TPLKIT.content().title='Remote title';await a.window.TPLKIT.save();
   b.window.TPLKIT.load(null);await b.window.TPLKIT.save();
   if(JSON.parse(shared.getItem(storageKey)).content.title==='Remote title')return false;
   a.window.TPLKIT.content().subtitle='Remote subtitle';await a.window.TPLKIT.save();
   b.window.TPLKIT.load({content:{title:'Imported title'}});await b.window.TPLKIT.save();
   const result=JSON.parse(shared.getItem(storageKey));return result.content.title==='Imported title'&&result.content.subtitle!=='Remote subtitle';
  }finally{a.window.close();b.window.close();}
 },
 async settingsWriteRetry(source){
  source=source.replace('editHint();save();','editHint();');
  const shared=sharedSettings(),db=memoryDB(),a=storageWindow(source,null,{shared,db});
  try{await a.window.TPLKIT.assetsReady;await a.window.TPLKIT.save();a.window.TPLKIT.content().title='Retry title';
   const native=shared.setItem;shared.setItem=()=>{throw Error('Quota');};await a.window.TPLKIT.save();shared.setItem=native;
   await a.window.TPLKIT.save();return JSON.parse(shared.getItem(storageKey)).content.title==='Retry title';
  }finally{a.window.close();}
 },
 async emptyWindowsTextSave(source){
  source=source.replace('editHint();save();','editHint();');
  const db=memoryDB(),a=storageWindow(source,{}, {db}),b=storageWindow(source,{}, {db});
  try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);
   await storagePick(a.window,'logo',storageImage);await a.window.TPLKIT.save();
   // Both windows share the browser's settings store as well as its image store.
   for(const [key,value]of Object.entries(storage(a.window)))b.window.localStorage.setItem(key,value);
   b.window.TPLKIT.content().title='Text only';await b.window.TPLKIT.save();
   const c=storageWindow(source,storage(b.window),{db});try{await c.window.TPLKIT.assetsReady;return c.window.TPLKIT.state().assets.logo===storageImage&&c.window.TPLKIT.content().title==='Text only';}finally{c.window.close();}
  }finally{a.window.close();b.window.close();}
 },
 async sameSlotCleanup(source){
  source=source.replace('editHint();save();','editHint();');
  const observed=source.replace('async function cleanupOverlay(snapshot,edits={}){','async function cleanupOverlay(snapshot,edits={}){if(window.beforeCleanup)await window.beforeCleanup();');
  const db=memoryDB(),key=['pending-assets',storageKey],record={[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})};
  db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});db.records.set(key,{edits:{logo:storageImage},storage_owner:storageKey});
  const a=storageWindow(observed,record,{db}),b=storageWindow(source,record,{db});let interleaved=false;
  try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);
   await storagePick(a.window,'logo','data:image/png;base64,BBBB');await storagePick(b.window,'logo','data:image/png;base64,CCCC');
   a.window.beforeCleanup=async()=>{interleaved=true;await b.window.TPLKIT.save();};await a.window.TPLKIT.save();
   if(!interleaved||db.records.get(storageKey)?.logo!=='data:image/png;base64,CCCC')return false;
   const c=storageWindow(source,storage(a.window),{db});try{await c.window.TPLKIT.assetsReady;return c.window.TPLKIT.state().assets.logo==='data:image/png;base64,CCCC';}finally{c.window.close();}
  }finally{a.window.close();b.window.close();}
 },
 async cleanupMetadata(source){
  source=source.replace('editHint();save();','editHint();');
  const db=memoryDB(),key=['pending-assets',storageKey];db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});db.records.set(key,{edits:{},storage_owner:storageKey});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({storage_owner:storageKey,hasAssets:true,assetOverlayCleanup:true,cleanup_keys:[storageOld],migration_key:storageOld})},{db});
  db.records.set(storageOld,{logo:storageImage,storage_owner:storageKey});
  try{await x.window.TPLKIT.assetsReady;const saved=JSON.parse(x.window.localStorage.getItem(storageKey));
   return !!saved.cleanup_keys?.includes(storageOld)&&saved.migration_key===storageOld&&!saved.assetOverlayCleanup&&!db.records.has(key);
  }finally{x.window.close();}
 },
 async cleanupGeneration(source){
  for(const assets of [{},{logo2:'data:image/png;base64,CCCC'}]){
   const options={readDelay:20},db=memoryDB(options),observed=source.replace('window.TPLKIT = {','window.TPLKIT = {cleanOverlay:cleanupOverlay,');
   db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});
   const x=storageWindow(observed,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),k=x.window.TPLKIT;
   try{await k.assetsReady;const cleaning=k.cleanOverlay(k.exportObj(false));k.load({assets,content:{title:'Replacement'}});
    const before=x.window.localStorage.getItem(storageKey);await cleaning;
    if(JSON.stringify(k.state().assets)!==JSON.stringify(assets)||x.window.localStorage.getItem(storageKey)!==before)return false;
    await k.save();const y=storageWindow(source,storage(x.window),{db});try{await y.window.TPLKIT.assetsReady;if(JSON.stringify(y.window.TPLKIT.state().assets)!==JSON.stringify(assets))return false;}finally{y.window.close();}
   }finally{x.window.close();}
  }return true;
 },
 async restoredWindowsTextSave(source){
  source=source.replace('editHint();save();','editHint();');
  const db=memoryDB(),key=['pending-assets',storageKey],record={[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})};
  db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});db.records.set(key,{edits:{logo:'data:image/png;base64,BBBB'},storage_owner:storageKey});
  const a=storageWindow(source,record,{db}),b=storageWindow(source,record,{db});
  try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);await storagePick(a.window,'bg_img','data:image/png;base64,CCCC');await a.window.TPLKIT.save();
   b.window.TPLKIT.content().title='Text only';await b.window.TPLKIT.save();
   const c=storageWindow(source,storage(b.window),{db});try{await c.window.TPLKIT.assetsReady;return c.window.TPLKIT.state().assets.bg_img==='data:image/png;base64,CCCC'&&c.window.TPLKIT.content().title==='Text only';}finally{c.window.close();}
  }finally{a.window.close();b.window.close();}
 },
 async cleanupLatestSettings(source){
  let reads=0,expected='Latest title';const options={readDelay:20,beforeRead(key){if(key===storageKey&&++reads===2){expected='During cleanup';k.content().title=expected;}}},db=memoryDB(options),key=['pending-assets',storageKey];db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});db.records.set(key,{edits:{},storage_owner:storageKey});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true,assetOverlayCleanup:true,content:{title:'Old title'}})},{db}),w=x.window,k=w.TPLKIT,writes=[];
  const native=w.Storage.prototype.setItem;w.Storage.prototype.setItem=function(key,value){if(key===storageKey)writes.push({record:JSON.parse(value),expected});return native.call(this,key,value);};
  try{k.content().title='Latest title';k.setVal('wm_text','Latest setting',false);const saving=k.save();await k.assetsReady;await saving;
   if(!writes.length||writes.some(({record:r,expected})=>r.content.title!==expected||r.base.wm_text!=='Latest setting'))return false;
   // Reopen each persisted boundary: closing between cleanup and the queued save must be safe.
   for(const {record,expected} of writes){const y=storageWindow(source,{[storageKey]:JSON.stringify(record)},{db});try{await y.window.TPLKIT.assetsReady;if(y.window.TPLKIT.content().title!==expected)return false;}finally{y.window.close();}}
   return true;
  }finally{w.Storage.prototype.setItem=native;w.close();}
 },
 async overlayCleanupConcurrent(source){
  // Queue a second window's transaction after A read the journal, before A cleans it.
  for(const boundary of ['before','during']){
   const key=['pending-assets',storageKey],newImage='data:image/png;base64,CCCC';let armed=false,queued=false,b,pending;
   const options={beforeRead(k){if(armed&&!queued&&Array.isArray(k)){
    queued=true;pending=b.window.TPLKIT.save();
   }}},db=memoryDB(options);
   const observed=source.replace('window.TPLKIT = {','window.TPLKIT = {cleanOverlay:cleanupOverlay,');
   db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});
   db.records.set(key,{edits:{logo:'data:image/png;base64,BBBB'},storage_owner:storageKey});
   const record={[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})},a=storageWindow(observed,record,{db});
   b=storageWindow(observed,{[storageKey]:JSON.stringify({hasAssets:true,assetsPending:true})},{db});
   try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);
    await storagePick(b.window,'bg_img',newImage);
    if(boundary==='before'){await b.window.TPLKIT.save();await a.window.TPLKIT.save();}
    else{armed=true;await a.window.TPLKIT.cleanOverlay({hasAssets:true});await pending;if(!queued)return false;}
    const base=db.records.get(storageKey),edits=db.records.get(key)?.edits||{};
    if((edits.bg_img||base?.bg_img)!==newImage)return false;
    const c=storageWindow(source,storage(boundary==='before'?a.window:b.window),{db});
    try{await c.window.TPLKIT.assetsReady;await c.window.TPLKIT.save();const images=c.window.TPLKIT.state().assets;
     if(images.logo!=='data:image/png;base64,BBBB'||images.bg_img!==newImage)return false;
    }finally{c.window.close();}
   }finally{a.window.close();b.window.close();}
  }return true;
 },
 async discardRenderedAssets(source){
  const db=memoryDB({beforeRead(){throw Error('source unavailable');}}),x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),w=x.window;
  try{await w.TPLKIT.assetsReady;w.TPLKIT.go(w.TPLKIT.pages().findIndex(p=>p[0]==='body'));await storagePick(w,'logo',storageImage);
   const drawn=()=>!!w.document.querySelector('#stage img[src="'+storageImage+'"]'),marked=()=>w.document.querySelector('details[data-g="assets"]').textContent.includes('넣음');
   if(!drawn()||!marked())return false;
   await w.document.getElementById('discard-assets').onclick();
   return !drawn()&&!marked()&&!w.TPLKIT.state().assets.logo;
  }finally{w.close();}
 },
 async overlayEditGeneration(source){
  source=source.replace('window.TPLKIT = {','window.TPLKIT = {pendingAssetEdits:()=>({...assetEdits}),');
  const options={writeDelay:80,beforeRead(k){if(k===storageKey)throw Error('source unavailable');}},db=memoryDB(options),x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db});
  try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();await storagePick(x.window,'logo','data:image/png;base64,BBBB');const first=x.window.TPLKIT.save();await storagePick(x.window,'logo','data:image/png;base64,CCCC');await first;
   const pending=x.window.TPLKIT.pendingAssetEdits().logo;await x.window.TPLKIT.save();return pending==='data:image/png;base64,CCCC'&&db.records.get(['pending-assets',storageKey])?.edits.logo==='data:image/png;base64,CCCC';
  }finally{x.window.close();}
 },
 async overlayLegacyMove(source){
  const db=memoryDB(),old=storageKey+':pending-assets',key=['pending-assets',storageKey];
  db.records.set(storageKey,{logo:storageImage,cover_img:storageImage,storage_owner:storageKey});
  db.records.set(old,{edits:{logo:'data:image/png;base64,BBBB',cover_img:null},storage_owner:storageKey});
  db.records.set(key,{edits:{bg_img:'data:image/png;base64,CCCC'},storage_owner:storageKey});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})},{db});
  try{await x.window.TPLKIT.assetsReady;const images=x.window.TPLKIT.state().assets;return !db.records.has(old)&&images.logo==='data:image/png;base64,BBBB'&&!images.cover_img&&images.bg_img==='data:image/png;base64,CCCC';}finally{x.window.close();}
 },
 async overlayQueuedEdits(source){
  let injected=false;const key=['pending-assets',storageKey],options={beforeRead(k,records){if(Array.isArray(k)&&!injected&&records.get(key)?.edits.logo==='data:image/png;base64,BBBB'){injected=true;records.set(key,{storage_owner:storageKey,edits:{logo:'data:image/png;base64,CCCC'}});}if(k===storageKey)throw Error('source unavailable');}},db=memoryDB(options);
  const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db});
  try{await x.window.TPLKIT.assetsReady;await storagePick(x.window,'logo','data:image/png;base64,BBBB');await Promise.all([x.window.TPLKIT.save(),x.window.TPLKIT.save()]);return injected&&db.records.get(key)?.edits.logo==='data:image/png;base64,CCCC';}finally{x.window.close();}
 },
 async overlayIsolation(source){
  const key='tplkit:Storage:work',other=key+':pending-assets',options={beforeRead(k){if(k===key)throw Error('source unavailable');}},db=memoryDB(options);
  const foreign={logo:storageImage,storage_owner:other};db.records.set(other,foreign);
  const x=create({[key]:JSON.stringify({hasAssets:true})},{db,html:specHTML({...storageSpec,storage_namespace:'work'},source)});
  try{await x.window.TPLKIT.assetsReady;await storagePick(x.window,'logo','data:image/png;base64,BBBB');await x.window.TPLKIT.save();return JSON.stringify(db.records.get(other))===JSON.stringify(foreign)&&db.records.get(['pending-assets',key])?.edits.logo==='data:image/png;base64,BBBB';}finally{x.window.close();}
 },
 async overlayConcurrent(source){
  source=source.replace('window.TPLKIT = {','window.TPLKIT = {pendingAssetEdits:()=>({...assetEdits}),');
  const options={fail:true,writeDelay:15,beforeRead(k){if(options.fail&&k===storageKey)throw Error('source unavailable');}},db=memoryDB(options);
  db.records.set(storageKey,{logo:storageImage,cover_img:storageImage,storage_owner:storageKey});
  const record={[storageKey]:JSON.stringify({hasAssets:true})},a=storageWindow(source,record,{db}),b=storageWindow(source,record,{db});
  try{await Promise.all([a.window.TPLKIT.assetsReady,b.window.TPLKIT.assetsReady]);await storagePick(a.window,'logo','data:image/png;base64,BBBB');await storagePick(b.window,'bg_img','data:image/png;base64,CCCC');
   await Promise.all([a.window.TPLKIT.save(),b.window.TPLKIT.save()]);if(Object.keys(a.window.TPLKIT.pendingAssetEdits()).length||Object.keys(b.window.TPLKIT.pendingAssetEdits()).length)return false;let edits=db.records.get(['pending-assets',storageKey])?.edits;
   if(edits?.logo!=='data:image/png;base64,BBBB'||edits.bg_img!=='data:image/png;base64,CCCC')return false;
   await storagePick(b.window,'logo','data:image/png;base64,DDDD');await b.window.TPLKIT.save();await a.window.TPLKIT.save();
   if(db.records.get(['pending-assets',storageKey])?.edits.logo!=='data:image/png;base64,DDDD')return false;
   options.fail=false;await a.window.TPLKIT.save();const saved=storage(a.window),c=storageWindow(source,saved,{db});try{await c.window.TPLKIT.assetsReady;const images=c.window.TPLKIT.state().assets;return images.logo==='data:image/png;base64,DDDD'&&images.bg_img==='data:image/png;base64,CCCC'&&images.cover_img===storageImage;}finally{c.window.close();}
  }finally{a.window.close();b.window.close();}
 },
 async overlayCleanupRetry(source){
  for(const reopen of [false,true]){
   const options={failOverlayDeletes:true},db=memoryDB(options),key=['pending-assets',storageKey];db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});db.records.set(key,{edits:{logo:'data:image/png;base64,BBBB'},storage_owner:storageKey});
   let x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})},{db});
   try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();const snapshot=storage(x.window),record=JSON.parse(snapshot[storageKey]);if(!record.assetOverlayCleanup||record.assetOverlay||!db.records.has(key))return false;
    options.failOverlayDeletes=false;
    if(reopen){x.window.close();x=storageWindow(source,snapshot,{db});await x.window.TPLKIT.assetsReady;if(db.records.has(key))return false;}
    await x.window.TPLKIT.save();if(db.records.has(key)||JSON.parse(x.window.localStorage.getItem(storageKey)).assetOverlayCleanup)return false;
   }finally{x.window.close();}
  }return true;
 },
 async overlayUnreadUpload(source){
  const key=['pending-assets',storageKey],options={fail:true,beforeRead(k){if(options.fail&&Array.isArray(k))throw Error('overlay unavailable');}},db=memoryDB(options);
  db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});db.records.set(key,{edits:{bg_img:storageImage},storage_owner:storageKey});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true,assetOverlay:true})},{db});
  try{await x.window.TPLKIT.assetsReady;await storagePick(x.window,'logo','data:image/png;base64,BBBB');await x.window.TPLKIT.save();
   if(!x.window.document.getElementById('save-status').textContent.includes('방금 바꾼 그림은 저장되지 않음')||db.records.get(key).edits.logo)return false;
   options.fail=false;await x.window.TPLKIT.save();return db.records.get(storageKey).logo==='data:image/png;base64,BBBB'&&db.records.get(storageKey).bg_img===storageImage;
  }finally{x.window.close();}
 },
 async migrationWriteFailure(source){
  const db=memoryDB({failWrites:true});db.records.set(storageOld,{logo:storageImage});const x=storageWindow(source,{[storageOld]:JSON.stringify({hasAssets:true})},{db});
  await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();x.window.TPLKIT.state().assets.logo='data:image/png;base64,BBBB';await x.window.TPLKIT.save();const snapshot=storage(x.window);x.window.close();
  const y=storageWindow(source,snapshot,{db});try{await y.window.TPLKIT.assetsReady;await y.window.TPLKIT.save();return !!JSON.parse(y.window.localStorage.getItem(storageKey)).assetsPending&&!y.window.TPLKIT.state().assets.logo&&!!y.window.document.getElementById('discard-assets');}finally{y.window.close();}
 },
 async migrationRetry(source){
  const options={beforeRead(){if(options.fail)throw Error('temporary read failure');},fail:true},db=memoryDB(options);
  db.records.set(storageOld,{logo:storageImage});
  let x=storageWindow(source,{[storageOld]:JSON.stringify({hasAssets:true})},{db});
  await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();const snapshot=storage(x.window);x.window.close();options.fail=false;
  x=storageWindow(source,snapshot,{db});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return x.window.TPLKIT.state().assets.logo===storageImage&&db.records.get(storageKey)?.logo===storageImage&&!JSON.parse(x.window.localStorage.getItem(storageKey)).migration_key;}finally{x.window.close();}
 },
 async pendingText(source){
  const db=memoryDB({readDelay:120});db.records.set(storageOld,{logo:storageImage});
  const x=storageWindow(source,{[storageOld]:JSON.stringify({hasAssets:true})},{db}),k=x.window.TPLKIT;
  k.content().title='Changed during restore';k.setVal('wm_text','Pending setting',false);k.save();
  const snapshot=storage(x.window),reopenedDB=memoryDB();for(const [key,value]of db.records)reopenedDB.records.set(key,JSON.parse(JSON.stringify(value)));await k.assetsReady;await k.save();x.window.close();
  const y=storageWindow(source,snapshot,{db:reopenedDB});try{await y.window.TPLKIT.assetsReady;await y.window.TPLKIT.save();return y.window.TPLKIT.content().title==='Changed during restore'&&y.window.TPLKIT.state().base.wm_text==='Pending setting'&&y.window.TPLKIT.state().assets.logo===storageImage;}finally{y.window.close();}
 },
 async pendingReplace(source){
  for(const assets of [{},{logo:'data:image/png;base64,BBBB'}]){
   const db=memoryDB({readDelay:120});db.records.set(storageOld,{logo:storageImage});
   const x=storageWindow(source,{[storageOld]:JSON.stringify({hasAssets:true})},{db}),k=x.window.TPLKIT;
   k.load({content:{title:'Imported title'},assets});k.save();const snapshot=storage(x.window),reopenedDB=memoryDB();for(const [key,value]of db.records)reopenedDB.records.set(key,JSON.parse(JSON.stringify(value)));await k.assetsReady;await k.save();x.window.close();
   const y=storageWindow(source,snapshot,{db:reopenedDB});try{await y.window.TPLKIT.assetsReady;const record=JSON.parse(snapshot[storageKey]);if(y.window.TPLKIT.content().title!=='Imported title'||y.window.TPLKIT.state().assets.logo===storageImage||record.migration_key||record.hasAssets!==!!assets.logo||assets.logo&&!record.assetsPending)return false;}finally{y.window.close();}
  }return true;
 },
 async unownedCurrent(source){const db=memoryDB();db.records.set(storageKey,{logo:storageImage});const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return db.records.get(storageKey)?.storage_owner===storageKey;}finally{x.window.close();}},
 async hashedRetention(source){const key='tplkit:Storage:0123456789abcdef',db=memoryDB(),record=JSON.stringify({hasAssets:true});db.records.set(key,{logo:storageImage});const x=create({[key]:record},{db,html:specHTML({...storageSpec,storage_legacy_keys:[key]},source)});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return db.records.get(key)?.logo===storageImage&&x.window.localStorage.getItem(key)===record&&db.records.get(storageKey)?.logo===storageImage;}finally{x.window.close();}},
 async failedRestoreDelete(source){
  const options={fail:true,writeDelay:80,beforeRead(){if(options.fail)throw Error('temporary read failure');}},db=memoryDB(options);db.records.set(storageKey,{logo:storageImage,storage_owner:storageKey});
  const x=storageWindow(source,{[storageKey]:JSON.stringify({storage_owner:storageKey,hasAssets:true})},{db}),w=x.window,k=w.TPLKIT;
  await k.assetsReady;options.fail=false;await storagePick(w,'logo','data:image/png;base64,BBBB');const saving=k.save();
  w.document.querySelector('details[data-g="assets"] button').click();const deleting=k.save();await saving;await deleting;const snapshot=storage(w);w.close();
  const y=storageWindow(source,snapshot,{db});try{await y.window.TPLKIT.assetsReady;return !y.window.TPLKIT.state().assets.logo&&!db.records.get(storageKey)?.logo;}finally{y.window.close();}
 },
 async partialRestore(source){
  for(const location of ['legacy','current'])for(const owned of [false,true])for(const action of ['replace','delete']){
   const from=location==='legacy'?storageOld:storageKey,options={fail:true,beforeRead(key){if(options.fail&&key===from)throw Error('temporary read failure');}},db=memoryDB(options);
   const original={logo:storageImage,cover_img:'data:image/png;base64,CCCC',...(owned?{storage_owner:storageKey}:{})};db.records.set(from,original);
   const x=storageWindow(source,{[from]:JSON.stringify({hasAssets:true,...(owned?{storage_owner:storageKey}:{})})},{db}),w=x.window,k=w.TPLKIT;
   await k.assetsReady;await storagePick(w,'logo','data:image/png;base64,BBBB');if(action==='delete')w.document.querySelector('details[data-g="assets"] button').click();await k.save();
   const snapshot=storage(w),preserved=JSON.stringify(db.records.get(from))===JSON.stringify(original);w.close();options.fail=false;
   const y=storageWindow(source,snapshot,{db});try{await y.window.TPLKIT.assetsReady;await y.window.TPLKIT.save();const a=y.window.TPLKIT.state().assets;
    if(!preserved||a.cover_img!=='data:image/png;base64,CCCC'||(action==='replace'?a.logo!=='data:image/png;base64,BBBB':!!a.logo))return false;
    const z=storageWindow(source,storage(y.window),{db});try{await z.window.TPLKIT.assetsReady;const b=z.window.TPLKIT.state().assets;if(b.cover_img!==a.cover_img||b.logo!==a.logo)return false;}finally{z.window.close();}
   }finally{y.window.close();}
  }return true;
 },
 async overlayRecovery(source){
  for(const action of ['pendingText','retry']){
   const options={failSource:true,failOverlay:false,beforeRead(key){if(options.failSource&&key===storageOld||options.failOverlay&&(Array.isArray(key)||key.endsWith(':pending-assets')))throw Error('temporary read failure');}},db=memoryDB(options);
   db.records.set(storageOld,{logo:storageImage,cover_img:'data:image/png;base64,CCCC',storage_owner:storageKey});
   let x=storageWindow(source,{[storageOld]:JSON.stringify({hasAssets:true,storage_owner:storageKey})},{db});await x.window.TPLKIT.assetsReady;await storagePick(x.window,'logo','data:image/png;base64,BBBB');await x.window.TPLKIT.save();let snapshot=storage(x.window);x.window.close();
   options.failSource=false;options.failOverlay=action==='retry';options.readDelay=30;x=storageWindow(source,snapshot,{db});
   if(action==='pendingText'){x.window.TPLKIT.content().title='Pending recovery';const pending=x.window.TPLKIT.save();snapshot=storage(x.window);await pending;await x.window.TPLKIT.assetsReady;}
   else{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();snapshot=storage(x.window);if(!db.records.has(storageOld)||!JSON.parse(snapshot[storageKey]).assetOverlay){x.window.close();return false;}options.failOverlay=false;await x.window.TPLKIT.save();if(x.window.TPLKIT.state().assets.logo!=='data:image/png;base64,BBBB'){x.window.close();return false;}}
   // Use the interrupted snapshot and its corresponding durable records for a real reopen.
   if(action==='pendingText'){
    // The source is owned and may now be cleaned by the completed save; replay its earlier durable state.
    db.records.set(storageOld,{logo:storageImage,cover_img:'data:image/png;base64,CCCC',storage_owner:storageKey});
    db.records.set(storageKey+':pending-assets',{edits:{logo:'data:image/png;base64,BBBB'},storage_owner:storageKey});
   }else snapshot=storage(x.window);
   x.window.close();const y=storageWindow(source,snapshot,{db});try{await y.window.TPLKIT.assetsReady;await y.window.TPLKIT.save();const a=y.window.TPLKIT.state().assets;if(a.logo!=='data:image/png;base64,BBBB'||a.cover_img!=='data:image/png;base64,CCCC'||action==='pendingText'&&y.window.TPLKIT.content().title!=='Pending recovery')return false;}finally{y.window.close();}
  }return true;
 },
 async discardReading(source){
  const db=memoryDB({beforeRead(){throw Error('temporary read failure');}}),x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),w=x.window,k=w.TPLKIT,readers=[];
  try{await k.assetsReady;w.FileReader=class{readAsDataURL(){readers.push(this);}};for(const input of w.document.querySelectorAll('details[data-g="assets"] input[type="file"]')){Object.defineProperty(input,'files',{value:[{}]});await input.onchange();}
   await w.document.getElementById('discard-assets').onclick();for(const r of readers){r.result=storageImage;r.onload();}await k.save();
   return readers.length===4&&Object.keys(k.state().assets).length===0&&!JSON.parse(w.localStorage.getItem(storageKey)).hasAssets;
  }finally{w.close();}
 },
 async uploadOrder(source){
  for(const action of ['reverse','delete']){const x=storageWindow(source),w=x.window,k=w.TPLKIT,readers=[];try{await k.assetsReady;k.state().assets.logo=storageImage;k.panel();w.FileReader=class{readAsDataURL(){readers.push(this);}};const input=w.document.querySelector('details[data-g="assets"] input[type="file"]');Object.defineProperty(input,'files',{value:[{}]});await input.onchange();if(action==='reverse'){await input.onchange();readers[1].result='data:image/png;base64,BBBB';readers[1].onload();}else w.document.querySelector('details[data-g="assets"] button').click();readers[0].result='data:image/png;base64,CCCC';readers[0].onload();await k.save();if(action==='reverse'?k.state().assets.logo!=='data:image/png;base64,BBBB':!!k.state().assets.logo)return false;}finally{x.window.close();}}return true;
 },
 async screenOnly(source){const x=storageWindow(source);try{const rules=[...x.window.document.styleSheets].flatMap(sheet=>[...sheet.cssRules]).filter(r=>/max-width/.test(r.conditionText||''));return rules.length>=2&&rules.every(r=>/^screen and /.test(r.conditionText));}finally{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();x.window.close();}},
 async owner(source){const x=storageWindow(source);try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return JSON.parse(x.window.localStorage.getItem(storageKey)).storage_owner===storageKey&&x.window.TPLKIT.exportObj(true).storage_owner===storageKey;}finally{x.window.close();}},
 async foreign(source){const record=JSON.stringify({storage_owner:'tplkit:Storage:other',base:{wm_text:'foreign'}}),x=storageWindow(source,{[storageOld]:record});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return x.window.TPLKIT.state().base.wm_text!=='foreign'&&x.window.localStorage.getItem(storageOld)===record;}finally{x.window.close();}},
 async unowned(source){const db=memoryDB(),record=JSON.stringify({base:{wm_text:'unowned'},hasAssets:true});db.records.set(storageOld,{logo:storageImage});const x=storageWindow(source,{[storageOld]:record},{db});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();const told=(x.window.document.getElementById('save-status')?.textContent||'').includes('이 양식 것이 아니면');const retained=told&&x.window.localStorage.getItem(storageOld)===record&&db.records.get(storageOld)?.logo===storageImage;const y=storageWindow(source,storage(x.window),{db});try{await y.window.TPLKIT.assetsReady;return retained&&db.records.get(storageKey)?.logo===storageImage&&y.window.TPLKIT.state().assets.logo===storageImage;}finally{y.window.close();}}finally{x.window.close();}},
 async cleanup(source){
  for(const failure of ['idb','local']){
   const options={failDeletes:failure==='idb'},db=memoryDB(options),record=JSON.stringify({storage_owner:storageKey,base:{wm_text:'owned'},hasAssets:true});db.records.set(storageOld,{logo:storageImage,storage_owner:storageKey});
   let x=storageWindow(source,{[storageOld]:record},{db});const nativeRemove=x.window.Storage.prototype.removeItem;
   if(failure==='local')x.window.Storage.prototype.removeItem=function(key){if(key===storageOld)throw Error('delete blocked');return nativeRemove.call(this,key);};
   await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();
   const snapshot=storage(x.window),pending=JSON.parse(snapshot[storageKey]).cleanup_keys;
   const retained=Array.isArray(pending)&&pending.includes(storageOld)&&x.window.localStorage.getItem(storageOld)!==null&&(failure!=='idb'||db.records.has(storageOld));
   x.window.close();options.failDeletes=false;
   x=storageWindow(source,snapshot,{db});await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();
   const cleaned=x.window.localStorage.getItem(storageOld)===null&&!db.records.has(storageOld)&&JSON.parse(x.window.localStorage.getItem(storageKey)).cleanup_keys?.length===0;x.window.close();
   if(!retained||!cleaned)return false;
  }return true;
 },
 async changedOwner(source){let reads=0;const db=memoryDB({beforeRead(key){if(key===storageOld)reads++;}}),other=JSON.stringify({storage_owner:'other',base:{wm_text:'other'}});db.records.set(storageOld,{logo:storageImage});const x=storageWindow(source,{[storageOld]:other,[storageKey]:JSON.stringify({storage_owner:storageKey,cleanup_keys:[storageOld]})},{db});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return !reads&&x.window.localStorage.getItem(storageOld)===other&&db.records.get(storageOld)?.logo===storageImage;}finally{x.window.close();}},
 async assetOwner(source){const x=storageWindow(source),k=x.window.TPLKIT;try{await k.assetsReady;k.state().assets.logo=storageImage;await k.save();return idb.records.get(storageKey)?.storage_owner===storageKey;}finally{x.window.close();}},
 async cleanupRace(source){
  for(const boundary of ['read','complete']){
   let w,reads=0;const other=JSON.stringify({storage_owner:'other',base:{wm_text:'other'}}),foreignImage='data:image/png;base64,BBBB';
   const options={readDelay:50,beforeRead(key,records){if(boundary==='read'&&key===storageOld&&++reads===2){w.localStorage.setItem(key,other);records.set(key,{storage_owner:'other',logo:foreignImage});}},afterDelete(key){if(boundary==='complete'&&key===storageOld)w.localStorage.setItem(key,other);}},db=memoryDB(options);
   db.records.set(storageOld,{storage_owner:storageKey,logo:storageImage});
   const x=storageWindow(source,{[storageOld]:JSON.stringify({storage_owner:storageKey,hasAssets:true})},{db});w=x.window;
   try{await w.TPLKIT.assetsReady;await w.TPLKIT.save();if(w.localStorage.getItem(storageOld)!==other||boundary==='read'&&db.records.get(storageOld)?.logo!==foreignImage)return false;}finally{w.close();}
  }return true;
 },
 async unownedAssets(source){const db=memoryDB();db.records.set(storageOld,{logo:storageImage});const record=JSON.stringify({storage_owner:storageKey,hasAssets:true}),x=storageWindow(source,{[storageOld]:record},{db});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return x.window.localStorage.getItem(storageOld)===record&&db.records.get(storageOld)?.logo===storageImage;}finally{x.window.close();}},
 async foreignAssets(source){const db=memoryDB();db.records.set(storageKey,{storage_owner:'other',logo:storageImage});const x=storageWindow(source,{[storageKey]:JSON.stringify({storage_owner:storageKey,hasAssets:true})},{db});try{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();return !x.window.TPLKIT.state().assets.logo&&db.records.get(storageKey)?.storage_owner==='other';}finally{x.window.close();}},
 async input(source){const db=memoryDB({readDelay:120});db.records.set(storageKey,{logo:storageImage});const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),w=x.window,k=w.TPLKIT,d=w.document;
  try{const inputs=['wm_text','qna_items'].map(key=>d.querySelector('[data-k="'+key+'"]'));for(const el of inputs){el.value='작성 중';el.dispatchEvent(new w.CompositionEvent('compositionstart',{bubbles:true}));el.dispatchEvent(new w.InputEvent('input',{bubbles:true,isComposing:true}));}await k.assetsReady;return inputs.every(el=>el.isConnected&&el.value==='작성 중'&&el.composing)&&!!d.querySelector('details[data-g="assets"] button');}finally{await k.save();w.close();}
 },
 async print(source){const db=memoryDB({readDelay:120});db.records.set(storageKey,{logo:storageImage,cover_img:storageImage});const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),w=x.window;let printed=false,found=false;
  try{w.print=()=>{printed=true;found=!!w.document.querySelector('#printarea img[src="'+storageImage+'"]');};const pending=w.document.getElementById('b-print').onclick();const early=printed||!!w.document.getElementById('printarea');await w.TPLKIT.assetsReady;await pending;await wait();return !early&&printed&&found;}finally{await w.TPLKIT.save();w.close();}
 },
 async uploadWait(source){return storageUpload(source,false);},
 async uploadRead(source){return storageUpload(source,true);},
 async qnaScreenFit(source){
  const x=storageWindow(source),w=x.window,k=w.TPLKIT,d=w.document;
  const styleProto=w.CSSStyleDeclaration.prototype,fontProperty=Object.getOwnPropertyDescriptor(styleProto,'fontSize');
  try{await k.assetsReady;
   // Synthetic layout: the combined page overflows while the list itself fits.
   // Separate Q&A also exercises the existing list-height limit. Browser evidence
   // is still required: these dimensions test the fitting algorithm, not CSS layout.
   let width=884;
   // Older jsdom CSS parsers discard cqw assignments; retain them in this layout double.
   const sizes=new WeakMap();
   Object.defineProperty(styleProto,'fontSize',{configurable:true,get(){return sizes.get(this)??fontProperty.get.call(this);},set(value){sizes.set(this,value);fontProperty.set.call(this,value);}});
   const pageWidth=e=>parseFloat(e.closest('#stage')?.style.width)||width;
   const font=e=>{const value=e.style.fontSize;return value.endsWith('cqw')?parseFloat(value)*pageWidth(e)/100:parseFloat(value)||20.15*pageWidth(e)/1000;};
   // Five cards retain ten rounded border pixels even when their text shrinks.
   const natural=e=>font(e)*(e.closest('.qna-page')?30:15)+10;
   const proto=w.HTMLElement.prototype;
   Object.defineProperty(proto,'clientWidth',{configurable:true,get(){return this.id==='stage'?pageWidth(this):this.id==='stagebox'?width+12:width;}});
   Object.defineProperty(proto,'clientHeight',{configurable:true,get(){const height=pageWidth(this)*9/16;return this.matches('.qna-list')?Math.min(natural(this),height*.6):height;}});
   Object.defineProperty(proto,'scrollHeight',{configurable:true,get(){if(this.matches('.qna-list'))return natural(this);if(this.matches('.end')){const list=this.querySelector('.qna-list');return Math.max(this.clientHeight,list?natural(list)+(this.matches('.qna-page')?60:288)*pageWidth(this)/1000:0);}return this.clientHeight;}});
   const computed=w.getComputedStyle.bind(w);
   w.getComputedStyle=e=>e.matches('.qna-list')?{fontSize:font(e)+'px'}:computed(e);
   k.load({base:{ratio:'16:9',end:'both',end_split:'together',scale:'1.3',qna_items:Array.from({length:5},(_,i)=>'Question '+i+' | Answer '+i).join('\n')}});
   for(const split of ['together','separate']){
    k.setVal('end_split',split);k.go(k.pages().findIndex(p=>p[0]===(split==='together'?'end':'qna')));
    let ratio;
    for(width of [317,717,884]){
     k.render();const page=d.querySelector('#stage .end'),list=page.querySelector('.qna-list');
     const current=font(list)/pageWidth(list);
     if(page.scrollHeight>page.clientHeight||list.scrollHeight>list.clientHeight||!list.style.fontSize.endsWith('cqw')||ratio!==undefined&&Math.abs(current-ratio)>1e-9||d.querySelectorAll('#stage').length!==1)return false;
     ratio=current;
    }
   }
   return true;
  }finally{Object.defineProperty(styleProto,'fontSize',fontProperty);await k.save();w.close();}
 },
 async qnaReadable(source){
  const x=storageWindow(source),w=x.window,k=w.TPLKIT,d=w.document;
  const styleProto=w.CSSStyleDeclaration.prototype,property=Object.getOwnPropertyDescriptor(styleProto,'fontSize');
  try{await k.assetsReady;
   let mode='many',width=884,attempts=[];
   const sizes=new WeakMap();
   Object.defineProperty(styleProto,'fontSize',{configurable:true,get(){return sizes.get(this)??property.get.call(this);},set(v){sizes.set(this,v);if(v.endsWith('px'))attempts.push(parseFloat(v));property.set.call(this,v);}});
   const pageWidth=e=>parseFloat(e.closest('#stage')?.style.width)||width;
   const font=e=>{const v=e.style.fontSize;return v.endsWith('cqw')?parseFloat(v)*pageWidth(e)/100:parseFloat(v)||.02015*pageWidth(e);};
   const natural=e=>mode==='many'?font(e)*160+160:font(e)*3;
   const proto=w.HTMLElement.prototype;
   Object.defineProperty(proto,'clientWidth',{configurable:true,get(){return this.id==='stage'?pageWidth(this):this.id==='stagebox'?width+12:width;}});
   Object.defineProperty(proto,'clientHeight',{configurable:true,get(){const h=pageWidth(this)*9/16;return this.matches('.qna-list')?Math.min(natural(this),h*.6):h;}});
   Object.defineProperty(proto,'scrollHeight',{configurable:true,get(){if(this.matches('.qna-list'))return natural(this);if(this.matches('.meta,h2')&&mode==='outside')return this.clientHeight*2;if(this.matches('.end'))return mode==='outside'?this.clientHeight*1.2:Math.max(this.clientHeight,natural(this.querySelector('.qna-list'))+10);return this.clientHeight;}});
   const computed=w.getComputedStyle.bind(w);w.getComputedStyle=e=>e.matches('.qna-list')?{fontSize:font(e)+'px'}:computed(e);
   const screen=[...d.styleSheets].flatMap(s=>[...s.cssRules]).filter(r=>r.conditionText==='screen').flatMap(r=>[...r.cssRules]);
   const reader=screen.find(r=>r.selectorText==='.qna-reader>.qna-list'),outer=screen.find(r=>r.selectorText==='.qna-reader>:not(.qna-list)');
   if(reader?.style.getPropertyValue('overflow')!=='auto'||reader.style.getPropertyValue('min-height')!=='0'||outer?.style.getPropertyValue('max-height')!=='25%'||outer.style.getPropertyValue('overflow')!=='auto')return false;
   for(mode of ['many','outside','short'])for(const split of ['together','separate']){
    const rows=mode==='many'?80:1;
    k.load({base:{ratio:'16:9',scale:'1.3',end:'both',end_split:split,qna_items:Array.from({length:rows},(_,i)=>'질문 '+(i+1)+' | 답 '+(i+1)).join('\n')},content:{org:mode==='outside'?'긴 끝맺음 문구 '.repeat(100):'기관'}});
    k.go(k.pages().findIndex(p=>p[0]===(split==='together'?'end':'qna')));
    let ratio;
    for(width of [317,717,884]){
     attempts=[];k.render();const list=d.querySelector('#stage .qna-list'),page=list.closest('.end'),current=font(list)/pageWidth(list);
     if(!Number.isFinite(current)||current<=0||ratio!==undefined&&Math.abs(current-ratio)>1e-9||list.children.length!==rows||d.querySelectorAll('#stage').length!==1)return false;
     if(attempts.some(n=>n<300*.02015*.4-1e-8))return false;
     if(mode==='short'){if(attempts.length||page.classList.contains('qna-reader')||Math.abs(current-.02015)>1e-9)return false;}
     else if(!page.classList.contains('qna-reader')||Math.abs(current-.02015)>1e-9)return false;
     if(mode!=='short'&&!d.querySelector('#pagename').textContent.includes('전체 읽기'))return false;
     const labels=[];
     for(const child of page.children){
      const overflowing=child.scrollHeight>child.clientHeight||child.scrollWidth>child.clientWidth;
      if(page.classList.contains('qna-reader')&&overflowing){
       const label=child.getAttribute('aria-label');
       if(child.tabIndex!==0||child.getAttribute('role')!=='region'||!label?.includes('전체 읽기')||labels.includes(label))return false;
       if(child!==list&&!label.includes(child.textContent.trim().replace(/\s+/g,' ').slice(0,40)))return false;
       labels.push(label);
      }else if(child.hasAttribute('tabindex')||child.hasAttribute('role')||child.hasAttribute('aria-label'))return false;
     }
     if(mode==='outside'&&attempts.length>1)return false;
     ratio=current;
    }
   }
   return true;
  }finally{Object.defineProperty(styleProto,'fontSize',property);await k.save();w.close();}
 },
 async printLifecycle(source){
  for(const legacy of [false,true]){
   let media;
   const x=storageWindow(source,null,{beforeParse(w){w.matchMedia=query=>{if(query!=='print')throw Error('Unexpected media');return legacy?{addListener(fn){media=fn;}}:{addEventListener(type,fn){if(type==='change')media=fn;}};};}}),w=x.window,k=w.TPLKIT,d=w.document;
   try{await k.assetsReady;
    for(const split of ['together','separate']){
     k.load({base:{end:'both',end_split:split,qna_items:Array.from({length:80},(_,i)=>'Question '+(i+1)+' | Answer '+(i+1)).join('\n')},pages:{end:{wm_text:'End override'}}});
     k.go(k.pages().findIndex(p=>p[0]===(split==='together'?'end':'qna')));await k.save();
     const stage=d.querySelector('#stage'),list=stage.querySelector('.qna-list'),panel=d.querySelector('#panel');
     list.tabIndex=0;list.focus();list.scrollTop=37;
     const snapshot=()=>JSON.stringify([stage.innerHTML,stage.style.cssText,panel.innerHTML,d.querySelector('#pagesel').value,d.querySelector('#pagename').textContent,k.state(),k.content(),w.localStorage.getItem(k.storageKey)]);
     const before=snapshot();
     const ready=()=>{const all=d.querySelector('#printarea'),rows=all?.querySelectorAll('.qna-list>*');return d.querySelectorAll('#printarea').length===1&&all.children.length===k.pages().length&&rows?.length===80&&rows[79].textContent.includes('Answer 80')&&d.body.classList.contains('printing')&&!all.querySelector('.qna-reader')&&snapshot()===before;};
     const restored=()=>!d.querySelector('#printarea')&&!d.body.classList.contains('printing')&&snapshot()===before&&d.activeElement===list&&list.scrollTop===37&&d.querySelector('#stage')===stage;
     w.dispatchEvent(new w.Event('beforeprint'));if(!ready())return false;
     const first=d.querySelector('#printarea');w.dispatchEvent(new w.Event('beforeprint'));if(!ready()||d.querySelector('#printarea')!==first)return false;
     w.dispatchEvent(new w.Event('afterprint'));w.dispatchEvent(new w.Event('afterprint'));if(!restored())return false;
     if(!media)return false;media({matches:true});if(!ready())return false;media({matches:false});if(!restored())return false;
     let buttonReady=false;w.print=()=>{const first=d.querySelector('#printarea');w.dispatchEvent(new w.Event('beforeprint'));media({matches:true});buttonReady=ready()&&first===d.querySelector('#printarea');};
     await d.querySelector('#b-print').onclick();await wait();if(!buttonReady||!ready())return false;
     w.dispatchEvent(new w.Event('afterprint'));media({matches:false});if(!restored())return false;
     w.print=()=>{throw Error('Print unavailable');};try{await d.querySelector('#b-print').onclick();return false;}catch(error){if(error.message!=='Print unavailable')throw error;}if(!restored())return false;
    }
   }finally{w.close();}
  }
  return true;
 },
 async qnaPrint(source){
  const x=storageWindow(source),w=x.window,k=w.TPLKIT;let pass=false;
  try{await k.assetsReady;k.setVal('end_split','separate');k.setVal('qna_items',Array.from({length:5},(_,i)=>'Question '+i+' | Answer '+i).join('\n'));
   w.print=()=>{const list=w.document.querySelector('.print-qna .qna-list');const rules=[...w.document.styleSheets].flatMap(s=>[...s.cssRules]).filter(r=>r.conditionText==='print').flatMap(r=>[...r.cssRules]);const rule=rules.find(r=>r.selectorText==='.print-qna .qna-list');pass=list?.children.length===5&&rule?.style.getPropertyValue('max-height')==='none'&&rule.style.getPropertyValue('overflow')==='visible';};
   await w.document.querySelector('#b-print').onclick();return pass;
  }finally{await k.save();w.close();}
 },
 async surfaceUnits(source){
  const x=storageWindow(source),k=x.window.TPLKIT;
  try{const rules=[...x.window.document.styleSheets].flatMap(s=>[...s.cssRules]);
   const bad=/[0-9.]+(?:px|pt)\b/;
   for(const r of rules)if(r.selectorText&&!/^(?:#stage$|#stagebox|[.#]?(?:btn|sw|scope|colors|color-|chk)|header|aside|#panel|#pagename|#save-status|input|body|html|main|\.nav|\.top)/.test(r.selectorText)){
    for(const prop of ['box-shadow','text-shadow','border','border-width','border-top','border-bottom','border-left','border-right','outline'])if(bad.test(r.style.getPropertyValue(prop)))return false;
   }
   for(const value of ['soft','normal','deep']){k.setVal('shadow',value);if(bad.test(x.window.document.querySelector('#stage').style.getPropertyValue('--shadow')))return false;}return true;
  }finally{await k.assetsReady;await k.save();x.window.close();}
 },
 async uiText(source){const x=storageWindow(source);try{const rules=[...x.window.document.styleSheets].flatMap(s=>[...s.cssRules]);return parseFloat(rules.find(r=>r.selectorText==='.ovr').style.getPropertyValue('font-size'))>=14;}finally{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();x.window.close();}},
 async css(source){
  const x=storageWindow(source);try{
   const d=x.window.document,K=x.window.TPLKIT,rules=[...d.styleSheets].flatMap(sheet=>[...sheet.cssRules]);
   if(/--min-(?:text|note)/.test(source))return false;
   for(let i=0;i<K.pages().length;i++){
    K.go(i,false);const pg=d.querySelector('#stage .pg, #stage .cv, #stage .sec, #stage .end'),nodes=[pg,...pg.querySelectorAll('*')];
    const matches=r=>r.selectorText&&nodes.some(e=>{try{return e.matches(r.selectorText);}catch{return false;}});
    for(const r of rules){
     if(/max-width/.test(r.conditionText||'')&&[...r.cssRules].some(matches))return false;
     if(matches(r)&&['font-size','min-width','min-height','padding-top'].some(k=>/(?:[1-9][0-9]*|0?\.[0-9]+)px/.test(r.style.getPropertyValue(k))))return false;
    }
   }
   return rules.some(r=>r.selectorText==='.pg'&&/cqw/.test(r.style.getPropertyValue('font-size')));
  }finally{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();x.window.close();}
 },
 async viewport(source){
  const x=storageWindow(source);try{const value=x.window.document.querySelector('meta[name="viewport"]')?.content||'';
   return /width=device-width/.test(value)&&!/user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=/.test(value);
  }finally{await x.window.TPLKIT.assetsReady;await x.window.TPLKIT.save();x.window.close();}
 }
};
async function storagePick(w,key,image){
 const keys=['logo','logo2','cover_img','bg_img'];let reader;w.FileReader=class{readAsDataURL(){reader=this;}};
 const input=w.document.querySelectorAll('details[data-g="assets"] input[type="file"]')[keys.indexOf(key)];Object.defineProperty(input,'files',{value:[{}]});await input.onchange();reader.result=image;reader.onload();
}
async function storageUpload(source,reading){
 for(const action of ['reset','import']){
  const db=memoryDB({readDelay:120});db.records.set(storageKey,{logo:storageImage});const x=storageWindow(source,{[storageKey]:JSON.stringify({hasAssets:true})},{db}),w=x.window,k=w.TPLKIT;let reader,started=0;
  try{if(reading)await k.assetsReady;w.FileReader=class{readAsDataURL(){reader=this;started++;this.result='data:image/png;base64,BBBB';}};
   const input=w.document.querySelector('details[data-g="assets"] input[type="file"]');Object.defineProperty(input,'files',{value:[{}]});const pending=input.onchange();if(reading)await pending;
   if(action==='reset')w.document.getElementById('b-reset').click();else k.load({base:{header_info:['org']},assets:{logo2:storageImage}});
   await k.assetsReady;await pending;if(reader?.onload)reader.onload();await k.save();
   if(k.state().assets.logo||(!reading&&started)||action==='import'&&k.state().assets.logo2!==storageImage)return false;
  }finally{await k.assetsReady;await k.save();w.close();}
 }return true;
}

let dom;
(async()=>{
 const selected=process.argv[3];
 if(selected&&!storageCases[selected])throw Error('Unknown storage case');
 for(const [name,test]of Object.entries(storageCases))if(!selected||name===selected)ok(await test(html),'저장 소유 '+name);
 if(selected){console.log('Failures: '+fails);process.exitCode=fails?1:0;return;}
 dom=create();
 await wait();
 const w=dom.window,d=w.document,K=w.TPLKIT;
 ok(!!K&&!errors.length,'시작 오류 없음 '+errors.slice(0,2).join(' / '));if(!K)throw Error('TPLKIT 없음');
 const CT=JSON.parse(d.getElementById('controls').textContent),control=k=>K.controls.find(c=>c.k===k);
 const idx=role=>{const i=K.pages().findIndex(p=>p[0]===role);if(i<0)throw Error('쪽 없음: '+role);return i;};
 const go=role=>K.go(idx(role)),reset=()=>{K.load(null);K.render();K.panel();d.querySelector('.scope button').click();};
 const viol=vals=>K.rules.filter(r=>Object.entries(r.if).every(([k,vs])=>vs.includes(vals[k]))&&Object.entries(r.not).some(([k,vs])=>vs.includes(vals[k])));
 const valid=()=>!viol(K.state().base).length&&Object.values(K.state().pages).every(p=>!viol({...K.state().base,...p}).length);
 const required=['aux_use','font_en','font_num','font_sym','hw','bw','ew','htoc_scope','htoc_cur','htoc_rest','htoc_sub','frame','cap_style','cap_pos','depth','shadow','ink','fx','end_split','qna_items','pattern','header_h','badge','subhead','emph','size_steps','rule','flow','extra_roles'];
 ok(required.every(k=>control(k)),'새 설정 모두 등록');
 const bad=[];let cases=0;
 for(const c of K.controls){
  const values=c.t==='sel'?c.o.map(o=>o[0]):c.t==='chk'?[[],...c.o.map(o=>[o[0]]),c.o.map(o=>o[0])]:c.t==='area'?['','질문 | 답\n둘째 질문 | 둘째 답','가'.repeat(2000)]:['','견본 글'];
  // 이벤트 루프에 제어를 돌려 DOM 관찰 알림과 비동기 저장 큐가 누적되지 않게 함
  for(const v of values)try{K.load(null);K.go(0,false);K.setVal(c.k,v,false);for(let i=0;i<K.pages().length;i++){K.go(i,false);cases++;}if(!valid())bad.push(c.k+': 규칙 위반');await wait();}catch(e){bad.push(c.k+': '+e.message);}
  if((K.controls.indexOf(c)+1)%10===0)console.log(`진행 ${K.controls.indexOf(c)+1}/${K.controls.length} 설정 · ${cases}회 렌더`);
 }
 ok(!bad.length&&!errors.length,`모든 설정 값 × 모든 쪽 ${cases}회 렌더 `+bad.slice(0,3).join(' / '));
 for(const [header]of control('header').o){
  reset();go('body');K.content().sections=['SECTION_SENTINEL'];K.content().org='ORG_SENTINEL';K.content().course='COURSE_SENTINEL';K.content().subtopic='SUBTOPIC_SENTINEL';K.content().date='DATE_SENTINEL';
  K.setVal('badge','none',false);K.setVal('pagenum_pos','br',false);K.setVal('header',header,false);K.setVal('header_info',[],false);
  const h=d.querySelector('#stage .hd');
  ok(!h||!h.textContent.trim()&&!h.querySelector('img'),'머리 모든 정보 끄기 실제 부재: '+header);
  K.setVal('header_info',['org'],false);
  const onlyOrg=d.querySelector('#stage .hd');
  ok(header==='none'?!onlyOrg:!!onlyOrg&&onlyOrg.textContent.includes('ORG_SENTINEL')&&!/SECTION_SENTINEL|COURSE_SENTINEL|SUBTOPIC_SENTINEL|DATE_SENTINEL/.test(onlyOrg.textContent),'머리 기관만 선택 시 다른 정보 부재: '+header);
 }
 const expectedCounts={pattern:5,header_h:3,badge:6,subhead:7,emph:5,size_steps:3,rule:3,flow:5,extra_roles:4};
 ok(Object.entries(expectedCounts).every(([k,n])=>control(k)&&control(k).o.length>=n),'W02 선택지 수: 무늬·상단·배지·소제목·강조·크기·선·흐름·추가 쪽');
 ok(K.controls.every(c=>!/[?]{2,}|\uFFFD/.test(c.l)&&(!c.o||c.o.every(o=>!/[?]{2,}|\uFFFD/.test(o[1])))),'설정 이름·선택지 한글 인코딩 보존');
 ok(control('pattern')&&control('pattern').d==='none'&&control('extra_roles')&&control('extra_roles').t==='chk'&&control('extra_roles').d.length===0,'장식 없음·추가 쪽 모두 끔 기본값');
 ok(['과정 이름','소주제'].every(label=>control('header_info').o.some(o=>o[1]===label)),'본문 상단 정보에 과정 이름·소주제');
 reset();const initialRoles=K.pages().map(p=>p[0]);
 ok(K.pages().some(p=>p[1]==='흐름 · 단계'),'흐름 · 단계 견본 쪽');
 const extras=control('extra_roles');
 if(extras){
  for(const [value,label]of extras.o){reset();K.setVal('extra_roles',[value],false);const added=K.pages().filter(p=>!initialRoles.includes(p[0]));ok(added.length===1,'추가 쪽 하나만 켜기: '+label);if(added.length){go(added[0][0]);ok(d.querySelector('#stage').textContent.trim().length>0,'추가 쪽 내용: '+label);}}
  reset();K.setVal('extra_roles',extras.o.map(o=>o[0]),false);ok(K.pages().length===initialRoles.length+extras.o.length,'추가 쪽 모두 켜기');
  const withExtras=JSON.parse(JSON.stringify(K.exportObj(true)));reset();K.load(withExtras);K.render();ok(K.pages().length===initialRoles.length+extras.o.length,'추가 쪽 내보내기·불러오기 보존');
  const extraIds=K.pages().filter(p=>!initialRoles.includes(p[0])).map(p=>p[0]);
  for(const role of extraIds){go(role);K.setVal('wm_text','쪽별 '+role,true);K.setVal('bw','700',true);}
  const perPage=JSON.parse(JSON.stringify(K.exportObj(true)));perPage.pages.unknown_page={wm_text:'허용 안 됨'};perPage.pages.unknown={bw:'900'};
  reset();K.load(perPage);K.render();
  ok(extraIds.every(role=>K.state().pages[role]?.wm_text==='쪽별 '+role&&K.state().pages[role]?.bw==='700'),'추가 쪽 개별 값 JSON 불러오기 보존');
  ok(!K.state().pages.unknown_page&&!K.state().pages.unknown,'정의되지 않은 쪽 id 거름');
  await K.save();const again=create(storage(w));await wait();await wait();
  ok(extraIds.every(role=>again.window.TPLKIT.state().pages[role]?.wm_text==='쪽별 '+role&&again.window.TPLKIT.state().pages[role]?.bw==='700'),'추가 쪽 개별 값 저장·재열기 보존');again.window.close();
  K.go(K.pages().length-1,false);K.setVal('extra_roles',[],false);ok(K.pages().length===initialRoles.length&&Number(d.getElementById('pagesel').value)<initialRoles.length,'현재 추가 쪽을 꺼도 유효한 쪽 유지');
 }
 reset();go('flow');
 for(const [value]of control('flow').o){K.setVal('flow',value,false);ok(d.querySelectorAll('#stage .flow-step').length===4&&!!d.querySelector('#stage .flow-'+value),'흐름 꼴별 네 단계: '+value);}
 reset();go('body');ok(d.querySelectorAll('#stage .em').length>=2,'견본 글에 강조 낱말 여러 개');
 const stage=d.getElementById('stage'),sizeRatios=[],headerHeights=[];
 for(const [value]of control('size_steps').o){K.setVal('size_steps',value,false);const sizes=['title','sub','body','note'].map(k=>Number(stage.style.getPropertyValue('--size-'+k)));ok(sizes.every((n,i)=>n>0&&(!i||sizes[i-1]>n)),'네 글자 역할 크기 순서: '+value);sizeRatios.push(sizes[0]/sizes[3]);}
 ok(sizeRatios[0]<sizeRatios[1]&&sizeRatios[1]<sizeRatios[2],'좁은 차·보통·큰 차 글자 비율 확대');
 for(const [value]of control('header_h').o){K.setVal('header_h',value,false);headerHeights.push(parseFloat(stage.style.getPropertyValue('--header-height')));}
 ok(headerHeights[0]<headerHeights[1]&&headerHeights[1]<headerHeights[2],'본문 상단 낮게·보통·높게 크기 확대');
 for(const [value]of control('rule').o){K.setVal('rule',value,false);ok(stage.dataset.rule===value&&stage.style.getPropertyValue('--row-rule').includes(value==='none'?'transparent':value),'목록·표 줄 사이 선: '+value);}
 for(const k of ['subhead','emph'])for(const [value]of control(k).o){K.setVal(k,value,false);ok(stage.dataset[k]===value&&!!d.querySelector(k==='subhead'?'#stage .z h3':'#stage .em'),'소제목·강조 꼴 적용: '+k+'/'+value);}
 for(const [value]of control('badge').o){K.setVal('badge',value,false);ok(value==='none'?!d.querySelector('#stage .hd-badge'):!!d.querySelector('#stage .hd-badge.'+value),'본문 배지 표시: '+value);}
 for(const [value]of control('pattern').o){K.setVal('pattern',value,false);for(const role of ['cover','section','end','body']){go(role);const layers=d.querySelectorAll('#stage .pattern-layer');ok(layers.length===(value!=='none'&&role!=='body'?1:0),'무늬 적용 범위: '+value+'/'+role);}}
 reset();K.setVal('fx','shine',false);for(const role of ['cover','section','body']){go(role);ok(d.querySelectorAll('#stage .sparkles i').length===(role==='body'?0:3),'별 꼴 빛 세 개 적용 범위: '+role);}
 const styles=[...d.querySelectorAll('style')].map(s=>s.textContent).join('\n');
 ok(/\.sparkles\s*\{[^}]*animation:\s*kx-sparkle\s+1s\b[^}]*\}/.test(styles)&&!/\.sparkles[^}]*infinite/.test(styles),'별 빛 1초·반복 없음 스타일');
 ok(/@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?\.sparkles\s*\{[^}]*animation:\s*none!important;[^}]*opacity:\s*1!important/.test(styles),'움직임 줄이기 별 빛 마지막 모습');
 reset();go('body');const headerSelect=d.querySelector('select[data-k="header_h"]');headerSelect.value='high';headerSelect.dispatchEvent(new w.Event('change'));
 const hint=d.getElementById('edit-hint'),hintButton=d.getElementById('b-hint');
 ok(hint&&!d.getElementById('stage').contains(hint)&&!hint.hidden&&d.getElementById('edit-label').textContent.includes('바꾸는 자리: 본문 상단')&&hintButton.textContent==='표시 끄기','바꾸는 자리 안내는 쪽 밖에 한국어로 표시');
 hintButton.click();ok(!d.getElementById('stagebox').classList.contains('editing')&&d.getElementById('edit-label').hidden,'바꾸는 자리 표시 끄기');hintButton.click();
 ok(/@media\s+print\s*\{\s*#edit-hint\s*\{[^}]*display:\s*none!important/.test(styles),'인쇄·PDF 바꾸는 자리 안내 제외');
 reset();K.setVal('mode','dark',false);K.setVal('end','light',false);
 ok(K.state().base.end==='light'&&K.state().base.mode==='light','밝은 끝 쪽 선택 시 어두운 바탕 해제');
 K.setVal('mode','dark',false);ok(K.state().base.end!=='light'&&valid(),'어두운 바탕 선택 시 밝은 끝 쪽 해제');
 for(const r of K.rules){for(const[k,vs]of Object.entries(r.if))K.setVal(k,vs[0],false);for(const[k,vs]of Object.entries(r.not))K.setVal(k,vs[0],false);ok(valid(),'인터록 양방향: '+r.id);}
 for(const local of [false,true]){
  reset();go('body');K.setVal('ratio','16:9',false);K.setVal('body','three',local);K.setVal('toc','cards',local);K.setVal('ratio','a4p',local);
  const values={...K.state().base,...(local?K.state().pages.body:{})};
  ok(values.ratio==='a4p'&&values.body!=='three'&&!['cards','timeline'].includes(values.toc)&&valid(),'한 규칙 여러 충돌 해소·바꾼 비율 보존: '+(local?'이 쪽만':'모든 쪽'));
 }
 K.load({base:{ratio:'a4p',body:'three',toc:'cards'}});K.render();ok(valid(),'여러 상대가 충돌하는 설정 불러오기 정리');
 reset();go('table');K.setVal('table','grid',false);K.setVal('table','zebra',true);
 ok(K.state().base.table==='grid'&&K.state().pages.table.table==='zebra','이 쪽만 설정은 전체 기본값 보존');
 go('table');const zebra=!!d.querySelector('#stage table.t-zebra');go('body');ok(zebra&&!d.querySelector('#stage table.t-zebra'),'이 쪽만 표 꼴 렌더');
 go('table');d.querySelector('.scope button:nth-of-type(2)').click();
 const qinput=[...d.querySelectorAll('.colors input')].find(x=>x.dataset.k==='q'||/보조\s*2/.test(x.parentElement.textContent));
 ok(!!qinput,'보조 2 직접 색 입력');if(qinput){qinput.value='#cd1234';qinput.dispatchEvent(new w.Event('input'));}
 ok(K.state().pages.table.colors&&K.state().pages.table.colors.q==='#cd1234'&&K.state().colors.q!=='#cd1234','보조 2 쪽별 색 격리');
 const exported=JSON.parse(JSON.stringify(K.exportObj(true)));reset();K.load(exported);go('table');
 ok(K.state().pages.table.colors&&K.state().pages.table.colors.q==='#cd1234','보조 2 내보내기·불러오기 보존');
 reset();go('end');K.setVal('end','light',true);K.setVal('mode','dark',false);ok(valid(),'전체 변경 뒤 쪽별 충돌 해소');
 K.load({base:{cover:'center',cover_align:'left',header:'bar',footer:'split'}});K.render();ok(valid(),'동시에 불러온 여러 충돌 해소');
 const attack='\"><img id="PWN" src=x onerror="window.PWNED=1"><style id="CSSPWN">body{display:none}</style>',fontAttack='x\";src:url(https://evil.invalid/font);}</style><img id="PWN2">';
 const evil={qna_items:attack+' | 답',font_title:fontAttack,font_body:fontAttack,font_en:fontAttack,font_num:fontAttack,font_sym:fontAttack};
 K.load({base:evil,colors:{q:attack},pages:{toc:{toc:attack},cover:{cover:attack},qna:{...evil,colors:{q:fontAttack}},end:{...evil,colors:{q:fontAttack}},table:{...evil,colors:{q:attack}}},assets:{logo:'data:image/png;base64,AA");background:url(http://x)',cover_img:'javascript:alert(1)'}});
 const split=control('end_split'),separate=split&&split.o.find(o=>/따로/.test(o[1]));if(separate)K.setVal('end_split',separate[0],false);
 if(extras)K.setVal('extra_roles',extras.o.map(o=>o[0]),false);
 for(let i=0;i<K.pages().length;i++){K.go(i);ok(!d.querySelector('#PWN,#PWN2,#CSSPWN')&&!w.PWNED&&!d.querySelector('#stage script'),'주입 방어: '+K.pages()[i][0]);}
 ok(Object.values(K.state().pages).every(p=>!p.colors||Object.values(p.colors).every(v=>/^#[\da-f]{6}$/i.test(v))),'불러온 쪽별 색도 hex 만(CSS 끼워 넣기)');
 ok(/^#[\da-f]{6}$/i.test(K.state().colors.q)&&!K.state().assets.logo&&!K.state().assets.cover_img&&![...d.querySelectorAll('style')].some(s=>s.textContent.includes('evil.invalid')),'q·글꼴 CSS·그림 주소 거르기');
 const textCases=[['wm_text','body',{wm:'custom'}],['marks_custom','marks',{marks:'custom'}],['end_text','end',{end:'custom'}],['contact','end',{end:'contact'}],['qna_items','end',{end_split:'together',end:'both'}]];
 const textAttack='<img/src=x/onerror=alert(1)><svg/onload=alert(2)>',literalAttack='<b>SAFE_LITERAL</b>';
 for(const [field,role,values]of textCases)for(const local of [false,true])for(const payload of [textAttack,literalAttack]){
  reset();const vals={...values,[field]:field==='qna_items'?payload+' | 답':payload};K.load(local?{pages:{[role]:vals}}:{base:vals});go(role);
  ok(!d.querySelector('#stage img[onerror],#stage svg[onload]'),'글 칸 실행 요소 차단: '+field+'/'+(local?'쪽별':'전체'));
  ok(![...d.querySelectorAll('#stage b')].some(e=>e.textContent==='SAFE_LITERAL'),'글 칸 HTML 마디 차단: '+field+'/'+(local?'쪽별':'전체'));
  ok(d.querySelector('#stage').textContent.includes(payload),'글 칸 안전한 원문 표시: '+field+'/'+(local?'쪽별':'전체'));
 }
 const allowedLocal=new Set(['Segoe UI','Arial','Inter','Roboto','Poppins','Montserrat','Georgia','Bahnschrift','Segoe UI Symbol','Malgun Gothic','Noto Sans Symbols 2']);
 const localNames=[...d.getElementById('local-font-faces').textContent.matchAll(/local\("([^"]+)"\)/g)].map(m=>m[1]);
 ok(localNames.length>0&&localNames.every(n=>allowedLocal.has(n))&&allowedLocal.size===new Set(localNames).size,'LOCAL_FONTS 실제 CSS 이름 허용 목록');
 for(const local of [false,true]){reset();const vals=Object.fromEntries(['font_title','font_body','font_en','font_num','font_sym'].map(k=>[k,'Unlisted_Font_Probe']));K.load(local?{pages:{body:vals}}:{base:vals});go('body');ok(!d.getElementById('stage').getAttribute('style').includes('Unlisted_Font_Probe')&&!d.getElementById('local-font-faces').textContent.includes('Unlisted_Font_Probe')&&Object.keys(vals).every(k=>(local?K.state().pages.body||{}:K.state().base)[k]!=='Unlisted_Font_Probe'),'목록 밖 글꼴 이름 거부: '+(local?'쪽별':'전체'));}
 if(control('qna_items')){K.load({base:{qna_items:'가'.repeat(2100)},pages:{end:{qna_items:'나'.repeat(2100)}}});ok(K.state().base.qna_items.length===2000&&K.state().pages.end.qna_items.length===2000,'여러 줄 입력 전체·쪽별 2000자 제한');}
 const astral=String.fromCodePoint(0x1f600);
 for(const [field,limit]of [['wm_text',200],['qna_items',2000]]){
  const boundary='가'+astral.repeat(limit-1),over=boundary+'끝';
  for(const local of [false,true]){
   reset();K.load(local?{pages:{end:{[field]:over}}}:{base:{[field]:over}});go('end');
   ok((local?K.state().pages.end:K.state().base)[field]===boundary,'코드 포인트 경계 불러오기: '+field+'/'+(local?'쪽별':'전체'));
   d.querySelector('.scope button:nth-of-type('+(local?2:1)+')').click();
   const input=d.querySelector('[data-k="'+field+'"]');
   ok(input&&(!input.hasAttribute('maxlength')||input.maxLength>=boundary.length),'입력칸 UTF-16 한도가 유효한 코드 포인트 입력을 막지 않음: '+field);
   if(input){
    input.value=over;input.dispatchEvent(new w.Event('input'));ok(input.value===boundary,'입력 직후 코드 포인트 길이 제한: '+field);
    input.dispatchEvent(new w.CompositionEvent('compositionstart'));input.value=over;input.dispatchEvent(new w.Event('input'));ok(input.value===over,'문자 조합 도중 입력 보존: '+field);
    input.dispatchEvent(new w.CompositionEvent('compositionend'));ok(input.value===boundary,'문자 조합 완료 뒤 코드 포인트 길이 제한: '+field);
    input.value=over;input.dispatchEvent(new w.InputEvent('input',{isComposing:true}));ok(input.value===over,'입력 이벤트 문자 조합 표시도 보존: '+field);input.dispatchEvent(new w.Event('input'));input.dispatchEvent(new w.Event('change'));
   }
   ok((local?K.state().pages.end:K.state().base)[field]===boundary&&d.querySelector('[data-k="'+field+'"]').value===boundary,'입력칸 혼합 문자 경계·표시 일치: '+field+'/'+(local?'쪽별':'전체'));
  }
 }
 reset();
 const lib=K.lib||K.LIB||K.library;
 const hue=hex=>{const[r,g,b]=hex.slice(1).match(/../g).map(x=>parseInt(x,16)/255),mx=Math.max(r,g,b),mn=Math.min(r,g,b),delta=mx-mn;if(delta<.04)return null;return(((mx===r?(g-b)/delta:mx===g?(b-r)/delta+2:(r-g)/delta+4)*60)%360+360)%360;};
 const contrast=hex=>{const[r,g,b]=hex.slice(1).match(/../g).map(x=>parseInt(x,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return 1.05/(.2126*r+.7152*g+.0722*b+.05);};
 const paletteErrors=[];
 if(lib)for(const p of lib){const colors=['p','a','s','q'].map(k=>p[k]);if(!colors.every(x=>/^#[\da-f]{6}$/i.test(x))){paletteErrors.push(p.name+': 색 누락');continue;}const hs=colors.map(hue);if(hs.filter(x=>x===null).length>1)paletteErrors.push(p.name+': 무채색 중복');for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)if(hs[i]!==null&&hs[j]!==null&&Math.min(Math.abs(hs[i]-hs[j]),360-Math.abs(hs[i]-hs[j]))<35-1e-8)paletteErrors.push(p.name+': 색상각');if(contrast(p.p)<4.5)paletteErrors.push(p.name+': 흰 글 대비');}
 ok(lib&&lib.length===30&&!paletteErrors.length,'기본 30묶음 네 색 계열 간격·톤 대비 '+paletteErrors.slice(0,3).join(' / '));
 ok(lib&&new Set(lib.map(p=>['p','a','s','q'].map(k=>p[k]).join(','))).size===30,'기본 30묶음 색 구성 중복 없음');
 const spec=JSON.parse(d.getElementById('spec').textContent),pals=K.palettes;
 ok(pals&&pals.length===(spec.palettes||[]).length+30&&(spec.palettes||[]).every((p,i)=>pals[i].name===p.name)&&pals.every(p=>/^#[\da-f]{6}$/i.test(p.q)),'사양 색 먼저·기본 30묶음 뒤·q 자동 보완');
 if(split){const together=split.o.find(o=>/같이/.test(o[1])),thanks=split.o.find(o=>/감사만/.test(o[1]));K.setVal('end_split',together[0],false);const count=K.pages().length;K.setVal('end_split',separate[0],false);ok(K.pages().length===count+1,'Q&A 분리 시 한 쪽 증가');K.setVal('qna_items','질문 하나 | 답 하나\n질문 둘 | 답 둘',false);go('qna');ok(d.querySelector('#stage').textContent.includes('질문 하나')&&d.querySelector('#stage').textContent.includes('답 둘'),'Q&A 질문·답 목록');K.setVal('qna_items','',false);go('qna');ok(d.querySelector('#stage').textContent.includes('Q&A'),'빈 Q&A 표시');K.setVal('end_split',thanks[0],false);go('end');ok(!K.pages().some(p=>p[0]==='qna')&&!d.querySelector('#stage').textContent.includes('Q&A'),'감사만 선택');}
 reset();const fi=K.pages().findIndex(p=>/글꼴 견본/.test(p[1]));ok(fi===idx('color')+1,'색 조합 다음 글꼴 견본');if(fi>=0){K.go(fi);const t=d.querySelector('#stage').textContent;ok(['300','400','500','700','800','900'].every(n=>t.includes(n))&&/[A-Za-z]{3}/.test(t),'글꼴 굵기·영문 견본');}
 if(separate){reset();go('end');K.setVal('end_split',separate[0],true);ok(K.pages().some(p=>p[0]==='qna'),'끝 쪽 개별 설정으로 Q&A 분리');ok(K.pages()[Number(d.getElementById('pagesel').value)][0]==='end','Q&A 삽입 뒤 현재 끝 쪽 유지');K.setVal('qna_items','끝 질문 | 끝 답',true);ok(K.state().pages.end.qna_items==='끝 질문 | 끝 답','끝 쪽 개별 질문 저장');go('qna');ok(d.querySelector('#stage').textContent.includes('끝 질문'),'Q&A가 끝 쪽 질문 상속');ok(d.querySelector('[data-k="qna_items"]').value==='끝 질문 | 끝 답','Q&A 편집창도 끝 쪽 질문 상속');K.setVal('qna_items','개별 질문 | 개별 답',true);go('qna');ok(d.querySelector('#stage').textContent.includes('개별 질문')&&!d.querySelector('#stage').textContent.includes('끝 질문'),'Q&A 쪽 개별 질문 우선');reset();}
 const basic=d.querySelector('[data-color-tab="basic"]');ok(!!basic,'기본색 보기 탭');
 if(basic){basic.click();const grids=d.querySelectorAll('.color-grid');ok(grids.length===2&&grids[0].children.length===10&&grids[1].children.length===60,'표준 10색·테마 10열 6단');const role=d.querySelector('[data-color-role]');role.value='q';role.dispatchEvent(new w.Event('change'));grids[0].children[0].click();ok(K.state().colors.q.toLowerCase()==='#c00000','기본색 클릭으로 선택한 역할 변경');}
 ok(![...d.querySelectorAll('#panel button')].some(b=>b.textContent==='스포이트'),'미지원 브라우저 스포이트 숨김');
 w.EyeDropper=class{async open(){return{sRGBHex:'#123456'};}};K.panel();const drop=[...d.querySelectorAll('#panel button')].find(b=>b.textContent==='스포이트');ok(!!drop,'지원 브라우저 스포이트 표시');if(drop){drop.click();await wait();ok(K.state().colors.q==='#123456','스포이트 선택 색 적용');}delete w.EyeDropper;
 const tab=d.querySelector('[data-color-tab="palettes"]');if(tab){tab.click();const count=d.querySelectorAll('.sw button').length;const filter=d.querySelector('.family-buttons [data-family]:not([data-family="all"])');filter.click();ok(d.querySelectorAll('.sw button').length>0&&d.querySelectorAll('.sw button').length<count,'톤 계열 필터');d.querySelector('[data-family="all"]').click();}
 const presetErrors=[];
 for(const[group]of CT.groups.filter(([g])=>g!=='color')){if(!CT.presets||!CT.presets[group]){presetErrors.push(group+': 묶음 없음');continue;}for(const type of ['simple','normal','rich'])for(const local of [false,true]){reset();go('body');d.querySelector('.scope button:nth-of-type('+(local?2:1)+')').click();const before=JSON.stringify(K.state().base),preset=CT.presets[group][type],button=d.querySelector(`details[data-g="${group}"] [data-preset="${type}"]`);if(!button||!preset||!Object.keys(preset).length){presetErrors.push(group+'/'+type+': 단추·값 없음');continue;}const expected={...K.state().base,...(local?K.state().pages.body:{}),...preset};K.resolve(expected,null);button.click();const effective={...K.state().base,...K.state().pages.body};if(!valid()||!K.controls.every(c=>JSON.stringify(effective[c.k])===JSON.stringify(expected[c.k])))presetErrors.push(group+'/'+type+': 적용 실패');if(local&&JSON.stringify(K.state().base)!==before)presetErrors.push(group+'/'+type+': 전체 값 변경');}}
 ok(!presetErrors.length,'모든 묶음 단추 전체·이 쪽만 적용 및 규칙 위반 0 '+presetErrors.slice(0,4).join(' / '));
 reset();K.setVal('mode','dark',false);const warning=d.querySelector('select[data-k="end"] option[value="light"]');ok(warning&&/\u26a0/.test(warning.textContent)&&warning.title&&!warning.disabled,'충돌 선택지 경고·까닭·선택 가능');
 reset();K.setVal('header','bar',false);K.setVal('footer','split',false);ok(K.state().base.header!=='none','충돌 해결에서 머리를 통째로 없애지 않음');
 if(typeof K.firstOk==='function'){const v=K.firstOk('header',{...K.state().base,header:'bar',footer:'split'});ok(v!==undefined&&v!=='none','firstOk 기본값 불가 시 none 후순위');}else ok(false,'firstOk 검증 API');
 reset();K.setVal('pagenum_hide',[],false);go('cover');const pn=!!d.querySelector('#stage .pnfloat');K.setVal('pagenum_hide',['cover','section','end'],false);go('cover');ok(pn&&!d.querySelector('#stage .pnfloat'),'표지 쪽 번호 숨김');
 w.print=()=>{};go('toc');const next=idx('toc')+1;await d.getElementById('b-print').onclick();w.dispatchEvent(new w.Event('afterprint'));d.getElementById('b-next').click();ok(d.getElementById('pagesel').value===String(next)&&!d.getElementById('printarea'),'인쇄 뒤 다음 단추 정상');
 K.content().title='바뀐 제목';d.getElementById('b-reset').click();ok(K.content().title!=='바뀐 제목','처음 양식으로 글 되돌림');
 const data='data:image/png;base64,AAAA';K.state().assets.logo=data;K.render();if(K.save)await K.save();await wait();ok(K.exportObj(true).assets.logo===data,'내보내기 그림 포함');
 const saved={};for(let i=0;i<w.localStorage.length;i++){const k=w.localStorage.key(i);saved[k]=w.localStorage.getItem(k);}
 ok(Object.keys(saved).length>0&&Object.values(saved).every(v=>!v.includes(data)),'localStorage 그림 제외');ok([...idb.records.values()].some(v=>JSON.stringify(v).includes(data)),'IndexedDB 그림 저장');
 const restored=create(saved);await wait();await wait();ok(restored.window.TPLKIT&&restored.window.TPLKIT.state().assets.logo===data,'새 창에서 IndexedDB 그림 복원');if(restored.window.TPLKIT.save)await restored.window.TPLKIT.save();restored.window.close();
 // 복원을 실제 조작보다 늦춰 업로드·내보내기·저장이 겹치는 순서를 재현
 for(const action of ['upload','export','save']){
  const delayedDB=memoryDB({readDelay:180}),oldImages={logo:data,logo2:'data:image/png;base64,CCCC',bg_img:'data:image/png;base64,DDDD'};
  for(const key of Object.keys(saved))delayedDB.records.set(key,oldImages);
  const delayed=create(saved,{db:delayedDB}),dw=delayed.window,dk=dw.TPLKIT,downloads=[];
  dw.URL.createObjectURL=blob=>{downloads.push(blob);return 'blob:fixture';};dw.HTMLAnchorElement.prototype.click=function(){};
  let pending;
  if(action==='upload'){
   dw.FileReader=class{readAsDataURL(){this.result='data:image/png;base64,BBBB';if(this.onload)this.onload();}};
   const input=dw.document.querySelector('details[data-g="assets"] input[type="file"]');Object.defineProperty(input,'files',{value:[{}]});pending=input.onchange();
  }else if(action==='export'){let blocked=false;try{dk.exportObj(true);}catch(e){blocked=true;}ok(blocked,'복원 중 직접 그림 내보내기도 미완료 상태 차단');pending=dw.document.getElementById('b-export').onclick();}
  else pending=dk.save();
  await wait();
  if(action==='save')ok(Object.values(storage(dw)).every(v=>JSON.parse(v).hasAssets!==false),'복원 중 저장이 「그림 없음」을 먼저 써 두지 않음(창을 닫아도 다음에 그림 복원)');
  ok([...delayedDB.records.values()].every(v=>v.logo2===oldImages.logo2&&v.bg_img===oldImages.bg_img)&&!downloads.length,'복원 중 기존 그림 보존·조기 내려받기 없음: '+action);
  await dk.assetsReady;await pending;await dk.save();
  ok(dk.state().assets.logo2===oldImages.logo2&&dk.state().assets.bg_img===oldImages.bg_img&&dk.state().assets.logo===(action==='upload'?'data:image/png;base64,BBBB':data),'복원 대기 후 모든 그림·새 업로드 병합: '+action);
  if(action==='export'){
   const body=downloads[0]&&await new Promise((resolve,reject)=>{const reader=new dw.FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsText(downloads[0]);});
   ok(downloads.length===1&&body&&JSON.parse(body).assets.logo2===oldImages.logo2&&JSON.parse(body).assets.bg_img===oldImages.bg_img,'복원 중 요청한 내보내기에 모든 그림 포함');
  }
  ok([...delayedDB.records.values()].every(v=>v.logo2===oldImages.logo2&&v.bg_img===oldImages.bg_img),'복원 뒤 저장소에도 기존 그림 보존: '+action);dw.close();
 }
 const failingOptions={failWrites:false},failingDB=memoryDB(failingOptions),replacement='data:image/png;base64,BBBB';
 const changing=create(undefined,{db:failingDB});await wait();await wait();const changingKit=changing.window.TPLKIT;
 changingKit.state().assets.logo=data;await changingKit.save();
 ok([...failingDB.records.values()].some(v=>v.logo===data),'교체 실패 시험의 원래 그림 저장 성공');
 failingOptions.failWrites=true;changingKit.state().assets.logo=replacement;changingKit.setVal('wm_text','그림 교체 실패 때 최신 설정',false);await changingKit.save();
 const interrupted=storage(changing.window);
 ok(Object.values(interrupted).some(v=>{const s=JSON.parse(v);return s.base.wm_text==='그림 교체 실패 때 최신 설정'&&s.hasAssets&&s.assetsPending===true;}),'그림 교체 실패에도 최신 설정·미완료 표시 저장');
 ok(/그림/.test(changing.window.document.getElementById('save-status')?.textContent||''),'그림 교체 쓰기 실패 알림');
 const reopened=create(interrupted,{db:failingDB});await wait();await wait();const reopenedKit=reopened.window.TPLKIT;await reopenedKit.save();
 ok(!reopenedKit.state().assets.logo&&reopenedKit.state().base.wm_text==='그림 교체 실패 때 최신 설정','교체 실패 뒤 다시 열면 옛 그림을 정상 복원하지 않고 최신 설정 유지');
 ok(/그림/.test(reopened.window.document.getElementById('save-status')?.textContent||'')&&Object.values(storage(reopened.window)).some(v=>JSON.parse(v).assetsPending===true),'교체 실패 뒤 다시 열어도 경고·미완료 표시 유지');
 ok([...failingDB.records.values()].every(v=>v.logo===data),'비동기 쓰기 실패 후 기존 그림 기록 보존');reopened.window.close();
 failingOptions.failWrites=false;await changingKit.save();
 ok([...failingDB.records.values()].some(v=>v.logo===replacement)&&Object.values(storage(changing.window)).every(v=>!JSON.parse(v).assetsPending),'그림 교체 재시도 성공 후 미완료 표시 해제');
 const recovered=create(storage(changing.window),{db:failingDB});await wait();await wait();ok(recovered.window.TPLKIT.state().assets.logo===replacement&&!recovered.window.document.getElementById('save-status')?.textContent,'재시도 성공한 새 그림 정상 복원');recovered.window.close();changing.window.close();
 for(const [label,record]of [['기록 없음',undefined],['빈 기록',{}],['손상 기록',{logo:'not-an-image'}],['일부 손상',{logo:data,logo2:'broken'}]]){
  const db=memoryDB();if(record!==undefined)for(const key of Object.keys(saved))db.records.set(key,record);
  const broken=create(saved,{db});await wait();await wait();const bk=broken.window.TPLKIT;await bk.save();
  const status=broken.window.document.getElementById('save-status')?.textContent||'';
  ok(/그림/.test(status)&&/실패|않음|못|없/.test(status),'그림 복원 실패 알림: '+label);
  ok(Object.entries(saved).every(([key,value])=>!JSON.parse(value).hasAssets||JSON.parse(broken.window.localStorage.getItem(key)).hasAssets===true),'복원 실패 후 hasAssets 보존: '+label);
  ok(record===undefined?db.records.size===0:[...db.records.values()].every(v=>JSON.stringify(v)===JSON.stringify(record)),'복원 실패 후 기존 그림 기록 보존: '+label);
  const discard=broken.window.document.getElementById('discard-assets');ok(!!discard,'그림 없이 계속 단추: '+label);
  if(discard){discard.click();await wait();await bk.save();ok(Object.values(storage(broken.window)).every(v=>!JSON.parse(v).hasAssets&&!JSON.parse(v).assetsPending)&&!broken.window.document.getElementById('save-status')?.textContent,'그림 포기 뒤 저장·알림 정상화: '+label);ok([...db.records.values()].every(v=>!Object.keys(v).length),'그림 포기 뒤 옛 그림 기록 정리: '+label);const clean=create(storage(broken.window),{db});await clean.window.TPLKIT.assetsReady;await clean.window.TPLKIT.save();ok(!clean.window.document.getElementById('save-status')?.textContent,'그림 포기 후 다시 열어도 경고 없음: '+label);clean.window.close();}broken.window.close();
 }
 const offline=create(undefined,{db:null});await wait();await wait();const ow=offline.window,OK=ow.TPLKIT;
 for(const action of ['load','reset']){if(action==='load')OK.load({});else ow.document.getElementById('b-reset').click();OK.setVal('wm_text','저장 확인 '+action,false);await OK.save();ok(Object.values(storage(ow)).some(v=>JSON.parse(v).base.wm_text==='저장 확인 '+action),'IndexedDB 없음 '+action+' 뒤 설정 저장');}
 OK.state().assets.logo=data;OK.setVal('wm_text','그림 실패 뒤에도 설정 보존',false);await OK.save();
 ok(Object.values(storage(ow)).some(v=>JSON.parse(v).base.wm_text==='그림 실패 뒤에도 설정 보존'),'그림 저장 실패와 별도로 설정 저장');
 ok(/그림/.test(ow.document.getElementById('save-status')?.textContent||'')&&/설정 내보내기/.test(ow.document.getElementById('save-status')?.textContent||''),'그림 저장만 실패한 경우 별도 알림');ow.close();
 const isoSpec={...spec,id:'W04-isolation',storage_namespace:'project-one',storage_hash:'1111111111111111',content:{...spec.content,title:'사양 하나'}},otherSpec={...isoSpec,storage_namespace:'project-two',storage_hash:'2222222222222222',content:{...isoSpec.content,title:'사양 둘'}},sharedDB=memoryDB();
 const one=create(undefined,{html:specHTML(isoSpec),db:sharedDB});await wait();await wait();one.window.TPLKIT.setVal('wm_text','첫 양식 설정',false);one.window.TPLKIT.state().assets.logo=data;await one.window.TPLKIT.save();
 const shared=storage(one.window),two=create(shared,{html:specHTML(otherSpec),db:sharedDB});await wait();await wait();
 ok(two.window.TPLKIT.state().base.wm_text!=='첫 양식 설정'&&!two.window.TPLKIT.state().assets.logo&&two.window.TPLKIT.content().title==='사양 둘','같은 id 다른 묶음 설정·로고 격리');
 two.window.TPLKIT.setVal('wm_text','둘째 양식 설정',false);await two.window.TPLKIT.save();ok(Object.keys(storage(two.window)).length===2,'묶음마다 별도 저장 열쇠');
 const revised=create(shared,{html:specHTML({...isoSpec,storage_hash:'3333333333333333',about:'고친 설명',content:{...isoSpec.content,subtitle:'고친 부제'}}),db:sharedDB});await revised.window.TPLKIT.assetsReady;
 ok(revised.window.TPLKIT.storageKey===one.window.TPLKIT.storageKey&&revised.window.TPLKIT.state().base.wm_text==='첫 양식 설정'&&revised.window.TPLKIT.state().assets.logo===data,'사양 설명·부제·해시가 바뀌어도 같은 묶음 설정·그림 유지');await revised.window.TPLKIT.save();revised.window.close();one.window.close();two.window.close();
 const legacySpec={...isoSpec};delete legacySpec.storage_hash;delete legacySpec.storage_namespace;const legacyKey='tplkit:'+legacySpec.id;
 const legacy=create({[legacyKey]:JSON.stringify({base:{wm_text:'옛 설정'}})},{html:specHTML(legacySpec),db:memoryDB()});await wait();await wait();ok(legacy.window.TPLKIT.state().base.wm_text==='옛 설정','해시 없는 옛 양식 저장 열쇠 호환');legacy.window.close();
 for(const suffix of ['',':1111111111111111',':0000000000000000']){
  const db=memoryDB(),oldKey='tplkit:'+isoSpec.id+suffix,record={storage_owner:'tplkit:'+isoSpec.id+':'+isoSpec.storage_namespace,base:{wm_text:'옛 판 설정'},content:{project:'\uacfc\uc81c\uba85',...isoSpec.content},hasAssets:true};db.records.set(oldKey,{logo:data,storage_owner:record.storage_owner});
  const migrated=create({[oldKey]:JSON.stringify(record)},{html:specHTML({...isoSpec,storage_legacy_keys:[oldKey]}),db}),mk=migrated.window.TPLKIT;await mk.assetsReady;await mk.save();await wait();
  ok(mk.state().base.wm_text==='옛 판 설정'&&mk.state().assets.logo===data,'옛 열쇠 설정·그림 옮김: '+(suffix||'해시 없음'));
  ok(migrated.window.localStorage.getItem(oldKey)===null&&!db.records.has(oldKey)&&db.records.get(mk.storageKey)?.logo===data,'옮긴 뒤 옛 설정·그림 기록 정리: '+(suffix||'해시 없음'));
  ok(/옮|이전|지난/.test(migrated.window.document.body.textContent),'옛 열쇠 옮김 사용자 알림: '+(suffix||'해시 없음'));migrated.window.close();
 }
 const hashOnly={...isoSpec};delete hashOnly.storage_namespace;delete hashOnly.storage_legacy_keys;
 const oldHashKey='tplkit:'+hashOnly.id+':'+hashOnly.storage_hash,unknownKey='tplkit:'+isoSpec.id+':unknown-project',oldUnscopedKey='tplkit:'+isoSpec.id;
 const hashDB=memoryDB();hashDB.records.set(oldHashKey,{logo:data});
 const hashWindow=create({[oldHashKey]:JSON.stringify({base:{wm_text:'다른 해시 설정'},hasAssets:true})},{html:specHTML({...hashOnly,storage_hash:'ffffffffffffffff'}),db:hashDB});await hashWindow.window.TPLKIT.assetsReady;
 ok(hashWindow.window.TPLKIT.state().base.wm_text!=='다른 해시 설정'&&!hashWindow.window.TPLKIT.state().assets.logo,'이전 해시 전용 양식도 서로 다른 해시 격리 유지');await hashWindow.window.TPLKIT.save();hashWindow.window.close();
 for(const key of [unknownKey,oldUnscopedKey]){
  const db=memoryDB(),foreign=JSON.stringify({base:{wm_text:'다른 프로젝트 설정'},hasAssets:true,content:{title:'다른 제목',project:'다른 프로젝트'}});db.records.set(key,{logo:data});
  const isolated=create({[key]:foreign},{html:specHTML({...isoSpec,storage_legacy_keys:[]}),db}),ik=isolated.window.TPLKIT;await ik.assetsReady;await ik.save();
  ok(ik.state().base.wm_text!=='다른 프로젝트 설정'&&!ik.state().assets.logo,'관련 없는 옛 열쇠를 가져오지 않음: '+(key===unknownKey?'허용 안 된 해시':'제목·프로젝트 불일치'));
  ok(isolated.window.localStorage.getItem(key)===foreign&&db.records.get(key)?.logo===data,'관련 없는 옛 설정·그림을 지우지 않음');isolated.window.close();
 }
 for(const key of [oldHashKey,oldUnscopedKey]){
  const db=memoryDB(),foreign=JSON.stringify({base:{wm_text:'별도 묶음의 같은 사양'},hasAssets:true,content:{project:'\uacfc\uc81c\uba85',...isoSpec.content}});db.records.set(key,{logo:data});
  const isolated=create({[key]:foreign},{html:specHTML({...isoSpec,storage_namespace:'new-project',storage_legacy_keys:[]}),db}),ik=isolated.window.TPLKIT;await ik.assetsReady;await ik.save();
  ok(ik.state().base.wm_text!=='별도 묶음의 같은 사양'&&!ik.state().assets.logo,'빈 이전 열쇠 목록이면 같은 사양의 다른 묶음도 가져오지 않음: '+(key===oldHashKey?'같은 해시':'같은 제목·프로젝트'));
  ok(isolated.window.localStorage.getItem(key)===foreign&&db.records.get(key)?.logo===data,'명시하지 않은 같은 사양 옛 기록 보존');isolated.window.close();
 }
 const datedSpec={...spec,content:{...spec.content}};delete datedSpec.content.date;
 const dated=create(undefined,{html:specHTML(datedSpec),db:null,now:'2031-02-15T12:00:00'});await wait();await wait();ok(dated.window.TPLKIT.content().date==='2031. 02.','기본 날짜는 여는 날 연·월(미래 날짜 대역)');dated.window.close();
 datedSpec.content.date='사양 지정 날짜';const explicitDate=create(undefined,{html:specHTML(datedSpec),db:null});await wait();await wait();ok(explicitDate.window.TPLKIT.content().date==='사양 지정 날짜','사양 지정 날짜 우선');explicitDate.window.close();
 const original=w.Storage.prototype.setItem;w.Storage.prototype.setItem=function(){throw new w.DOMException('quota','QuotaExceededError');};K.render();if(K.save)await K.save();await wait();ok(d.body.textContent.includes('저장되지 않음')&&d.body.textContent.includes('설정 내보내기'),'그림 포함 상태 저장 실패 알림');w.Storage.prototype.setItem=original;
 reset();K.load({base:{marks:'없는값',mode:'dark',end:'light'}});K.render();ok(K.state().base.marks!=='없는값'&&valid(),'없는 값과 충돌 불러오기 정리');ok(!errors.length,'마지막까지 실행 오류 없음 '+errors.slice(0,3).join(' / '));
 if(K.save)await K.save();console.log(fails?`${fails}개 검사 실패`:'전체 시험 통과');dom.window.close();process.exitCode=fails?1:0;
})().catch(e=>{console.error(e.stack);if(dom)dom.window.close();process.exitCode=1;});
