const { chromium } = require('playwright');
const SHOTS=process.env.SHOT_DIR||require('path').join(__dirname,'..','.artifacts','screenshots'); require('fs').mkdirSync(SHOTS,{recursive:true});
const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c) process.exitCode=1;};
// Unique amount per run: the server's 60 s duplicate guard would (correctly) block a repeat of an identical recent entry.
const AMT=200+Math.floor(Math.random()*700)+(Date.now()%7)/10|0;
const U=(process.env.BASE_URL||'http://localhost:8000');
const MOCK = `
(() => {
  window.__rec = { langs: [], starts: 0, next: null, error: null };
  class SR { constructor(){ this.interimResults=false; this.continuous=false; }
    start(){ window.__rec.starts++; window.__rec.langs.push(this.lang);
      setTimeout(()=>{ const r = window.__rec;
        if (r.error) { this.onerror && this.onerror({error:r.error}); this.onend && this.onend(); return; }
        const t = r.next; r.next = null;
        if (t) { this.onresult && this.onresult({resultIndex:0, results:[Object.assign([{transcript:t}],{isFinal:true})]}); }
        this.onend && this.onend(); }, window.__rec.delay||700); }
    stop(){} abort(){} }
  window.SpeechRecognition = SR; window.webkitSpeechRecognition = SR;
  window.__spoken = [];
  window.__voices = window.__voicesOverride || [ {name:'Fake Telugu',lang:'te-IN',localService:true}, {name:'Fake Hindi',lang:'hi-IN',localService:true}, {name:'Fake English India',lang:'en-IN',localService:true} ];
  try { Object.defineProperty(window.speechSynthesis, 'getVoices', { value: () => window.__voices, configurable: true, writable: true }); } catch (e) {}
  window.SpeechSynthesisUtterance = class { constructor(t){ this.text=t; this.lang=''; this.rate=1; this.voice=null; } };
  window.__audioPlayed = [];
  try { HTMLMediaElement.prototype.play = function(){ window.__audioPlayed.push(this.src); setTimeout(()=>this.onended&&this.onended(),30); return Promise.resolve(); }; } catch (e) {}
  const fakeSpeak = function (u) { window.__spoken.push({text:u.text, lang:u.lang, voice:u.voice&&u.voice.name}); setTimeout(()=>u.onend&&u.onend(),50); };
  try { if (window.SpeechSynthesis) Object.defineProperty(SpeechSynthesis.prototype, 'speak', { value: fakeSpeak, configurable: true, writable: true }); } catch (e) {}
  try { const synth = window.speechSynthesis; if (synth) Object.defineProperty(synth, 'speak', { value: fakeSpeak, configurable: true, writable: true }); } catch (e) {}
})();`;
(async () => {
  const b = await chromium.launch({ args:['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'] });
  const ctx = await b.newContext({ viewport:{width:1300,height:900}, permissions:['microphone'] }); await ctx.addInitScript(MOCK);
  const p = await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
  await p.goto(U+'/signin'); await p.click('text=Try the demo account'); await p.waitForURL(/\/app$/);
  await p.goto(U+'/app/voice'); await p.waitForSelector('.vp');
  const say = async (text) => { await p.evaluate(t=>{window.__rec.next=t}, text); await p.click('button[aria-label="Start speaking"]'); };
  const bal = async (name) => { const r = await p.evaluate(async (n)=>{ const t=localStorage.getItem('bolta.token'); const j=await (await fetch('/api/customers?q='+encodeURIComponent(n),{headers:{Authorization:'Bearer '+t}})).json(); return j.items[0]?.balance_paise; }, name); return r; };
  const lastBot = async () => p.evaluate(()=>[...document.querySelectorAll('.msg-bot .bubble')].map(e=>e.innerText).filter(t=>t.trim()).at(-1)||'');
  const pick = async (id) => { await p.click(`.lang-seg button:has-text("${id}")`); };

  // 1. listening indicators + live meter
  const before = await bal('Sita');
  await pick('Tanglish'); await p.evaluate(a=>{window.__rec.next='Sita '+a+' rupees ichindi'; window.__rec.delay=3000}, AMT);
  await p.click('button[aria-label="Start speaking"]');
  await p.waitForSelector('.state-chip.st-listening'); ok(true,'listening indicator shown');
  ok((await p.innerText('.mic-hint')).includes('Listening'),'"Listening… Speak naturally." text shown');
  ok(await p.locator('button[aria-label="Stop listening"]').count()===1 && await p.locator('text=Stop listening').count()>0,'stop-listening controls visible');
  await p.waitForTimeout(400);
  await p.waitForSelector('.wave.live-audio',{timeout:2000}).catch(()=>{});
  ok(await p.locator('.wave.live-audio').count()===1,'waveform is driven by live microphone level (fake mic device)');
  const tfm = await p.evaluate(()=>[...document.querySelectorAll('.wave i')].map(e=>e.style.transform).filter(Boolean).length);
  ok(tfm>10,'wave bars receive audio-level transforms ('+tfm+')');
  await p.waitForSelector('.pending'); await p.evaluate(()=>{window.__rec.delay=700});
  ok(await p.evaluate(()=>window.__rec.langs.at(-1))==='en-IN','Tanglish uses en-IN recogniser');
  ok((await p.innerText('.msg-user .bubble')).includes('ichindi'),'transcript shown as user message');
  ok((await p.innerText('.pending')).includes('₹'+AMT) && (await p.innerText('.pending')).toLowerCase().includes('payment received') && (await p.innerText('.pending')).includes('Sita'),'confirmation card: Sita ₹200 payment');
  await p.waitForFunction(()=>window.__spoken.length>0,null,{timeout:8000}).catch(()=>{});
  if(!(await p.evaluate(()=>window.__spoken.length))) console.log('DIAG', JSON.stringify(await p.evaluate(()=>({tts:'speechSynthesis' in window, btn:[...document.querySelectorAll('button[aria-label*="spoken replies"]')].map(b=>b.getAttribute('aria-label')), url:location.pathname}))));
  ok((await p.evaluate(()=>window.__spoken)).some(s=>s.lang.startsWith('te')),'confirmation spoken in Telugu (lang '+JSON.stringify((await p.evaluate(()=>window.__spoken)).at(-1))+')');
  ok(await bal('Sita')===before,'nothing saved before Confirm');
  // double-click confirm
  await p.dblclick('.pending button:has-text("Confirm")'); await p.waitForSelector('.tone-done'); await p.waitForTimeout(500);
  ok(await bal('Sita')===before-AMT*100,'double-click Confirm booked exactly once (balance -₹'+AMT+')');
  await p.waitForTimeout(600);
  ok(((await p.evaluate(()=>window.__spoken)).at(-1)||{text:''}).text.length>5,'"Done" reply spoken');

  // 2. Telugu native script
  await pick('తెలుగు'); await say('రమేష్ కి 500 రూపాయలు అప్పు రాయి'); await p.waitForSelector('.pending:not(.is-confirmed):not(.is-cancelled)');
  ok(await p.evaluate(()=>window.__rec.langs.at(-1))==='te-IN','Telugu uses te-IN recogniser');
  const card = await p.innerText('.pending:not(.is-confirmed):not(.is-cancelled)'); ok(card.includes('₹500')&&card.includes('Ramesh'),'Telugu script: ₹500 credit for Ramesh Kumar');
  await p.click('.pending:not(.is-confirmed):not(.is-cancelled) button:has-text("Cancel")'); await p.waitForSelector('.msg-bot:has-text("రద్దు")'); ok(true,'cancel reply is in Telugu script');
  // 2b. natural Telugu phrasing -> Telugu-script reply (shown AND spoken), matching device voice used
  const live = '.pending:not(.is-confirmed):not(.is-cancelled)';
  const TE=/[\u0C00-\u0C7F]/, LAT_TANGLISH=/vachindi|cheyyala|udhaar|baaki undi|record cheyy|Artham|icharaa/i;
  await p.evaluate(()=>{window.__spoken.length=0});
  await say('రమేష్ దగ్గర 2500 తీసుకో'); await p.waitForSelector(live);
  const tc = await lastBot();
  ok(tc.includes('₹2,500') && TE.test(tc) && !LAT_TANGLISH.test(tc),'Telugu mode: "రమేష్ దగ్గర 2500 తీసుకో" -> payment card written in Telugu script ('+tc.slice(0,60).replace(/\n/g,' ')+')');
  await p.waitForFunction(()=>window.__spoken.length>0,null,{timeout:8000}).catch(()=>{});
  const sp = (await p.evaluate(()=>window.__spoken)).at(-1)||{text:'',lang:''};
  ok(sp.lang==='te-IN' && sp.voice==='Fake Telugu' && TE.test(sp.text) && !/[A-Za-z]/.test(sp.text),'Telugu reply spoken with the te-IN device voice, all in Telugu script, names included ('+sp.text.slice(0,50)+')');
  ok((await p.innerText('.engine-line')).includes('Telugu voice (te-IN)'),'status line shows the active engine: '+(await p.innerText('.engine-line')).trim());
  await p.click(live+' button:has-text("Cancel")'); await p.waitForTimeout(400);
  await say('ఎవరెవరికి పైసలు ఇవ్వాలి'); await p.waitForSelector('.msg-bot:has-text("బాకీ ఉంది")'); await p.waitForTimeout(300);
  const lb = await lastBot();
  ok(TE.test(lb) && !/baaki|vasool/i.test(lb),'Telugu: "ఎవరెవరికి పైసలు ఇవ్వాలి" -> pending summary in Telugu ('+lb.slice(0,50)+')');
  await say('ఈరోజు లెక్క చూపించు'); await p.waitForTimeout(1200);
  ok(TE.test(await lastBot()),'Telugu: today summary answered in Telugu');
  // 3. Hindi
  await pick('हिन्दी'); await say('रमेश ने तीन सौ जमा किए'); await p.waitForSelector('.pending:not(.is-confirmed):not(.is-cancelled)');
  ok(await p.evaluate(()=>window.__rec.langs.at(-1))==='hi-IN','Hindi uses hi-IN recogniser');
  { const hc=await lastBot(); ok(hc.includes('₹300')&&/[\u0900-\u097F]/.test(hc)&&!/mila|likh|udhaar/i.test(hc),'Hindi mode: confirmation in Devanagari ('+hc.slice(0,40).replace(/\n/g,' ')+')'); } await p.click('.pending:not(.is-confirmed):not(.is-cancelled) button:has-text("Cancel")');
  // 4. Hinglish balance query answered + spoken in Hindi
  await pick('Hinglish'); await say('Ramesh ka baaki kitna hai'); await p.waitForSelector('.data-card.balance');
  await p.waitForTimeout(600);
  ok(((await p.evaluate(()=>window.__spoken)).at(-1)||{lang:''}).lang.startsWith('hi'),'Hinglish reply spoken in hi-IN');
  await pick('Tanglish'); await p.evaluate(()=>{window.__spoken.length=0}); await say('Ramesh ki 500 appu rayi'); await p.waitForSelector('.pending:not(.is-confirmed):not(.is-cancelled)');
  { const tt=await lastBot(); await p.waitForFunction(()=>window.__spoken.length>0,null,{timeout:8000}).catch(()=>{});
    const ts=(await p.evaluate(()=>window.__spoken)).at(-1)||{text:''};
    ok(!/[\u0C00-\u0C7F]/.test(tt) && /credit|cheyy/i.test(tt),'Tanglish mode: reply stays romanized Tanglish ('+tt.slice(0,40).replace(/\n/g,' ')+')');
    ok(/[\u0C00-\u0C7F]/.test(ts.text) && ts.lang==='te-IN','Tanglish reply is SPOKEN in Telugu script with te-IN'); }
  await p.click('.pending:not(.is-confirmed):not(.is-cancelled) button:has-text("Cancel")');
  // 5. Tanglish query
  await pick('Tanglish'); await say('Ramesh total balance entha?'); await p.waitForTimeout(1500); ok((await p.locator('.data-card.balance').count())>=2,'Tanglish balance query answered');
  // 6. spoken yes disabled by default
  await pick('English'); await say('Venkat paid 100'); await p.waitForSelector('.pending:not(.is-confirmed):not(.is-cancelled)');
  const vb = await bal('Venkat'); await say('yes'); await p.waitForTimeout(1200); ok(await bal('Venkat')===vb,'spoken "yes" does NOT save when the setting is off');
  await p.click('.pending:not(.is-confirmed):not(.is-cancelled) button:has-text("Cancel")');
  // 7. mic permission denied / no speech
  await p.evaluate(()=>{window.__rec.error='not-allowed'}); await p.click('button[aria-label="Start speaking"]'); await p.waitForSelector('.vp-notice'); ok((await p.innerText('.vp-notice')).includes('Microphone access was blocked'),'denied mic -> clear message + typing still available');
  await p.evaluate(()=>{window.__rec.error='no-speech'}); await p.click('.vp-notice button'); await p.click('button[aria-label="Start speaking"]'); await p.waitForSelector('.vp-notice'); ok((await p.innerText('.vp-notice')).includes("didn't hear"),'no-speech message');
  await p.evaluate(()=>{window.__rec.error=null});
  // 7b. no te-IN voice on this device: server MP3 fallback (mocked endpoint) - and silence (never an English voice) when the server has none
  const mkCtx = async (voices, ttsOn) => {
    const c = await b.newContext({ viewport:{width:1300,height:900}, permissions:['microphone'] });
    await c.addInitScript('window.__voicesOverride='+JSON.stringify(voices)+';'); await c.addInitScript(MOCK);
    const calls=[]; await c.route('**/api/voice/tts', async (r)=>{ calls.push(JSON.parse(r.request().postData()||'{}')); await r.fulfill({status:200, contentType:'audio/mpeg', body:Buffer.from('ID3fake')}); });
    if (ttsOn) await c.route('**/api/capabilities', async (r)=>{ const res=await r.fetch(); const j=await res.json(); j.tts={available:true,engine:'edge',engines:['edge'],langs:['te-IN','hi-IN','en-IN']}; await r.fulfill({response:res, json:j}); });
    const pg = await c.newPage(); await pg.goto(U+'/signin'); await pg.click('text=Try the demo account'); await pg.waitForURL(/\/app$/); await pg.goto(U+'/app/voice'); await pg.waitForSelector('.vp');
    await pg.click('.lang-seg button:has-text("తెలుగు")'); return {c,pg,calls};
  };
  { const {c,pg,calls} = await mkCtx([{name:'Fake English',lang:'en-IN',localService:true}], true);
    await pg.fill('.vp-type input','రమేష్ బాకీ ఎంత'); await pg.click('.vp-type button'); await pg.waitForSelector('.data-card.balance'); await pg.waitForTimeout(900);
    ok((await pg.innerText('.engine-line')).toLowerCase().includes('server voice'),'no te-IN device voice: status line says server voice ('+(await pg.innerText('.engine-line')).trim()+')');
    ok(calls.length>=1 && calls.at(-1).lang==='te-IN' && /[\u0C00-\u0C7F]/.test(calls.at(-1).text),'Telugu reply text sent to /api/voice/tts with lang te-IN');
    ok((await pg.evaluate(()=>window.__audioPlayed)).length>=1 && (await pg.evaluate(()=>window.__spoken)).length===0,'server MP3 played; the English device voice was NOT used for Telugu');
    await c.close(); }
  { const {c,pg,calls} = await mkCtx([{name:'Fake English',lang:'en-IN',localService:true}], false);
    await pg.fill('.vp-type input','రమేష్ బాకీ ఎంత'); await pg.click('.vp-type button'); await pg.waitForSelector('.data-card.balance'); await pg.waitForTimeout(900);
    ok((await pg.innerText('.engine-line')).includes('No Telugu voice') && calls.length===0 && (await pg.evaluate(()=>window.__spoken)).length===0,'no te-IN voice and no server speech: honest notice, silent (English voice NOT used) ('+(await pg.innerText('.engine-line')).trim()+')');
    await c.close(); }
  // 8. unsupported browser
  const c2 = await b.newContext({viewport:{width:1300,height:900}}); await c2.addInitScript(()=>{delete window.SpeechRecognition; delete window.webkitSpeechRecognition;}); const q = await c2.newPage();
  await q.goto(U+'/signin'); await q.click('text=Try the demo account'); await q.waitForURL(/\/app$/); await q.goto(U+'/app/voice'); await q.waitForSelector('.vp');
  ok(await q.locator('button[aria-label="Start speaking"]').isDisabled(),'no SpeechRecognition: mic disabled'); ok((await q.innerText('.mic-hint')).length>10,'unsupported hint visible');
  await q.fill('.vp-type input','Sita paid 50'); await q.click('.vp-type button'); await q.waitForSelector('.pending'); ok(true,'text fallback works without speech support');
  await p.screenshot({path:''+SHOTS+'/voice2.png'});
  ok(errs.length===0,'no page errors '+JSON.stringify(errs)); await b.close();
})().catch(e=>{console.log('CRASH',e.message.split('\n').slice(0,8).join('\n'));process.exit(1)});
