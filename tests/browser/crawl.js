const { chromium } = require('playwright');
const SHOTS=process.env.SHOT_DIR||require('path').join(__dirname,'..','.artifacts','screenshots'); require('fs').mkdirSync(SHOTS,{recursive:true});
const U=(process.env.BASE_URL||'http://localhost:8000'); let fails=0;
const ok=(c,m)=>{ if(!c) fails++; console.log((c?'PASS ':'FAIL ')+m); };
const SAFE_SKIP=/delete|sign out|clear|reverse|log ?out|delete everything|load sample/i;
(async () => {
  const b = await chromium.launch({ args:['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'] });
  const ctx = await b.newContext({ viewport:{width:1440,height:900}, permissions:['microphone'] });
  await ctx.route(/fonts\.(googleapis|gstatic)\.com/, r=>r.abort()); const p = await ctx.newPage(); const errs=[], bad=[];
  p.on('pageerror',e=>errs.push(e.message)); p.on('console',m=>{ if(m.type()==='error' && !/ERR_TUNNEL|ERR_NAME|ERR_FAILED|fonts|status of 40[0-9]/.test(m.text())) errs.push(m.text()); });
  p.on('response',r=>{ const s=r.status(); if(s>=500 || (s>=400 && r.url().includes('/api/') && ![401,409,422,404].includes(s))) bad.push(s+' '+r.url()); });

  // ───── LANDING
  await p.goto(U+'/'); await p.waitForTimeout(800);
  const secs=['problem','solution','how','demo','features','languages','benefits','security','faq'];
  for (const id of secs) ok(await p.locator('#'+id).count()===1, 'landing section #'+id+' present');
  for (const [label,id] of [['Features','features'],['How It Works','how'],['Languages','languages'],['Benefits','benefits']]) {
    await p.click(`header nav a:has-text("${label}")`); await p.waitForTimeout(900);
    const top = await p.evaluate(i=>Math.round(document.getElementById(i).getBoundingClientRect().top),id); ok(top<200&&top>-60,`nav "${label}" scrolls to section (top=${top})`);
  }
  await p.click('a:has-text("See How It Works")'); await p.waitForTimeout(900); ok(await p.evaluate(()=>Math.abs(document.getElementById('how').getBoundingClientRect().top)<200),'hero secondary CTA scrolls to How It Works');
  // FAQ accordion
  await p.evaluate(()=>document.getElementById('faq').scrollIntoView()); const q=p.locator('.faq-i button'); const n=await q.count(); ok(n>=6,'FAQ has '+n+' items');
  await q.nth(2).click(); ok(await q.nth(2).getAttribute('aria-expanded')==='true' && await q.nth(0).getAttribute('aria-expanded')==='false','FAQ accordion opens one, closes other');
  // interactive demo
  await p.evaluate(()=>document.getElementById('demo').scrollIntoView()); await p.waitForTimeout(600);
  const demoBal = async()=>p.locator('.demo-books li:has-text("Ramesh") b.owe, .demo-books li:has-text("Ramesh") b.pos').last().innerText();
  const d0=await demoBal(); await p.fill('#demo .vp-type input','Ramesh ki 300 udhaar likho'); await p.click('#demo .vp-type button'); await p.waitForSelector('#demo .pending');
  ok((await demoBal())===d0,'demo: balance unchanged before Confirm'); await p.click('#demo .pending button:has-text("Confirm")'); await p.waitForSelector('#demo .tone-done'); await p.waitForTimeout(400);
  ok((await demoBal())!==d0,`demo: balance updated after Confirm (${d0} -> ${await demoBal()})`);
  await p.reload(); await p.waitForTimeout(800); await p.evaluate(()=>document.getElementById('demo').scrollIntoView()); await p.waitForTimeout(500); ok((await demoBal())===d0,'demo sandbox resets on refresh (nothing persisted)');
  // CTAs
  for (const [sel,dest] of [['header a:has-text("Sign In")','/signin'],['header a:has-text("Get Started")','/signup'],['a:has-text("Start Managing Free") >> nth=0','/signup']]) { await p.goto(U+'/'); await p.waitForTimeout(400); await p.click(sel); await p.waitForTimeout(500); ok(new URL(p.url()).pathname===dest,`${sel} -> ${dest}`); }
  // all internal links in landing resolve
  await p.goto(U+'/'); const hrefs=await p.$$eval('a[href]',as=>[...new Set(as.map(a=>a.getAttribute('href')))]);
  for (const h of hrefs) { if(h.startsWith('#')) ok(await p.locator(h).count()===1,'anchor '+h+' target exists'); else if(h.startsWith('/')) { const r=await p.request.get(U+h); ok(r.status()===200,'link '+h+' -> '+r.status()); } }
  // buttons have accessible names
  const unnamed=await p.$$eval('button, a',els=>els.filter(e=>!(e.innerText||'').trim()&&!e.getAttribute('aria-label')&&!e.getAttribute('title')).length); ok(unnamed===0,'landing: all buttons/links have accessible names ('+unnamed+' unnamed)');
  // mobile menu
  const m = await ctx.newPage(); await m.setViewportSize({width:390,height:844}); m.on('pageerror',e=>errs.push('m:'+e.message)); await m.goto(U+'/'); await m.waitForTimeout(600);
  await m.click('.nav-burger'); ok(await m.locator('.nav-sheet').isVisible(),'mobile: burger opens menu'); await m.click('.nav-sheet a:has-text("Languages")'); await m.waitForTimeout(900); ok(await m.locator('.nav-sheet').count()===0,'mobile: menu closes after choosing a link');
  await m.close();

  // ───── viewports × pages (logged in)
  await p.goto(U+'/signin'); await p.click('text=Try the demo account'); await p.waitForURL(/\/app$/); await p.waitForSelector('.stat');
  const routes=['/','/app','/app/voice','/app/customers','/app/customers/1','/app/transactions','/app/payments','/app/reports','/app/settings','/signin','/signup'];
  for (const w of [1440,1024,768,390,360]) {
    const pg = await ctx.newPage(); await pg.setViewportSize({width:w,height:900}); pg.on('pageerror',e=>errs.push(w+':'+e.message));
    let bad2=[]; for (const r of routes) { await pg.goto(U+r); await pg.waitForTimeout(650); const sw=await pg.evaluate(()=>document.documentElement.scrollWidth); if (sw>w+1) bad2.push(r+'='+sw); }
    ok(bad2.length===0,`width ${w}: no horizontal overflow on ${routes.length} routes ${bad2.join(' ')}`);
    if (w===390) { await pg.goto(U+'/'); await pg.waitForTimeout(900); await pg.screenshot({path:''+SHOTS+'/m-land.png',fullPage:false}); await pg.goto(U+'/app/voice'); await pg.waitForTimeout(600); await pg.screenshot({path:''+SHOTS+'/m-voice.png'}); await pg.goto(U+'/app'); await pg.waitForTimeout(900); await pg.screenshot({path:''+SHOTS+'/m-dash.png'}); await pg.goto(U+'/app/customers'); await pg.waitForTimeout(700); await pg.screenshot({path:''+SHOTS+'/m-cust.png'}); }
    await pg.close();
  }

  // ───── click every safe button on every dashboard page (fresh page per control so indexes never shift)
  p.setDefaultTimeout(3000);
  for (const r of ['/app','/app/voice','/app/customers','/app/customers/1','/app/transactions','/app/payments','/app/reports','/app/settings']) {
    await p.goto(U+r); await p.waitForTimeout(800); const count=await p.locator('main button:visible, main a.btn:visible').count(); let clicked=0, skipped=0, badModal=0;
    for (let i=0;i<count;i++) {
      if (i>0) { await p.goto(U+r); await p.waitForTimeout(500); }
      const el=p.locator('main button:visible, main a.btn:visible').nth(i); if(!(await el.count())) continue;
      let label=''; try { label=((await el.innerText())||await el.getAttribute('aria-label')||'').trim(); } catch { continue; }
      if (SAFE_SKIP.test(label) || await el.isDisabled().catch(()=>true)) { skipped++; continue; }
      try { await el.click(); clicked++; } catch { continue; }
      await p.waitForTimeout(250);
      if (await p.locator('.modal').count()) { await p.keyboard.press('Escape'); await p.waitForTimeout(150); if(await p.locator('.modal').count()) { badModal++; ok(false,r+': modal did not close with Escape after "'+label+'"'); } }
    }
    ok(badModal===0,`${r}: clicked ${clicked}/${count} controls (${skipped} destructive skipped), no errors`);
  }
  // charts render + tooltip
  await p.goto(U+'/app'); await p.waitForTimeout(900); ok(await p.locator('.chart svg').count()>=2,'overview charts rendered ('+await p.locator('.chart svg').count()+')');
  ok(await p.locator('.chart .bar').count()>0 && await p.locator('.chart path[stroke]').count()>0,'charts contain bars and lines from data');
  await p.locator('.chart svg').nth(0).hover({position:{x:300,y:80}}); await p.waitForTimeout(200); ok(await p.locator('.chart .tip').count()>0,'chart tooltip appears on hover');
  await p.goto(U+'/app/reports'); await p.waitForTimeout(900); ok(await p.locator('.chart svg').count()>=2 && await p.locator('.hbars li').count()>0,'reports: charts + top-customers bars');
  await p.click('button:has-text("7 days")'); await p.waitForTimeout(600); ok(await p.locator('.stat').count()===4,'reports: date preset re-queries');
  await p.fill('input[type=date] >> nth=0','2099-01-01').catch(()=>{}); await p.waitForTimeout(400);
  // invalid forms
  await p.goto(U+'/app/customers'); await p.click('button:has-text("Add customer")'); await p.click('.modal-foot button:has-text("Add customer")'); ok(await p.locator('.field-msg.err').count()>0,'customer form: empty name rejected'); await p.fill('#c-name','Ramesh Kumar'); await p.click('.modal-foot button:has-text("Add customer")'); await p.waitForTimeout(500); ok((await p.locator('.form-err, .field-msg.err').allInnerTexts()).join(' ').toLowerCase().includes('already'),'customer form: duplicate name rejected'); await p.keyboard.press('Escape');
  await p.goto(U+'/app/transactions'); await p.click('button:has-text("Add transaction")'); await p.fill('#t-amt','abc'); await p.click('.modal-foot button:has-text("Save entry")'); ok(await p.locator('.field-msg.err').count()>0,'txn form: bad amount/customer rejected'); await p.keyboard.press('Escape');
  await p.goto(U+'/app/customers/999'); await p.waitForTimeout(700); ok(await p.locator('.errbox').count()>0,'unknown customer id shows friendly error');
  await p.goto(U+'/nope'); await p.waitForSelector('text=Page not found').catch(()=>{}); ok(await p.locator('text=Page not found').count()>0,'unknown URL shows 404 page');
  ok(errs.length===0,'no console/page errors '+JSON.stringify(errs.slice(0,5))); ok(bad.length===0,'no unexpected failed API calls '+JSON.stringify(bad.slice(0,5)));
  console.log(fails? `\n${fails} FAILED`:'\nALL PASSED'); if(fails) process.exitCode=1; await b.close();
})().catch(e=>{console.log('CRASH',e.message.split('\n').slice(0,8).join('\n'));process.exit(1)});
