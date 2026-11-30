import { useEffect, useMemo, useRef, useState } from "react";
import { LuArrowRight, LuMic, LuMenu, LuX, LuNotebookPen, LuCalculator, LuClock, LuEraser, LuUsers, LuHandCoins, LuBanknote, LuChartColumn, LuLanguages, LuShieldCheck, LuLock, LuKeyRound, LuServer, LuDownload, LuMessageCircle, LuCheck, LuChevronDown, LuPlay, LuBadgeCheck, LuHeart } from "react-icons/lu";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { inr } from "../lib/format";
import { Link, useNav } from "../lib/router";
import type { ConfirmResult, Interpretation, Reply, ReplyLang, SandboxCustomer } from "../lib/types";
import { VoicePanel, type VoiceAdapter } from "../ui/VoicePanel";
import { Logo, cx } from "../ui/primitives";

const NAV = [["features", "Features"], ["how", "How It Works"], ["languages", "Languages"], ["benefits", "Benefits"]];

export function Landing() {
  const { profile } = useAuth(); const { go } = useNav();
  const [open, setOpen] = useState(false); const [scrolled, setScrolled] = useState(false); const [prog, setProg] = useState(0); const [spy, setSpy] = useState("");
  useEffect(() => { const f = () => { setScrolled(scrollY > 8); const h = document.documentElement.scrollHeight - innerHeight; setProg(h > 0 ? scrollY / h : 0); let cur = ""; for (const [id] of NAV) { const el = document.getElementById(id); if (el && el.getBoundingClientRect().top < innerHeight * 0.4) cur = id; } setSpy(cur); }; f(); addEventListener("scroll", f, { passive: true }); return () => removeEventListener("scroll", f); }, []);
  useEffect(() => { document.title = "BoltaLedger — Your Business. Your Voice. Your Ledger."; }, []);
  const start = profile ? "/app" : "/signup";
  const jump = (id: string) => { setOpen(false); go(`/#${id}`); };
  return (
    <div className="land">
      <a href="#main-land" className="skip">Skip to content</a>
      <header className={cx("nav", scrolled && "nav-s")}>
        <div className="progress" style={{ transform: `scaleX(${prog})` }} aria-hidden />
        <div className="wrap nav-in">
          <Link to="/" aria-label="BoltaLedger home"><Logo /></Link>
          <nav className="nav-links" aria-label="Primary">{NAV.map(([id, l]) => <a key={id} href={`#${id}`} className={spy === id ? "on" : ""} onClick={(e) => { e.preventDefault(); jump(id); }}>{l}</a>)}</nav>
          <div className="nav-cta">{profile ? <Link to="/app" className="btn btn-primary btn-sm"><span className="hide-xs">Open </span>Dashboard</Link> : <><Link to="/signin" className="nav-signin">Sign In</Link><Link to="/signup" className="btn btn-primary btn-sm">Get Started</Link></>}
            <button className="icon-btn nav-burger" aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <LuX /> : <LuMenu />}</button></div>
        </div>
        {open && <div className="nav-sheet">{NAV.map(([id, l]) => <a key={id} href={`#${id}`} onClick={(e) => { e.preventDefault(); jump(id); }}>{l}</a>)}{!profile && <Link to="/signin">Sign In</Link>}<Link to={start} className="btn btn-primary">{profile ? "Open dashboard" : "Get Started"}</Link></div>}
      </header>
      <main id="main-land">
        <Hero start={start} />
        <div className="strip"><div className="wrap strip-in"><span>Built for the counter of</span>{["Kirana & grocery", "Vegetable vendors", "Dairy & milk", "Tailors", "Medical stores", "Tea stalls"].map((x) => <b key={x}>{x}</b>)}</div></div>
        <Problem />
        <Solution />
        <How />
        <Demo />
        <Features />
        <Languages />
        <Benefits />
        <Security />
        <Faq />
        <FinalCta start={start} />
      </main>
      <Footer />
    </div>
  );
}

function Reveal({ children, className, delay = 0 }: { children: any; className?: string; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null); const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    if (!("IntersectionObserver" in window)) return setShown(true);
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setShown(true); io.disconnect(); } }, { threshold: 0.12 });
    io.observe(el); return () => io.disconnect();
  }, []);
  return <div ref={ref} className={cx("reveal", shown && "in", className)} style={{ transitionDelay: `${delay}ms` }}>{children}</div>;
}
const Head = ({ eyebrow, title, sub, center = true }: { eyebrow: string; title: string; sub?: string; center?: boolean }) => (
  <div className={cx("sec-head", center && "center")}><span className="eyebrow">{eyebrow}</span><h2>{title}</h2>{sub && <p>{sub}</p>}</div>
);

/* ───────── hero ───────── */
const SCRIPT = [
  { who: "you", text: "Ramesh ki 500 rupees udhaar add cheyyi" },
  { who: "bot", text: "Ramesh account lo ₹500 credit add cheyyala?", confirm: true },
  { who: "bot", text: "Done! ₹500 credit added to Ramesh's account.", done: true },
];
function Hero({ start }: { start: string }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches; if (reduce) { setStep(3); return; }
    const t = setInterval(() => setStep((s) => (s >= 4 ? 0 : s + 1)), 2400); return () => clearInterval(t);
  }, []);
  const saved = step >= 3;
  return (
    <section className="hero">
      <div className="hero-bg" aria-hidden><i className="blob b1" /><i className="blob b2" /><svg className="ruled" width="100%" height="100%"><defs><pattern id="rl" width="100%" height="34" patternUnits="userSpaceOnUse"><line x1="0" y1="33" x2="100%" y2="33" stroke="#0F3D2E" strokeOpacity=".05" /></pattern></defs><rect width="100%" height="100%" fill="url(#rl)" /></svg></div>
      <div className="wrap hero-in">
        <div className="hero-copy">
          <span className="badge"><LuLanguages /> Telugu · Hindi · English · and your mix of them</span>
          <h1>Your Business.<br />Your Voice.<br /><em>Your Ledger.</em></h1>
          <p className="lead">Forget the notebook. Just speak, and BoltaLedger takes care of your business accounts. Track udhaar, record payments, and manage customers in your own language.</p>
          <div className="hero-ctas"><Link to={start} className="btn btn-primary btn-lg">Start Managing Free <LuArrowRight /></Link><a href="#how" className="btn btn-ghost btn-lg" onClick={(e) => { e.preventDefault(); document.getElementById("how")?.scrollIntoView({ behavior: "smooth" }); }}><LuPlay /> See How It Works</a></div>
          <ul className="hero-points"><li><LuCheck /> Nothing saved until you confirm</li><li><LuCheck /> Works with typing too</li><li><LuCheck /> Export your data any time</li></ul>
        </div>
        <div className="hero-preview" aria-label="Product preview (illustrative sample data)">
          <div className="dash-mock">
            <div className="mock-bar"><i /><i /><i /><span>Sri Lakshmi Kirana Store</span><em>Preview</em></div>
            <div className="mock-body">
              <div className="mock-cards">
                {[["Ramesh Kumar", saved ? 1740 + 500 : 1740, "Part-paid"], ["Sita Devi", 477, "Pending"], ["Venkat Rao", 3486, "Overdue"]].map(([n, b, s]: any) => (
                  <div key={n} className={cx("mock-card", n === "Ramesh Kumar" && saved && "flash")}><small>{n}</small><b>{inr(b * 100)}</b><span className={`pill pill-${s === "Overdue" ? "overdue" : "partial"}`}>{s}</span></div>))}
              </div>
              <div className="mock-txn"><span className={cx("dot t-credit")} /><div><b>Latest: Ramesh Kumar</b><small>{saved ? "Credit ₹500 · just now" : "Payment ₹300 · 2 hrs ago"}</small></div><b className={saved ? "" : "pos"}>{saved ? "+₹500" : "−₹300"}</b></div>
              <div className="mock-voice">
                <div className="mock-chat">
                  {SCRIPT.slice(0, Math.min(step, 3)).map((m, i) => (
                    <div key={i} className={cx("mock-msg", m.who === "you" ? "me" : "bot", m.done && "done")}>{m.text}{m.confirm && step === 2 && <span className="mock-btns"><b>Confirm</b><u>Cancel</u></span>}</div>))}
                  {step === 0 && <div className="mock-msg bot hint">Tap the mic and speak…</div>}
                </div>
                <div className={cx("mock-mic", (step === 0 || step === 1) && "live")}><div className="wave sm" aria-hidden>{Array.from({ length: 15 }, (_, i) => <i key={i} style={{ animationDelay: `${(i % 7) * 0.1}s`, ["--h" as any]: `${30 + ((i * 41) % 60)}%` }} />)}</div><span className="mic sm"><LuMic /></span><small>{step === 0 || step === 1 ? "Listening… Speak naturally." : step === 2 ? "Waiting for your confirmation" : "Saved to ledger"}</small></div>
              </div>
            </div>
          </div>
          <div className="float f1"><LuBadgeCheck /> ₹500 credit added</div><div className="float f2"><LuLanguages /> తెలుగు · हिन्दी · EN</div>
        </div>
      </div>
    </section>
  );
}

/* ───────── problem / solution ───────── */
function Problem() {
  const items = [[LuNotebookPen, "Pages get lost or smudged", "One wet monsoon or a missing notebook and months of udhaar vanish."], [LuCalculator, "Totals are done in your head", "Adding up a long page after a busy day invites small mistakes that add up."], [LuClock, "Finding a balance takes time", "Flipping pages while customers wait slows the counter down."], [LuEraser, "Entries can't be trusted", "Pages can be changed, and there's no record of what was corrected or why."]];
  return (
    <section className="sec sec-alt" id="problem"><div className="wrap">
      <Head eyebrow="The problem" title="Paper notebooks weren't built for a busy counter" sub="Millions of shopkeepers still write udhaar by hand. It works — until it doesn't." />
      <Reveal><div className="vs">
        <div className="vs-paper" aria-label="A paper notebook page with crossed-out entries and an uncertain total"><small>The notebook</small>
          <ul><li><span>Ramesh</span><span>500</span></li><li><span>Sita</span><span className="x">300</span><em>(cut?)</em></li><li><span>Ramesh</span><span>250</span></li><li><span>Venkat</span><span>1,2?0</span></li><li className="tot"><span>Total</span><span>≈ 2,2?0 …?</span></li></ul></div>
        <div className="vs-mid"><LuArrowRight /></div>
        <div className="vs-bolta"><small>BoltaLedger</small>
          <ul><li><span>Ramesh Kumar</span><b>₹750</b></li><li><span>Sita Devi</span><b>₹200 <i className="pill pill-settled">Part-paid</i></b></li><li><span>Venkat Rao</span><b>₹1,250</b></li><li className="tot"><span>Total outstanding</span><b>₹2,200</b></li></ul><p>Every total is computed from saved entries.</p></div>
      </div></Reveal>
      <div className="grid4" style={{ marginTop: 28 }}>{items.map(([I, t, d]: any, i) => <Reveal key={t} delay={i * 70}><div className="card pcard"><span className="ico-sq amber"><I /></span><h3>{t}</h3><p>{d}</p></div></Reveal>)}</div>
    </div></section>
  );
}
function Solution() {
  return (
    <section className="sec" id="solution"><div className="wrap sol">
      <Reveal><Head center={false} eyebrow="The solution" title="Talk to your ledger like you'd talk to an assistant" sub="Say what happened in the way you'd normally say it. BoltaLedger understands the customer and the amount, asks you to confirm, and updates the balance instantly." />
        <ul className="ticks"><li><LuCheck /> Understands udhaar, jama, baaki and payment</li><li><LuCheck /> Asks again when a name or amount isn't clear — never guesses</li><li><LuCheck /> Every balance is calculated from your saved entries</li></ul></Reveal>
      <Reveal delay={120}><div className="flow">
        <div className="flow-step"><span className="n">You say</span><q>Sita ne 200 rupees diye</q></div><div className="flow-arrow"><LuArrowRight /></div>
        <div className="flow-step"><span className="n">BoltaLedger asks</span><p>Record <b>₹200 payment</b> from <b>Sita Devi</b>?<span className="mock-btns"><b>Confirm</b><u>Cancel</u></span></p></div><div className="flow-arrow"><LuArrowRight /></div>
        <div className="flow-step ok"><span className="n">Ledger updated</span><p>Sita now owes <b>₹277</b></p></div></div></Reveal>
    </div></section>
  );
}
function How() {
  const steps = [["Tap the mic", "Press the big microphone and speak naturally — or type if you prefer.", LuMic], ["It understands", "Customer, amount and type (credit or payment) are picked out of what you said.", LuLanguages], ["You confirm", "A clear card shows exactly what will be saved. Nothing changes until you press Confirm.", LuBadgeCheck], ["Balance updates", "The ledger, dashboard and reports update at once, and the assistant replies out loud.", LuChartColumn]];
  return (
    <section className="sec sec-alt" id="how"><div className="wrap">
      <Head eyebrow="How it works" title="Four taps from words to ledger" />
      <ol className="steps">{steps.map(([t, d, I]: any, i) => <Reveal key={t} delay={i * 80}><li className="step"><span className="step-n">{i + 1}</span><div className="step-art"><I /></div><h3>{t}</h3><p>{d}</p></li></Reveal>)}</ol>
    </div></section>
  );
}

/* ───────── interactive demo (real server-side sandbox, nothing persisted) ───────── */
function Demo() {
  const { go } = useNav();
  const log = useRef<any[]>([]) as { current: any[] }; const [langId, setLangId] = useState("en"); const [custs, setCusts] = useState<SandboxCustomer[]>([]); const [flash, setFlash] = useState<number | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api.demoCustomers().then((r) => setCusts(r.customers)).catch(() => setErr("The live sandbox couldn't be reached. Start the backend to try it.")); }, []);
  const adapter: VoiceAdapter = useMemo(() => ({
    interpret: async (text, lang, ctx): Promise<Interpretation> => { const r = await api.demoInterpret(text, lang, log.current, ctx); if (r.customers) setCusts(r.customers); return r; },
    confirm: async (_id, summary, _dup): Promise<ConfirmResult> => {
      const r = await api.demoConfirm(summary, optLang(langId), log.current);
      log.current = [...log.current, r.applied]; if (r.customers) { setCusts(r.customers); const c = r.customers.find((x: any) => x.name === summary.customer_name); if (c) { setFlash(c.id); setTimeout(() => setFlash(null), 1400); } } return r;
    },
    cancel: async (): Promise<Reply> => CANCELLED[optLang(langId)],
  }), [langId]);
  return (
    <section className="sec" id="demo"><div className="wrap">
      <Head eyebrow="Try it now" title="Talk to a live demo shop" sub="This sandbox runs on the real BoltaLedger server but is isolated and temporary — nothing here is saved to any account." />
      {err && <div className="form-err center-box">{err}</div>}
      <div className="demo-grid">
        <Reveal><VoicePanel compact adapter={adapter} langId={langId} onLangChange={setLangId} voiceReplies={false} suggestions={["Add 500 rupees credit to Ramesh", "Sita paid 200 rupees", "How much does Venkat owe?", "Ramesh ki 300 udhaar likho", "Ramesh total balance entha?"]} welcome="Tap the mic, or try one of these. You'll get a confirmation card before anything changes." /></Reveal>
        <Reveal delay={100}><div className="card demo-books"><div className="card-head"><div><h3>Demo shop's balances</h3><p className="muted">Updates live as you confirm entries</p></div></div>
          <ul className="list">{custs.map((c) => <li key={c.id} className={flash === c.id ? "flash-row" : ""}><span className={`avatar av-${c.id % 5}`} style={{ width: 38, height: 38, fontSize: 14 }}>{c.name.split(" ").map((s) => s[0]).join("").slice(0, 2)}</span><div className="grow"><b>{c.name}</b><small>{c.balance_paise > 0 ? "Owes you" : "Settled"}</small></div><b className={c.balance_paise > 0 ? "owe" : "pos"}>{inr(Math.abs(c.balance_paise))}</b></li>)}</ul>
          <button className="btn btn-primary full" onClick={() => go("/signup")}>Like it? Start with your own shop <LuArrowRight /></button></div></Reveal>
      </div>
    </div></section>
  );
}
const CANCELLED: Record<ReplyLang, Reply> = {
  en: { text: "Okay, cancelled. Nothing was saved.", speech: "Okay, cancelled. Nothing was saved.", lang: "en-IN" },
  hi: { text: "ठीक है, रद्द कर दिया। कुछ सेव नहीं हुआ।", speech: "ठीक है, रद्द कर दिया। कुछ सेव नहीं हुआ।", lang: "hi-IN" },
  hinglish: { text: "Theek hai, cancel kar diya. Kuch save nahi hua.", speech: "ठीक है, रद्द कर दिया। कुछ सेव नहीं हुआ।", lang: "hi-IN" },
  te: { text: "సరే, రద్దు చేశాను. ఏమీ సేవ్ కాలేదు.", speech: "సరే, రద్దు చేశాను. ఏమీ సేవ్ కాలేదు.", lang: "te-IN" },
  tanglish: { text: "Sare, cancel chesanu. Em save kaaledu.", speech: "సరే, రద్దు చేశాను. ఏమీ సేవ్ కాలేదు.", lang: "te-IN" },
};
const optLang = (id: string): ReplyLang => (id === "hi" || id === "te" || id === "hinglish" || id === "tanglish" ? id : "en");

function Features() {
  const f = [[LuUsers, "Customer management", "Add customers, search, edit and see each person's full profile and history."], [LuHandCoins, "Udhaar tracking", "See who owes what, since when, with Pending, Part-paid and Overdue status."], [LuBanknote, "Payment recording", "Record partial or full payments by voice or form. Reverse mistakes safely."], [LuChartColumn, "Reports & exports", "Daily and monthly sales, collections, top balances — export to CSV."], [LuLanguages, "Multilingual voice", "Telugu, Hindi, English and mixed speech like Hinglish and Tanglish."], [LuMessageCircle, "Payment reminders", "Generate a polite reminder in your language, then copy it or open WhatsApp yourself."]];
  return (
    <section className="sec sec-alt" id="features"><div className="wrap"><Head eyebrow="Features" title="Everything the notebook did — and what it couldn't" />
      <div className="grid3">{f.map(([I, t, d]: any, i) => <Reveal key={t} delay={(i % 3) * 70}><div className="card fcard"><span className="ico-sq"><I /></span><h3>{t}</h3><p>{d}</p></div></Reveal>)}</div></div></section>
  );
}
function Languages() {
  const L = [["తెలుగు", "Telugu", "రమేష్ కి 500 రూపాయలు అప్పు రాయి", "Ramesh account lo ₹500 credit add cheyyala?"], ["हिन्दी", "Hindi", "रमेश की 500 रुपये उधार लिखो", "Ramesh Kumar ke khate me ₹500 udhaar likhun?"], ["English", "English", "Add 500 rupees credit to Ramesh", "Add ₹500 credit to Ramesh Kumar's account?"], ["Mixed", "Tanglish · Hinglish", "Ramesh total balance entha? · Sita ne 200 jama kiye", "Understands the way people really talk"]];
  return (
    <section className="sec" id="languages"><div className="wrap"><Head eyebrow="Languages" title="In the language you actually speak at the counter" sub="Choose Telugu, Hindi or English — or mix them freely. Replies come back in your language, on screen and aloud." />
      <div className="grid4">{L.map(([n, s, ask, ans], i) => <Reveal key={n} delay={i * 70}><div className="card lcard"><h3>{n}</h3><small>{s}</small><q>{ask}</q><p>{ans}</p></div></Reveal>)}</div>
      <p className="fine center">Speech recognition quality depends on your browser and microphone. If it mishears, you can always edit by typing — and you confirm every entry before it's saved.</p></div></section>
  );
}
function Benefits() {
  const b = [[LuClock, "Save time", "Say it in a sentence instead of writing, adding and checking totals by hand."], [LuCalculator, "Fewer calculation mistakes", "Balances are computed by the system from every saved entry — no mental arithmetic."], [LuHeart, "Simple for everyone", "Big buttons, spoken replies and your own language. If you can talk, you can use it."], [LuBanknote, "Collect more, awkwardly less", "See who's overdue at a glance and send a polite reminder in seconds."]];
  return (
    <section className="sec dark" id="benefits"><div className="wrap"><Head eyebrow="Benefits" title="More time for customers, less time with the notebook" />
      <div className="grid4">{b.map(([I, t, d]: any, i) => <Reveal key={t} delay={i * 70}><div className="bcard"><span className="ico-sq mint"><I /></span><h3>{t}</h3><p>{d}</p></div></Reveal>)}</div></div></section>
  );
}
function Security() {
  const s = [[LuKeyRound, "Passwords are hashed", "Passwords are salted and hashed with scrypt on the server. We never store them in plain text."], [LuLock, "Private to your account", "Every request is checked against a signed session, and every record is tied to your user — shops can't see each other's ledgers."], [LuServer, "AI keys stay on the server", "Language-model and transcription keys live in server environment variables and are never sent to your browser."], [LuBadgeCheck, "You approve every change", "The assistant only proposes an entry. It is saved after you press Confirm, and duplicates are blocked."], [LuMessageCircle, "No surprise messages", "BoltaLedger never sends SMS or WhatsApp on its own. You copy the reminder and send it yourself."], [LuDownload, "Your data is yours", "Export everything as CSV or JSON, or delete your account and records whenever you like."]];
  return (
    <section className="sec" id="security"><div className="wrap"><Head eyebrow="Privacy & security" title="Your customers' balances are sensitive. We treat them that way." />
      <div className="grid3">{s.map(([I, t, d]: any, i) => <Reveal key={t} delay={(i % 3) * 70}><div className="sec-item"><span className="ico-sq"><I /></span><div><h3>{t}</h3><p>{d}</p></div></div></Reveal>)}</div>
      <p className="fine center">Self-hosting? Run it behind HTTPS and set your own secret key — see the README for the production checklist.</p></div></section>
  );
}
function Faq() {
  const q = [["Do I need to be technical to use it?", "No. Tap the microphone and speak the way you normally would. If speech recognition isn't available on your phone or browser, you can type the same sentence instead."], ["Which languages are supported?", "Telugu, Hindi and English, including mixed speech such as Hinglish and Tanglish. Choose your language in the assistant; replies come back in that language."], ["Does it save things without asking me?", "Never. The assistant shows you the customer, amount and type, and only saves after you press Confirm. If a name or amount is unclear, it asks you a follow-up question."], ["What if it mishears an amount?", "You'll see the amount on the confirmation card before saving, so you can cancel and say it again. Saved entries can also be edited or reversed, and the history is kept."], ["Does it need the internet?", "Yes. The app, your ledger and speech recognition (in most browsers) need a connection."], ["Can I get my data out?", "Yes. Export transactions and reports as CSV, or download a full JSON backup from Settings."], ["Is it free?", "You can start free. This build has no paid plans or payment features."]];
  const [open, setOpen] = useState<number | null>(0);
  return (
    <section className="sec sec-alt" id="faq"><div className="wrap narrow-w"><Head eyebrow="FAQ" title="Questions shopkeepers ask" />
      <div className="faq">{q.map(([a, b], i) => (<div key={a} className={cx("faq-i", open === i && "open")}><h3><button aria-expanded={open === i} aria-controls={`faq-${i}`} onClick={() => setOpen(open === i ? null : i)}>{a}<LuChevronDown /></button></h3><div id={`faq-${i}`} role="region" className="faq-a"><p>{b}</p></div></div>))}</div></div></section>
  );
}
function FinalCta({ start }: { start: string }) {
  return (
    <section className="cta"><div className="wrap"><Reveal><div className="cta-box"><h2>Put the notebook away.</h2><p>Set up your shop in two minutes and record your first entry just by speaking.</p>
      <div className="hero-ctas center"><Link to={start} className="btn btn-light btn-lg">Start Managing Free <LuArrowRight /></Link><a href="#demo" className="btn btn-ghost-light btn-lg" onClick={(e) => { e.preventDefault(); document.getElementById("demo")?.scrollIntoView({ behavior: "smooth" }); }}>Try the demo</a></div></div></Reveal></div></section>
  );
}
function Footer() {
  return (
    <footer className="foot"><div className="wrap foot-in"><div><Logo light /><p>Your Business. Your Voice. Your Ledger.</p><small>A voice-first accounting assistant for small Indian businesses.</small></div>
      <div><h4>Product</h4><a href="#features">Features</a><a href="#how">How it works</a><a href="#languages">Languages</a><a href="#demo">Live demo</a></div>
      <div><h4>Company</h4><a href="#security">Privacy &amp; security</a><a href="#faq">FAQ</a><Link to="/signin">Sign in</Link><Link to="/signup">Get started</Link></div></div>
      <div className="wrap foot-b"><span>© {new Date().getFullYear()} BoltaLedger. Made for the Indian shopkeeper.</span><span>Not a substitute for a GST or tax filing tool.</span></div></footer>
  );
}
