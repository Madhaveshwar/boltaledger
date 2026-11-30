import { useState } from "react";
import { LuDownload, LuLogOut, LuSparkles, LuTrash2 } from "react-icons/lu";
import { api, ApiError } from "../lib/api";
import { emitLedgerChange, useLocal } from "../lib/bus";
import { useAuth } from "../lib/auth";
import { BUSINESS_TYPES } from "../lib/format";
import { speak, ttsSupported, cloudRecordingSupported } from "../lib/speech";
import { useNav } from "../lib/router";
import { useToast } from "../lib/toast";
import type { Lang } from "../lib/types";
import { Button, Field, PasswordInput } from "../ui/primitives";
import { ConfirmModal } from "../app/forms";

export function Settings() {
  const { profile, setProfile, caps, signOut } = useAuth(); const toast = useToast(); const { go } = useNav();
  const p = profile!;
  const [shop, setShop] = useState({ shop_name: p.shop_name, owner_name: p.owner_name, business_type: p.business_type, language: p.language as Lang, phone: p.phone ?? "" });
  const [errs, setErrs] = useState<Record<string, string>>({}); const [busy, setBusy] = useState("");
  const [spokenYes, setSpokenYes] = useLocal("bolta.spokenYes", false);
  const [pw, setPw] = useState({ current: "", next: "" }); const [pwErr, setPwErr] = useState<Record<string, string>>({});
  const [del, setDel] = useState(false); const [delPw, setDelPw] = useState(""); const [clear, setClear] = useState(false);

  const save = async (e: any) => {
    e.preventDefault(); setErrs({});
    if (!shop.shop_name.trim()) return setErrs({ shop_name: "Enter your shop name." });
    if (!shop.owner_name.trim()) return setErrs({ owner_name: "Enter the owner's name." });
    setBusy("shop");
    try { setProfile(await api.updateProfile({ ...shop, phone: shop.phone.trim() || null } as any)); toast.ok("Shop profile saved"); }
    catch (er: any) { setErrs(er instanceof ApiError && Object.keys(er.fields).length ? er.fields : { form: er.message }); } finally { setBusy(""); }
  };
  const patch = async (b: any, msg?: string) => { try { setProfile(await api.updateProfile(b)); msg && toast.ok(msg); } catch (e: any) { toast.err(e.message); } };
  const changePw = async (e: any) => {
    e.preventDefault(); setPwErr({});
    if (!pw.current) return setPwErr({ current: "Enter your current password." });
    if (pw.next.length < 8 || !/[A-Za-z]/.test(pw.next) || !/\d/.test(pw.next)) return setPwErr({ next: "Use at least 8 characters with a letter and a number." });
    setBusy("pw");
    try { await api.changePassword(pw.current, pw.next); toast.ok("Password changed"); setPw({ current: "", next: "" }); }
    catch (er: any) { setPwErr(er.fields?.current_password ? { current: er.fields.current_password } : { form: er.message }); } finally { setBusy(""); }
  };
  const dl = async (k: string, fn: () => Promise<void>) => { setBusy(k); try { await fn(); toast.ok("Download started"); } catch (e: any) { toast.err(e.message); } finally { setBusy(""); } };

  return (
    <div className="page narrow">
      <div className="page-head"><div><h2>Settings</h2><p className="muted">Signed in as {p.email}{p.is_demo_account && " (shared demo account)"}</p></div></div>

      <section className="card" id="shop"><h3>Shop profile</h3>
        <form onSubmit={save} noValidate>{errs.form && <div className="form-err">{errs.form}</div>}
          <div className="grid2"><Field label="Shop name" error={errs.shop_name} htmlFor="s-shop"><input id="s-shop" value={shop.shop_name} onChange={(e) => setShop({ ...shop, shop_name: e.target.value })} maxLength={80} /></Field>
            <Field label="Owner name" error={errs.owner_name} htmlFor="s-own"><input id="s-own" value={shop.owner_name} onChange={(e) => setShop({ ...shop, owner_name: e.target.value })} maxLength={80} /></Field>
            <Field label="Business type" htmlFor="s-bt"><select id="s-bt" value={shop.business_type} onChange={(e) => setShop({ ...shop, business_type: e.target.value })}>{BUSINESS_TYPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
            <Field label="Phone (optional)" error={errs.phone} htmlFor="s-ph"><input id="s-ph" inputMode="tel" value={shop.phone} onChange={(e) => setShop({ ...shop, phone: e.target.value })} /></Field>
            <Field label="Preferred language" hint="Used for reminders and assistant replies" htmlFor="s-lang"><select id="s-lang" value={shop.language} onChange={(e) => setShop({ ...shop, language: e.target.value as Lang })}><option value="en">English</option><option value="hi">हिन्दी (Hindi)</option><option value="te">తెలుగు (Telugu)</option></select></Field>
            <Field label="Currency" hint="Indian rupees is the only currency for now" htmlFor="s-cur"><select id="s-cur" value="INR" disabled><option value="INR">₹ Indian Rupee (INR)</option></select></Field></div>
          <Button type="submit" loading={busy === "shop"}>Save profile</Button></form></section>

      <section className="card" id="voice"><h3>Voice settings</h3>
        <ul className="setting-list">
          <li><div><b>Speak replies aloud</b><small>{ttsSupported ? "The assistant reads its answers out in your language." : "Not supported by this browser."}</small></div><Switch on={p.voice_replies} disabled={!ttsSupported} onChange={(v) => patch({ voice_replies: v })} label="Speak replies aloud" /></li>
          <li><div><b>Speaking speed</b><small>{p.voice_rate.toFixed(1)}×</small></div><input type="range" min={0.6} max={1.4} step={0.1} value={p.voice_rate} onChange={(e) => patch({ voice_rate: Number(e.target.value) })} aria-label="Speaking speed" className="range" /><Button size="sm" variant="ghost" onClick={() => speak("Namaste! BoltaLedger here. Ramesh ke khate me paanch sau rupaye.", "en-IN", p.voice_rate)} disabled={!ttsSupported}>Test</Button></li>
          <li><div><b>Confirm by saying “yes”</b><small>Off by default. When on, saying a short “yes / haan / avunu” saves the pending entry. Tapping Confirm always works. Saved on this device.</small></div><Switch on={spokenYes} onChange={setSpokenYes} label="Confirm by saying yes" /></li>
          <li><div><b>Speech recognition</b><small>{caps?.cloud_transcription ? "Cloud (Whisper) is configured on this server." : "Cloud transcription isn't configured on this server (set OPENAI_API_KEY to enable Whisper)."}</small></div>
            <select value={p.transcription} aria-label="Speech recognition engine" onChange={(e) => patch({ transcription: e.target.value }, "Saved")} disabled={!caps?.cloud_transcription || !cloudRecordingSupported}><option value="browser">Browser microphone</option><option value="cloud">Cloud (Whisper)</option></select></li>
        </ul></section>

      <section className="card" id="data"><h3>Your data</h3>
        <p className="muted">Download everything you've recorded. CSV opens in Excel or Google Sheets.</p>
        <div className="head-actions" style={{ margin: "12px 0 18px" }}>
          <Button variant="ghost" icon={<LuDownload />} loading={busy === "csv"} onClick={() => dl("csv", () => api.exportCsv("transactions"))}>Transactions (CSV)</Button>
          <Button variant="ghost" icon={<LuDownload />} loading={busy === "json"} onClick={() => dl("json", () => api.exportAll())}>Full backup (JSON)</Button></div>
        <h4>Sample data</h4><p className="muted">Example customers and entries, always tagged “Sample”. Clearing removes only the samples — your own records stay.</p>
        <div className="head-actions" style={{ marginTop: 12 }}>
          <Button variant="ghost" icon={<LuSparkles />} loading={busy === "load"} onClick={async () => { setBusy("load"); try { await api.loadSample(); emitLedgerChange(); toast.ok("Sample data added"); } catch (e: any) { toast.err(e.message); } finally { setBusy(""); } }}>Load sample data</Button>
          <Button variant="ghost" icon={<LuTrash2 />} onClick={() => setClear(true)}>Clear sample data</Button></div></section>

      <section className="card" id="account"><h3>Account</h3>
        {p.is_demo_account ? <p className="muted">You're using the shared demo account, so password changes and deletion are turned off.</p> : (
          <form onSubmit={changePw} noValidate style={{ maxWidth: 420 }}>{pwErr.form && <div className="form-err">{pwErr.form}</div>}
            <Field label="Current password" error={pwErr.current} htmlFor="pw-c"><PasswordInput id="pw-c" value={pw.current} onChange={(v: string) => setPw({ ...pw, current: v })} autoComplete="current-password" /></Field>
            <Field label="New password" error={pwErr.next} hint="At least 8 characters, with a letter and a number" htmlFor="pw-n"><PasswordInput id="pw-n" value={pw.next} onChange={(v: string) => setPw({ ...pw, next: v })} autoComplete="new-password" /></Field>
            <Button type="submit" variant="ghost" loading={busy === "pw"}>Change password</Button></form>)}
        <div className="head-actions" style={{ marginTop: 20 }}><Button variant="ghost" icon={<LuLogOut />} onClick={async () => { await signOut(); go("/"); }}>Sign out</Button>
          {!p.is_demo_account && <Button variant="danger" icon={<LuTrash2 />} onClick={() => setDel(true)}>Delete account</Button>}</div></section>

      {clear && <ConfirmModal title="Clear sample data?" confirmLabel="Clear samples" danger onClose={() => setClear(false)} body={<p>This removes every customer and transaction tagged “Sample”. Anything you entered yourself stays.</p>}
        onConfirm={async () => { await api.clearSample(); emitLedgerChange(); toast.ok("Sample data cleared"); setClear(false); }} />}
      {del && <ConfirmModal title="Delete your account?" confirmLabel="Delete everything" danger onClose={() => setDel(false)}
        body={<><p>This permanently deletes your account, customers and all transactions. Download a backup first if you might need them.</p><div className="field" style={{ marginTop: 12 }}><label htmlFor="del-pw">Enter your password to confirm</label><PasswordInput id="del-pw" value={delPw} onChange={setDelPw} autoComplete="current-password" /></div></>}
        onConfirm={async () => { await api.deleteAccount(delPw); await signOut(); go("/"); }} />}
    </div>
  );
}
function Switch({ on, onChange, label, disabled }: { on: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean }) {
  return <button role="switch" aria-checked={on} aria-label={label} disabled={disabled} className={`switch ${on ? "on" : ""}`} onClick={() => onChange(!on)}><i /></button>;
}
