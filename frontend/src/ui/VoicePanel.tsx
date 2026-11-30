import { useCallback, useEffect, useRef, useState } from "react";
import { LuMic, LuSquare, LuSend, LuCheck, LuX, LuVolume2, LuVolumeX, LuKeyboard, LuTriangleAlert, LuArrowRight, LuEraser, LuShieldCheck, LuHandCoins, LuBanknote, LuUserPlus, LuSlidersHorizontal } from "react-icons/lu";
import { ApiError } from "../lib/api";
import { inr, dateTime, TXN_LABEL } from "../lib/format";
import { LANG_OPTIONS, optionFor, resolveEngine, speak, stopSpeaking, useListener, useMicMeter, ttsSupported, browserSpeechSupported, type SpeechEngine } from "../lib/speech";
import type { ConfirmResult, Interpretation, Reply, ReplyLang, Txn } from "../lib/types";
import { Avatar, StatusPill, cx } from "./primitives";

export interface VoiceAdapter {
  interpret(text: string, lang: ReplyLang, ctx: Record<string, any> | null, voiceConfirm: boolean): Promise<Interpretation>;
  confirm(pendingId: string, summary: Record<string, any>, allowDuplicate: boolean): Promise<ConfirmResult>;
  cancel(pendingId: string): Promise<Reply | void>;
}
interface Msg {
  id: number; at: number; role: "user" | "bot"; text: string; tone?: "error" | "done"; data?: any; pending?: { id: string; summary: Record<string, any> };
  resolved?: "confirmed" | "cancelled"; choices?: { label: string; reply: string }[]; dup?: string; notes?: string[]; replyLang?: string;
}
let mid = 0;

export function VoicePanel({ adapter, langId, onLangChange, voiceReplies, rate = 1, mode = "browser", voiceConfirm = false, serverTts = false, onSaved, suggestions, compact, welcome }: {
  adapter: VoiceAdapter; langId: string; onLangChange: (id: string) => void; voiceReplies: boolean; rate?: number; mode?: "browser" | "cloud";
  voiceConfirm?: boolean; serverTts?: boolean; onSaved?: () => void; suggestions: string[]; compact?: boolean; welcome?: string;
}) {
  const opt = optionFor(langId);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [speakOn, setSpeakOn] = useState(voiceReplies);
  const ctxRef = useRef<Record<string, any> | null>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => setSpeakOn(voiceReplies), [voiceReplies]);
  useEffect(() => { const el = logRef.current; if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" }); }, [msgs.length, busy]);

  const add = useCallback((m: Omit<Msg, "id" | "at">) => setMsgs((s) => [...s, { ...m, id: ++mid, at: Date.now() }]), []);
  const [speaking, setSpeaking] = useState(false);
  const waveRef = useRef<HTMLDivElement>(null);
  const [engine, setEngine] = useState<SpeechEngine | null>(null);
  // Show which voice will read replies in the chosen language (device voice, server voice, or none).
  useEffect(() => { let alive = true; if (!ttsSupported || !speakOn) { setEngine(null); return; } resolveEngine(opt.tts, serverTts).then((e) => alive && setEngine(e)); return () => { alive = false; }; }, [opt.tts, serverTts, speakOn]);
  const say = useCallback((t: string, lang: string) => { if (speakOn) { setSpeaking(true); speak(t, lang, rate, () => setSpeaking(false), { serverTts, onEngine: setEngine }); } }, [speakOn, rate, serverTts]);

  const send = useCallback(async (raw: string) => {
    const t = raw.trim(); if (!t || busy) return;
    setText(""); setNotice(null); add({ role: "user", text: t }); setBusy(true);
    try {
      const r = await adapter.interpret(t, opt.reply, ctxRef.current, voiceConfirm);
      ctxRef.current = r.status === "confirm" || r.status === "needs_info" ? r.context : null;
      add({ role: "bot", text: r.reply.text, data: r.data, pending: r.status === "confirm" ? r.pending ?? undefined : undefined, choices: r.choices, notes: r.notes, replyLang: r.reply.lang,
        tone: r.status === "done" ? "done" : undefined });
      say(r.reply.speech || r.reply.text, r.reply.lang);
      if (r.status === "done") onSaved?.();
    } catch (e: any) {
      ctxRef.current = null;
      add({ role: "bot", tone: "error", text: e instanceof ApiError ? e.message : "Something went wrong. Please try again." });
    } finally { setBusy(false); inputRef.current?.focus({ preventScroll: true }); }
  }, [adapter, add, busy, onSaved, opt.reply, say, voiceConfirm]);

  const listener = useListener({ lang: opt.rec, mode, onFinal: (t) => send(t), onError: (m) => setNotice(m) });

  const resolve = (id: number, patch: Partial<Msg>) => setMsgs((s) => s.map((m) => (m.id === id ? { ...m, ...patch } : m)));
  const confirm = async (m: Msg, allowDuplicate = false) => {
    if (!m.pending || busy) return; setBusy(true);
    try {
      const r = await adapter.confirm(m.pending.id, m.pending.summary, allowDuplicate);
      resolve(m.id, { resolved: "confirmed", dup: undefined }); ctxRef.current = null;
      add({ role: "bot", text: r.reply.text, tone: "done", replyLang: r.reply.lang }); say(r.reply.speech || r.reply.text, r.reply.lang); onSaved?.();
    } catch (e: any) {
      if (e instanceof ApiError && e.code === "possible_duplicate") resolve(m.id, { dup: e.message });
      else add({ role: "bot", tone: "error", text: e?.message || "Couldn't save that. Nothing was changed." });
    } finally { setBusy(false); }
  };
  const cancel = async (m: Msg) => {
    if (!m.pending || busy) return; setBusy(true);
    let r: Reply | void = undefined;
    try { r = await adapter.cancel(m.pending.id); } catch { /* an expired pending action is already harmless */ }
    resolve(m.id, { resolved: "cancelled", dup: undefined }); ctxRef.current = null;
    add({ role: "bot", text: r?.text ?? "Cancelled. Nothing was saved.", replyLang: r?.lang }); if (r) say(r.speech || r.text, r.lang); setBusy(false);
  };

  const listening = listener.listening;
  const meterLive = useMicMeter(listening && mode === "browser", waveRef);
  const state: "listening" | "thinking" | "speaking" | "idle" = listening ? "listening" : busy || listener.busy ? "thinking" : speaking ? "speaking" : "idle";
  const stateLabel = { listening: "Listening", thinking: "Understanding…", speaking: "Speaking", idle: "Ready" }[state];
  const micHint = listener.busy ? "Transcribing…" : listening ? "Listening… Speak naturally." : browserSpeechSupported || mode === "cloud" ? "Tap the mic and speak" : "Voice isn't supported in this browser — type below";

  return (
    <div className={cx("vp", compact && "vp-compact")}>
      <div className="vp-top">
        <div className="lang-seg" role="radiogroup" aria-label="Language">
          {LANG_OPTIONS.map((o) => (
            <button key={o.id} role="radio" aria-checked={o.id === langId} className={cx(o.id === langId && "on")} onClick={() => onLangChange(o.id)} title={o.sub}>{o.label}</button>
          ))}
        </div>
        {msgs.length > 0 && <button className="icon-btn" aria-label="Clear conversation" title="Clear conversation" onClick={() => { setMsgs([]); ctxRef.current = null; }}><LuEraser /></button>}
        {ttsSupported && (
          <button className="icon-btn" aria-pressed={speakOn} aria-label={speakOn ? "Turn spoken replies off" : "Turn spoken replies on"} onClick={() => { setSpeakOn(!speakOn); stopSpeaking(); }}>
            {speakOn ? <LuVolume2 /> : <LuVolumeX />}
          </button>
        )}
      </div>

      {engine && (
        <p className={cx("engine-line", `eng-${engine.kind}`)} data-engine={engine.kind} aria-live="polite" title="Which voice reads the replies">
          {engine.kind === "none" ? <LuVolumeX /> : <LuVolume2 />}<span>{engine.label}</span>
        </p>
      )}

      <div className="vp-log" ref={logRef} aria-live="polite">
        {msgs.length === 0 && (
          <div className="vp-welcome">
            <p>{welcome ?? "Say what happened in your shop — I'll write it in the ledger after you confirm."}</p>
            <div className="chips">{suggestions.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div>
          </div>
        )}
        {msgs.map((m) => (
          <div key={m.id} className={cx("msg", `msg-${m.role}`, m.tone && `tone-${m.tone}`)}>
            <div className="bubble" lang={m.replyLang}>
              {m.tone === "done" && <LuCheck className="b-ico ok" />}{m.tone === "error" && <LuTriangleAlert className="b-ico err" />}
              <span>{m.text}</span>
            </div>
            <time className="msg-time" dateTime={new Date(m.at).toISOString()}>{m.role === "user" ? "You" : "BoltaLedger"} · {new Date(m.at).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}</time>
            {m.notes?.map((n, i) => <p key={i} className="msg-note">{n}</p>)}
            {m.pending && <PendingCard m={m} busy={busy} onConfirm={confirm} onCancel={cancel} />}
            {m.data && <DataCard data={m.data} />}
            {m.choices && m.choices.length > 0 && !busy && m === msgs[msgs.length - 1] && (
              <div className="chips">{m.choices.map((c) => <button key={c.label} className="chip chip-solid" onClick={() => send(c.reply)}>{c.label}</button>)}</div>
            )}
          </div>
        ))}
        {busy && <div className="msg msg-bot"><div className="bubble typing" aria-label="Thinking"><i /><i /><i /></div></div>}
      </div>

      {msgs.length > 0 && !busy && <div className="chips-row" aria-label="Suggestions">{suggestions.slice(0, 4).map((x) => <button key={x} className="chip" onClick={() => send(x)}>{x}</button>)}</div>}
      {notice && <div className="vp-notice" role="alert"><LuTriangleAlert /><span>{notice}</span><button className="icon-btn" aria-label="Dismiss" onClick={() => setNotice(null)}><LuX /></button></div>}

      <div className="vp-dock">
        <div className={cx("mic-stage", listening && "is-listening", `st-${state}`)}>
          <span className={`state-chip st-${state}`} aria-live="polite"><i />{stateLabel}</span>
          <div className={cx("wave", meterLive && "live-audio")} ref={waveRef} aria-hidden>{Array.from({ length: 31 }, (_, i) => <i key={i} style={{ animationDelay: `${(i % 9) * 0.09}s`, ["--h" as any]: `${28 + ((i * 37) % 62)}%` }} />)}</div>
          <div className="mic-row">
            {listening ? (
              <button className="mic mic-live" onClick={listener.stop} aria-label="Stop listening"><span className="ring" /><span className="ring r2" /><LuSquare /></button>
            ) : (
              <button className={cx("mic", state === "thinking" && "mic-think")} onClick={listener.start} disabled={busy || listener.busy || (!listener.supported && mode !== "cloud")} aria-label="Start speaking"><LuMic /></button>
            )}
          </div>
          <p className="mic-hint" aria-live="polite">{listening && listener.interim ? <q>{listener.interim}</q> : micHint}</p>
          {listening && <button className="btn btn-ghost btn-sm" onClick={listener.stop}><LuSquare /> Stop listening</button>}
          {speaking && !listening && <button className="btn btn-ghost btn-sm" onClick={() => { stopSpeaking(); setSpeaking(false); }}><LuVolumeX /> Stop speaking</button>}
          {!listener.supported && mode !== "cloud" && <p className="mic-hint warn">Voice input needs Chrome or Edge. Typing works the same.</p>}
        </div>
        <form className="vp-type" onSubmit={(e) => { e.preventDefault(); send(text); }}>
          <LuKeyboard aria-hidden />
          <input ref={inputRef} value={text} onChange={(e) => setText(e.target.value)} maxLength={500} placeholder={`Or type — e.g. "${suggestions[0] ?? "Ramesh paid 300"}"`} aria-label="Type a request" />
          <button className="btn btn-primary btn-sm" type="submit" disabled={!text.trim() || busy} aria-label="Send"><LuSend /></button>
        </form>
      </div>
    </div>
  );
}

function PendingCard({ m, busy, onConfirm, onCancel }: { m: Msg; busy: boolean; onConfirm: (m: Msg, dup?: boolean) => void; onCancel: (m: Msg) => void }) {
  const s = m.pending!.summary; const done = m.resolved;
  return (
    <div className={cx("pending", done && `is-${done}`)}>
      {!done && <div className="p-head"><LuShieldCheck /> Please check, then confirm <span>Nothing is saved yet</span></div>}
      {done === "confirmed" && <div className="p-ok"><span className="tick"><LuCheck /></span> Saved to your ledger</div>}
      {s.kind === "add_customer" ? (
        <div className="p-amt"><span className="t-payment"><LuUserPlus />New customer</span><b className="p-name">{s.customer_name}</b></div>
      ) : (
        <>
          <div className="p-amt"><span className={`t-${s.type}`}>{s.type === "credit" ? <LuHandCoins /> : s.type === "payment" ? <LuBanknote /> : <LuSlidersHorizontal />}{s.type === "credit" ? "Credit given" : s.type === "payment" ? "Payment received" : "Adjustment"}</span><b>{inr(s.amount_paise)}</b></div>
          <div className="p-rows">
            <div><span>Customer</span><b>{s.customer_name}{s.new_customer && <em className="new-tag">New</em>}</b></div>
            {s.balance_before_paise !== null && s.balance_before_paise !== undefined && (
              <div><span>Balance</span><b>{inr(s.balance_before_paise)} <LuArrowRight className="inl" /> {inr(s.balance_after_paise)}</b></div>
            )}
            {s.description && <div><span>Note</span><b>{s.description}</b></div>}
          </div>
        </>
      )}
      {m.dup && (
        <div className="p-dup"><LuTriangleAlert /><p>{m.dup}</p><button className="btn btn-amber btn-sm" disabled={busy} onClick={() => onConfirm(m, true)}>Save anyway</button></div>
      )}
      {!done ? (
        <div className="p-actions" role="group" aria-label="Confirm or cancel">
          <button className="btn btn-primary" disabled={busy} onClick={() => onConfirm(m)}><LuCheck /> Confirm</button>
          <button className="btn btn-ghost" disabled={busy} onClick={() => onCancel(m)}><LuX /> Cancel</button>
        </div>
      ) : done === "cancelled" ? <p className="p-done">Cancelled — nothing saved</p> : null}
    </div>
  );
}

function TxnRow({ t }: { t: Txn }) {
  return (
    <li className={cx("mini-txn", t.status === "reversed" && "rev")}>
      <span className={`dot t-${t.type}`} /><div><b>{t.customer_name}</b><small>{t.description || TXN_LABEL[t.type]} · {dateTime(t.occurred_at)}</small></div>
      <b className={t.type === "payment" ? "pos" : ""}>{t.type === "payment" ? "−" : "+"}{inr(Math.abs(t.amount_paise))}</b>
    </li>
  );
}
function DataCard({ data }: { data: any }) {
  if (data.type === "balance") {
    const c = data.customer;
    return <div className="data-card balance"><Avatar name={c.name} /><div><b>{c.name}</b><small>Credit {inr(c.total_credit_paise)} · Paid {inr(c.total_payments_paise)}</small></div><div className="bal"><b className={c.balance_paise > 0 ? "owe" : "pos"}>{inr(Math.abs(c.balance_paise))}</b><StatusPill status={c.status} /></div></div>;
  }
  if (data.type === "summary" || data.type === "history") {
    const txns: Txn[] = data.transactions || [];
    return (
      <div className="data-card">
        {data.type === "summary" && <div className="sum-row"><div><small>Credit given</small><b>{inr(data.credit_paise)}</b></div><div><small>Collected</small><b className="pos">{inr(data.collections_paise)}</b></div><div><small>Entries</small><b>{data.count}</b></div></div>}
        {data.type === "history" && data.customer && <div className="sum-row"><div><small>{data.customer.name} owes</small><b className={data.customer.balance_paise > 0 ? "owe" : ""}>{inr(data.customer.balance_paise)}</b></div></div>}
        {txns.length ? <ul className="mini-list">{txns.slice(0, 8).map((t) => <TxnRow key={t.id} t={t} />)}</ul> : <p className="muted pad">No entries to show.</p>}
      </div>
    );
  }
  if (data.type === "customers") {
    return (
      <div className="data-card">
        <div className="sum-row"><div><small>Total outstanding</small><b className="owe">{inr(data.total_paise)}</b></div><div><small>Customers</small><b>{data.customers.length}</b></div></div>
        <ul className="mini-list">{data.customers.slice(0, 8).map((c: any) => <li key={c.id} className="mini-txn"><Avatar name={c.name} size={30} /><div><b>{c.name}</b><small><StatusPill status={c.status} /></small></div><b className="owe">{inr(c.balance_paise)}</b></li>)}</ul>
      </div>
    );
  }
  return null;
}
