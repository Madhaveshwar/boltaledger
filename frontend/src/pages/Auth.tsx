import { useState } from "react";
import { LuArrowLeft, LuShieldCheck, LuZap } from "react-icons/lu";
import { api, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Link, useNav } from "../lib/router";
import { Button, Field, Logo, PasswordInput } from "../ui/primitives";

const emailOk = (e: string) => /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(e.trim());
export function AuthPage({ mode }: { mode: "signin" | "signup" }) {
  const { adopt, caps } = useAuth(); const { go } = useNav();
  const up = mode === "signup";
  const [email, setEmail] = useState(""); const [pw, setPw] = useState(""); const [pw2, setPw2] = useState("");
  const [errs, setErrs] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [demoBusy, setDemoBusy] = useState(false);
  const after = (s: any) => { adopt(s); go(s.profile.onboarded ? "/app" : "/onboarding", { replace: true }); };
  const submit = async (e: any) => {
    e.preventDefault(); const er: Record<string, string> = {};
    if (!emailOk(email)) er.email = "Enter a valid email address.";
    if (!pw) er.password = "Enter your password.";
    else if (up && (pw.length < 8 || !/[A-Za-z]/.test(pw) || !/\d/.test(pw))) er.password = "Use at least 8 characters, with a letter and a number.";
    if (up && pw2 !== pw) er.confirm = "Passwords don't match.";
    setErrs(er); if (Object.keys(er).length) return;
    setBusy(true);
    try { after(up ? await api.signup(email.trim(), pw) : await api.login(email.trim(), pw)); }
    catch (x: any) { setErrs(x instanceof ApiError && Object.keys(x.fields).length ? { ...x.fields, form: x.fields.email || x.fields.password ? "" : x.message } : { form: x.message }); }
    finally { setBusy(false); }
  };
  const demo = async () => { setDemoBusy(true); try { after(await api.demoLogin()); } catch (x: any) { setErrs({ form: x.message }); } finally { setDemoBusy(false); } };
  return (
    <div className="auth">
      <div className="auth-art"><Link to="/" className="auth-back"><LuArrowLeft /> Back to home</Link>
        <div><Logo light size={40} /><h2>Forget the notebook.<br />Just speak.</h2><p>Track udhaar, record payments and see who owes you what — in Telugu, Hindi or English.</p>
          <ul><li><LuZap /> Set up in under two minutes</li><li><LuShieldCheck /> Passwords are hashed on the server; your ledger is private to your account</li></ul></div></div>
      <div className="auth-form">
        <form onSubmit={submit} noValidate className="auth-card">
          <h1>{up ? "Create your account" : "Welcome back"}</h1><p className="muted">{up ? "Free to start. No card needed." : "Sign in to open your ledger."}</p>
          {errs.form && <div className="form-err" role="alert">{errs.form}</div>}
          <Field label="Email" error={errs.email} htmlFor="a-email"><input id="a-email" type="email" autoComplete="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" /></Field>
          <Field label="Password" error={errs.password} hint={up ? "At least 8 characters, with a letter and a number" : undefined} htmlFor="a-pw"><PasswordInput id="a-pw" value={pw} onChange={setPw} autoComplete={up ? "new-password" : "current-password"} /></Field>
          {up && <Field label="Confirm password" error={errs.confirm} htmlFor="a-pw2"><PasswordInput id="a-pw2" value={pw2} onChange={setPw2} autoComplete="new-password" /></Field>}
          <Button type="submit" size="lg" loading={busy} className="full">{up ? "Create account" : "Sign in"}</Button>
          {caps?.demo_mode && <>
            <div className="or"><span>or</span></div>
            <Button type="button" variant="ghost" size="lg" loading={demoBusy} onClick={demo} className="full">Try the demo account</Button>
            <p className="field-msg center">Demo shop with sample data. {caps.demo_login && <>Login: <code>{caps.demo_login.email}</code> / <code>{caps.demo_login.password}</code></>}</p></>}
          <p className="switch-link">{up ? <>Already have an account? <Link to="/signin" className="link">Sign in</Link></> : <>New to BoltaLedger? <Link to="/signup" className="link">Create an account</Link></>}</p>
        </form>
      </div>
    </div>
  );
}
