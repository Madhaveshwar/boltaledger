const { chromium } = require('playwright');
const SHOTS=process.env.SHOT_DIR||require('path').join(__dirname,'..','.artifacts','screenshots'); require('fs').mkdirSync(SHOTS,{recursive:true});
const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c) process.exitCode=1;};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const ctx = await b.newContext({ viewport:{width:1360,height:860} }); await ctx.route(/fonts\.(googleapis|gstatic)\.com/, r=>r.abort()); const p = await ctx.newPage();
  p.on('pageerror', e=>errs.push(e.message)); p.on('console', m=>{ if(m.type()==='error' && !/ERR_TUNNEL|ERR_FAILED|fonts|status of 40[19]/.test(m.text())) errs.push(m.text()); });
  const U=(process.env.BASE_URL||'http://localhost:8000'); const email=`t${Date.now()}@example.com`;
  await p.goto(U+'/app'); await p.waitForURL('**/signin'); ok(true,'protected route redirects to /signin');
  await p.goto(U+'/signup');
  await p.fill('#a-email','bad'); await p.fill('#a-pw','abc'); await p.click('button[type=submit]');
  ok(await p.locator('text=Enter a valid email').count()>0,'signup validation shows email error');
  await p.click('button[aria-label="Show password"]'); ok(await p.locator('#a-pw').getAttribute('type')==='text','password toggle');
  await p.fill('#a-email',email); await p.fill('#a-pw','Secret123'); await p.fill('#a-pw2','Secret123'); await p.click('button[type=submit]');
  await p.waitForURL('**/onboarding'); ok(true,'signup -> onboarding');
  await p.click('button[type=submit]'); ok(await p.locator('text=Enter your shop').count()>0,'onboarding validation');
  await p.fill('#o-shop','Test Kirana'); await p.fill('#o-own','Asha Rao'); await p.selectOption('#o-lang','te'); await p.click('button[type=submit]');
  await p.waitForURL(/\/app$/); await p.waitForSelector('text=Your ledger is empty').catch(()=>{}); ok(await p.locator('text=Your ledger is empty').count()>0,'empty state for new account');
  // add customer
  await p.click('text=Add a customer'); await p.fill('#c-name','Ramesh Kumar'); await p.fill('#c-phone','9848012345'); await p.click('.modal-foot button:has-text("Add customer")');
  await p.waitForTimeout(500); await p.goto(U+'/app/customers'); await p.click('text=Ramesh Kumar'); await p.waitForSelector('text=Total credit given'); ok(true,'customer created, profile opened');
  // manual credit
  await p.click('text=Record credit'); await p.fill('#t-amt','1000'); await p.fill('#t-desc','rice'); await p.click('button:has-text("Save entry")');
  await p.waitForSelector('text=₹1,000'); await p.waitForTimeout(700); ok(await p.locator('.stat:has-text("Outstanding balance") b').innerText()==='₹1,000','balance ₹1,000 after credit');
  // duplicate guard
  await p.click('text=Record credit'); await p.fill('#t-amt','1000'); await p.click('button:has-text("Save entry")'); await p.waitForTimeout(800);
  ok(await p.locator('text=Save anyway').count()>0,'duplicate warning shown'); await p.keyboard.press('Escape');
  // voice
  await p.goto(U+'/app/voice'); await p.waitForSelector('.vp');
  await p.fill('.vp-type input','Add 500 rupees credit to Ramesh'); await p.click('.vp-type button');
  await p.waitForSelector('.pending'); ok(await p.locator('.pending').innerText().then(t=>t.includes('₹500')&&t.includes('Ramesh Kumar')),'voice: confirmation card shown');
  await p.goto(U+'/app/customers'); ok(await p.locator('tr:has-text("Ramesh") .strong').innerText()==='₹1,000','NOT saved before confirm (balance still ₹1,000)');
  await p.goto(U+'/app/voice'); await p.fill('.vp-type input','Add 500 rupees credit to Ramesh'); await p.click('.vp-type button');
  await p.click('.pending button:has-text("Confirm")'); await p.waitForSelector('.tone-done'); ok(true,'voice: confirmed -> Done message');
  await p.fill('.vp-type input','Ramesh paid 300 rupees'); await p.click('.vp-type button'); await p.click('.pending:not(.is-confirmed) button:has-text("Confirm")'); await p.waitForTimeout(600);
  await p.fill('.vp-type input','How much does Ramesh owe?'); await p.click('.vp-type button'); await p.waitForSelector('.data-card.balance');
  ok((await p.locator('.data-card.balance').innerText()).includes('₹1,200'),'voice balance = 1000+500-300 = ₹1,200');
  await p.fill('.vp-type input','Ramesh paid'); await p.click('.vp-type button'); await p.waitForSelector('text=How much');
  ok(true,'missing amount -> follow-up question');
  await p.fill('.vp-type input','50'); await p.click('.vp-type button'); await p.waitForSelector('.pending:not(.is-confirmed)'); await p.click('.pending:not(.is-confirmed) button:has-text("Cancel")'); await p.waitForSelector('.msg-bot:has-text("రద్దు")');
  ok(true,'cancelled transaction not saved');
  await p.goto(U+'/app/transactions'); await p.waitForSelector('tbody tr'); ok(await p.locator('tbody tr').count()===3,'3 transactions in history (1 manual credit, 1 voice credit, 1 voice payment)');
  await p.click('tbody tr:first-child'); await p.click('button:has-text("Reverse")'); await p.click('.modal-foot button:has-text("Reverse entry")'); await p.waitForTimeout(700);
  await p.goto(U+'/app/customers'); ok(await p.locator('tr:has-text("Ramesh") .strong').innerText()==='₹1,500','reversing the payment restores ₹1,500');
  await p.goto(U+'/app/reports'); await p.waitForSelector('.stat'); ok((await p.locator('.stats').innerText()).includes('₹1,500'),'report shows credit total ₹1,500');
  const dl = p.waitForEvent('download'); await p.click('button:has-text("Transactions CSV")'); const d=await dl; ok(d.suggestedFilename().endsWith('.csv'),'CSV export downloads');
  await p.goto(U+'/app/payments'); await p.waitForSelector('tbody tr'); ok(await p.locator('text=Ramesh Kumar').count()>0,'payments lists Ramesh'); await p.click('button:has-text("Remind")'); await p.waitForFunction(()=>document.querySelector('#rem-text')?.value.length>10);
  ok((await p.inputValue('#rem-text')).includes('Ramesh'),'reminder generated (Telugu default from profile)');
  await p.keyboard.press('Escape');
  await p.reload(); await p.waitForSelector('tbody tr'); ok(true,'refresh keeps session + data');
  await p.goto(U+'/app'); await p.waitForSelector('.stat'); ok((await p.locator('.stats').innerText()).includes('₹1,500'),'dashboard outstanding = ₹1,500 from stored data');
  await p.goto(U+'/app/settings'); await p.click('button:has-text("Sign out") >> nth=0'); await p.waitForURL(U+'/'); ok(true,'sign out');
  await p.goto(U+'/app'); await p.waitForURL('**/signin'); ok(true,'after sign out /app is protected');
  await p.goto(U+'/signin'); await p.fill('#a-email',email); await p.fill('#a-pw','wrongpass1'); await p.click('button[type=submit]'); await p.waitForTimeout(800); ok(await p.locator('text=Email or password is incorrect').count()>0,'wrong password rejected');
  await p.click('text=Try the demo account'); await p.waitForURL(/\/app$/); await p.waitForSelector('.stat'); ok(await p.locator('.demo-tag').count()>0,'demo account shows Sample tags');
  const m = await ctx.newPage({viewport:{width:390,height:844}}); await m.setViewportSize({width:390,height:844}); m.on('pageerror',e=>errs.push(e.message));
  for (const r of ['/app','/app/voice','/app/customers','/app/transactions','/app/payments','/app/reports','/app/settings']) { await m.goto(U+r); await m.waitForTimeout(700); const w=await m.evaluate(()=>document.documentElement.scrollWidth); ok(w<=391,`mobile no h-scroll ${r} (${w})`); if(r==='/app'||r==='/app/voice'||r==='/app/customers') await m.screenshot({path:`${SHOTS}/mob${r.replace(/\//g,'-')}.png`}); }
  await p.goto(U+'/app'); await p.waitForTimeout(800); await p.screenshot({path:''+SHOTS+'/dash.png'});
  await p.goto(U+'/app/voice'); await p.waitForTimeout(500); await p.screenshot({path:''+SHOTS+'/voice.png'});
  await p.goto(U+'/app/reports'); await p.waitForTimeout(800); await p.screenshot({path:''+SHOTS+'/reports.png'});
  ok(errs.length===0,'no console/page errors '+JSON.stringify(errs));
  await b.close();
})().catch(e=>{console.log('CRASH',e.message.split('\n').slice(0,6).join('\n'));process.exit(1)});
