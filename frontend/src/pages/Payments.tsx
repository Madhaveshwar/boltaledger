import { useEffect, useState } from "react";
import { LuBell, LuCopy, LuCheck, LuMessageCircle, LuPlus, LuHandCoins } from "react-icons/lu";
import { api } from "../lib/api";
import { useLedgerVersion } from "../lib/bus";
import { useAuth } from "../lib/auth";
import { dateShort, inr, relTime } from "../lib/format";
import { Link } from "../lib/router";
import { useToast } from "../lib/toast";
import type { Customer, Lang } from "../lib/types";
import { Avatar, Button, DemoTag, Empty, ErrorBox, Modal, Spinner, StatusPill, useAsync } from "../ui/primitives";
import { TxnModal } from "../app/forms";
import { Stat } from "./Overview";

export function Payments() {
  const v = useLedgerVersion();
  const { data, error, loading, reload } = useAsync(() => api.payments(), [v]);
  const [filter, setFilter] = useState<string>("all");
  const [remind, setRemind] = useState<Customer | null>(null); const [pay, setPay] = useState<Customer | null>(null);
  if (loading && !data) return <Spinner />; if (error || !data) return <ErrorBox message={error || "Couldn't load payments."} retry={reload} />;
  const rows = data.customers.filter((c) => filter === "all" || c.status === filter);
  const counts = data.status_counts;
  return (
    <div className="page">
      <div className="page-head"><div><h2>Payments to collect</h2><p className="muted">Customers who owe you money, with a polite reminder ready to copy.</p></div></div>
      <div className="stats three">
        <Stat icon={<LuHandCoins />} tone="amber" label="Total pending" value={inr(data.outstanding_paise)} sub={`${data.customers_owing} customer${data.customers_owing === 1 ? "" : "s"}`} />
        <Stat icon={<LuBell />} label="Overdue" value={String(counts.overdue ?? 0)} sub={`No activity for ${data.overdue_after_days}+ days`} />
        <Stat icon={<LuCheck />} tone="mint" label="Part-paid" value={String((counts.partial ?? 0))} sub="Paid something, still owe more" />
      </div>
      <div className="toolbar"><div className="lang-seg" role="tablist" aria-label="Filter by status">
        {[["all", `All (${data.customers.length})`], ["overdue", `Overdue (${counts.overdue ?? 0})`], ["partial", `Part-paid (${counts.partial ?? 0})`], ["pending", `Pending (${counts.pending ?? 0})`]].map(([k, l]) => <button key={k} role="tab" aria-selected={filter === k} className={filter === k ? "on" : ""} onClick={() => setFilter(k)}>{l}</button>)}
      </div></div>
      {rows.length === 0 ? <div className="card"><Empty title={data.customers.length === 0 ? "Nobody owes you anything" : "No customers in this group"} text={data.customers.length === 0 ? "When a customer has an outstanding balance, they'll appear here." : "Try another filter."} /></div> : (
        <div className="card flush"><table className="tbl tbl-cards"><thead><tr><th>Customer</th><th className="num">Amount pending</th><th>Last transaction</th><th>Collection status</th><th /></tr></thead>
          <tbody>{rows.map((c) => (
            <tr key={c.id}><td data-l="Customer"><div className="cell-user"><Avatar name={c.name} /><div><Link to={`/app/customers/${c.id}`}><b>{c.name}</b></Link>{c.is_demo && <DemoTag />}<small>{c.phone || "No phone"}</small></div></div></td>
              <td data-l="Pending" className="num strong owe">{inr(c.balance_paise)}</td><td data-l="Last transaction" className="muted">{dateShort(c.last_txn_at)} · {relTime(c.last_txn_at)}</td><td data-l="Status"><StatusPill status={c.status} /></td>
              <td className="act"><Button size="sm" variant="ghost" icon={<LuPlus />} onClick={() => setPay(c)}>Payment</Button> <Button size="sm" icon={<LuBell />} onClick={() => setRemind(c)}>Remind</Button></td></tr>))}</tbody></table></div>
      )}
      {remind && <ReminderModal customer={remind} onClose={() => setRemind(null)} />}
      {pay && <TxnModal customers={data.customers} customerId={pay.id} type="payment" onClose={() => setPay(null)} onSaved={() => setPay(null)} />}
    </div>
  );
}

export function ReminderModal({ customer, onClose }: { customer: Customer; onClose: () => void }) {
  const { profile } = useAuth(); const toast = useToast();
  const [lang, setLang] = useState<Lang>(profile?.language ?? "en"); const [script, setScript] = useState<"native" | "roman">("native"); const [tone, setTone] = useState<"gentle" | "firm">("gentle");
  const [text, setText] = useState(""); const [wa, setWa] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [copied, setCopied] = useState(false);
  useEffect(() => { let alive = true; setErr(null); api.reminder(customer.id, lang, script, tone).then((r) => { if (alive) { setText(r.text); setWa(r.whatsapp_url); } }).catch((e) => alive && setErr(e.message)); return () => { alive = false; }; }, [customer.id, lang, script, tone]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); } catch { const t = document.getElementById("rem-text") as HTMLTextAreaElement | null; t?.select(); document.execCommand("copy"); }
    setCopied(true); toast.ok("Message copied"); setTimeout(() => setCopied(false), 2000);
  };
  const Seg = ({ value, set, opts }: any) => <div className="seg">{opts.map(([k, l]: any) => <button key={k} type="button" className={value === k ? "on" : ""} aria-pressed={value === k} onClick={() => set(k)}>{l}</button>)}</div>;
  return (
    <Modal title={`Reminder for ${customer.name}`} onClose={onClose} wide footer={<><Button variant="ghost" onClick={onClose}>Close</Button>{wa && <a className="btn btn-ghost" href={wa} target="_blank" rel="noopener noreferrer"><LuMessageCircle /> Open in WhatsApp</a>}<Button icon={copied ? <LuCheck /> : <LuCopy />} onClick={copy} disabled={!text}>{copied ? "Copied" : "Copy message"}</Button></>}>
      <div className="rem-opts"><Seg value={lang} set={setLang} opts={[["en", "English"], ["hi", "हिन्दी"], ["te", "తెలుగు"]]} />{lang !== "en" && <Seg value={script} set={setScript} opts={[["native", "Native script"], ["roman", "Roman letters"]]} />}<Seg value={tone} set={setTone} opts={[["gentle", "Gentle"], ["firm", "Firm"]]} /></div>
      {err ? <div className="form-err">{err}</div> : <textarea id="rem-text" className="rem-text" value={text} onChange={(e) => setText(e.target.value)} aria-label="Reminder message" rows={6} />}
      <p className="field-msg">BoltaLedger never sends messages for you. Copy this, or open WhatsApp with it pre-filled and press send yourself.</p>
    </Modal>
  );
}
