const { chromium } = require('playwright'); const U=(process.env.BASE_URL||'http://localhost:8000'); const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c) process.exitCode=1;};
const phase=process.argv[2]; const email=process.env.PERSIST_EMAIL||'persist@example.com';
(async()=>{ const b=await chromium.launch(); const ctx=await b.newContext({viewport:{width:1300,height:860}}); await ctx.route(/fonts\.(googleapis|gstatic)\.com/, r=>r.abort()); const p=await ctx.newPage(); p.setDefaultTimeout(20000);
 const tok=async()=>p.evaluate(()=>localStorage.getItem('bolta.token'));
 const api=async(path)=>p.evaluate(async(path)=>{const t=localStorage.getItem('bolta.token'); return (await fetch('/api'+path,{headers:{Authorization:'Bearer '+t}})).json()},path);
 if(phase==='create'){
  await p.goto(U+'/signup'); await p.fill('#a-email',email); await p.fill('#a-pw','Secret123'); await p.fill('#a-pw2','Secret123'); await p.click('button[type=submit]'); await p.waitForURL('**/onboarding');
  await p.fill('#o-shop','Persist Store'); await p.fill('#o-own','Asha'); await p.click('button[type=submit]'); await p.waitForURL(/\/app$/);
  await p.goto(U+'/app/voice'); await p.waitForSelector('.vp');
  for (const t of ['Add a new customer named Kiran','Kiran ki 750 rupees udhaar likho','Kiran paid 250 rupees']) { await p.fill('.vp-type input',t); await p.click('.vp-type button'); await p.waitForSelector('.pending:not(.is-confirmed):not(.is-cancelled)'); await p.click('.pending:not(.is-confirmed):not(.is-cancelled) button:has-text("Confirm")'); await p.waitForSelector('.pending.is-confirmed >> nth=-1'); await p.waitForTimeout(500); }
  const c=(await api('/customers')).items[0]; ok(c.name==='Kiran'&&c.balance_paise===50000,'created via voice: Kiran owes ₹500 (750-250)');
  await p.reload(); await p.waitForSelector('.vp'); ok((await tok())!==null,'refresh keeps you signed in'); await p.goto(U+'/app/customers'); await p.waitForSelector('text=Kiran'); ok(true,'customer visible after refresh');
  await p.goto(U+'/app/settings'); await p.click('button:has-text("Sign out") >> nth=-1'); await p.waitForURL(U+'/'); ok(await tok()===null,'signed out: token cleared');
 } else {
  await p.goto(U+'/signin'); await p.fill('#a-email',email); await p.fill('#a-pw','Secret123'); await p.click('button[type=submit]'); await p.waitForURL(/\/app$/); await p.waitForSelector('.stat');
  const c=(await api('/customers')).items; ok(c.length===1&&c[0].balance_paise===50000,'['+phase+'] after sign-in: Kiran still owes ₹500');
  const t=await api('/transactions'); ok(t.total===2,'['+phase+'] 2 transactions persisted (credit 750, payment 250)');
  ok((await p.innerText('.stats')).includes('₹500'),'['+phase+'] dashboard shows ₹500 outstanding');
  const prof=await api('/auth/me'); ok(prof.profile.shop_name==='Persist Store','['+phase+'] onboarding profile persisted');
 }
 await b.close(); })().catch(e=>{console.log('CRASH',e.message.split('\n')[0]);process.exit(1)});
