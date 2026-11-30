import { useState } from "react";
import { LuSparkles } from "react-icons/lu";
import { api, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { BUSINESS_TYPES } from "../lib/format";
import { useNav } from "../lib/router";
import { Button, Field, Logo } from "../ui/primitives";

export function Onboarding() {
  const { setProfile, profile, signOut } = useAuth(); const { go } = useNav();
  const [f, setF] = useState({ shop_name: profile?.shop_name ?? "", owner_name: profile?.owner_name ?? "", business_type: "kirana", language: "en", phone: "" });
  const [sample, setSample] = useState(false); const [errs, setErrs] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false);
  const submit = async (e: any) => {
    e.preventDefault(); const er: Record<string, string> = {};
    if (!f.shop_name.trim()) er.shop_name = "Enter your shop's name."; if (!f.owner_name.trim()) er.owner_name = "Enter your name.";
    if (f.phone && !/^(\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}$/.test(f.phone.trim())) er.phone = "Enter a 10-digit Indian mobile number, or leave it empty.";
    setErrs(er); if (Object.keys(er).length) return;
    setBusy(true);
    try { setProfile(await api.onboard({ ...f, phone: f.phone.trim() || null, currency: "INR", load_sample_data: sample })); go("/app", { replace: true }); }
    catch (x: any) { setErrs(x instanceof ApiError && Object.keys(x.fields).length ? x.fields : { form: x.message }); } finally { setBusy(false); }
  };
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="onb"><div className="onb-card">
      <Logo size={36} /><h1>Tell us about your shop</h1><p className="muted">This takes a minute and you can change everything later in Settings.</p>
      <form onSubmit={submit} noValidate>{errs.form && <div className="form-err">{errs.form}</div>}
        <Field label="Shop name" error={errs.shop_name} htmlFor="o-shop"><input id="o-shop" value={f.shop_name} onChange={set("shop_name")} maxLength={80} placeholder="e.g. Sri Lakshmi Kirana Store" autoFocus /></Field>
        <div className="grid2"><Field label="Owner name" error={errs.owner_name} htmlFor="o-own"><input id="o-own" value={f.owner_name} onChange={set("owner_name")} maxLength={80} /></Field>
          <Field label="Phone (optional)" error={errs.phone} htmlFor="o-ph"><input id="o-ph" inputMode="tel" value={f.phone} onChange={set("phone")} placeholder="98480 12345" /></Field>
          <Field label="Business type" htmlFor="o-bt"><select id="o-bt" value={f.business_type} onChange={set("business_type")}>{BUSINESS_TYPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
          <Field label="Preferred language" htmlFor="o-lang"><select id="o-lang" value={f.language} onChange={set("language")}><option value="en">English</option><option value="hi">हिन्दी (Hindi)</option><option value="te">తెలుగు (Telugu)</option></select></Field></div>
        <Field label="Currency" hint="Indian rupees (₹)" htmlFor="o-cur"><select id="o-cur" disabled value="INR"><option value="INR">₹ Indian Rupee (INR)</option></select></Field>
        <label className="check"><input type="checkbox" checked={sample} onChange={(e) => setSample(e.target.checked)} /><span><b><LuSparkles className="inl" /> Add sample customers &amp; entries</b><small>So the dashboard isn't empty while you explore. Tagged “Sample”; clear them any time in Settings.</small></span></label>
        <Button type="submit" size="lg" loading={busy} className="full">Open my ledger</Button>
        <button type="button" className="text-btn" onClick={async () => { await signOut(); go("/"); }}>Sign out</button>
      </form></div></div>
  );
}
