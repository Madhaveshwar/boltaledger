import { useState } from "react";
import { LuPlus, LuSearch, LuChevronLeft, LuChevronRight, LuUndo2, LuPencil, LuReceiptText } from "react-icons/lu";
import { api } from "../lib/api";
import { emitLedgerChange, useDebounced, useLedgerVersion } from "../lib/bus";
import { dateLong, dateTime, inr, TXN_LABEL } from "../lib/format";
import { Link } from "../lib/router";
import { useToast } from "../lib/toast";
import type { Customer, Txn } from "../lib/types";
import { Avatar, Button, DemoTag, Empty, ErrorBox, Modal, Spinner, useAsync } from "../ui/primitives";
import { ConfirmModal, TxnModal } from "../app/forms";

const PAGE = 25;
export function Transactions() {
  const v = useLedgerVersion(); const toast = useToast();
  const [q, setQ] = useState(""); const dq = useDebounced(q);
  const [type, setType] = useState(""); const [status, setStatus] = useState(""); const [from, setFrom] = useState(""); const [to, setTo] = useState(""); const [page, setPage] = useState(0);
  const [adding, setAdding] = useState(false); const [sel, setSel] = useState<Txn | null>(null); const [customers, setCustomers] = useState<Customer[]>([]);
  const bad = from && to && from > to;
  const { data, error, loading, reload } = useAsync(() => bad ? Promise.resolve(null) : api.transactions({ q: dq, type, status, from, to, limit: PAGE, offset: page * PAGE }), [dq, type, status, from, to, page, v]);
  const reset = (fn: () => void) => { fn(); setPage(0); };
  const openAdd = async () => { setCustomers((await api.customers()).items); setAdding(true); };
  const total = data?.total ?? 0; const filtersOn = !!(dq || type || status || from || to);
  return (
    <div className="page">
      <div className="page-head"><div><h2>Transactions</h2><p className="muted">Every credit, payment and adjustment — newest first.</p></div><Button icon={<LuPlus />} onClick={openAdd}>Add transaction</Button></div>
      <div className="toolbar wrap">
        <div className="search"><LuSearch aria-hidden /><input value={q} onChange={(e) => reset(() => setQ(e.target.value))} placeholder="Search customer, note or ID (BL-00012)" aria-label="Search transactions" /></div>
        <select value={type} onChange={(e) => reset(() => setType(e.target.value))} aria-label="Type"><option value="">All types</option><option value="credit">Credit given</option><option value="payment">Payment received</option><option value="adjustment">Adjustment</option></select>
        <select value={status} onChange={(e) => reset(() => setStatus(e.target.value))} aria-label="Status"><option value="">Active &amp; reversed</option><option value="active">Active only</option><option value="reversed">Reversed only</option></select>
        <label className="dt"><span>From</span><input type="date" value={from} onChange={(e) => reset(() => setFrom(e.target.value))} aria-label="From date" /></label>
        <label className="dt"><span>To</span><input type="date" value={to} onChange={(e) => reset(() => setTo(e.target.value))} aria-label="To date" /></label>
        {filtersOn && <Button variant="ghost" size="sm" onClick={() => { setQ(""); setType(""); setStatus(""); setFrom(""); setTo(""); setPage(0); }}>Clear filters</Button>}
      </div>
      {bad && <div className="form-err">“From” date is after “To” date.</div>}
      {loading && !data ? <Spinner /> : error ? <ErrorBox message={error} retry={reload} /> : !data || data.items.length === 0 ? (
        <div className="card"><Empty icon={<LuReceiptText />} title={filtersOn ? "No transactions match these filters" : "No transactions yet"} text={filtersOn ? "Try widening the date range or clearing filters." : "Add one here or use the voice assistant."} /></div>
      ) : (
        <>
          <div className="sum-strip"><span><small>Matching entries</small><b>{total}</b></span><span><small>Credit given</small><b>{inr(data.totals.credit_paise)}</b></span><span><small>Payments received</small><b className="pos">{inr(data.totals.payments_paise)}</b></span></div>
          <div className="card flush">
            <table className="tbl tbl-cards"><thead><tr><th>ID</th><th>Customer</th><th>Type</th><th className="num">Amount</th><th>Date &amp; time</th><th>Note</th><th>Status</th></tr></thead>
              <tbody>{data.items.map((t) => (
                <tr key={t.id} className={`row-link ${t.status === "reversed" ? "rev" : ""}`} onClick={() => setSel(t)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(t)}>
                  <td data-l="ID" className="mono">{t.ref}</td><td data-l="Customer"><div className="cell-user"><Avatar name={t.customer_name} size={30} /><b>{t.customer_name}</b>{t.is_demo && <DemoTag />}</div></td>
                  <td data-l="Type"><span className={`tt t-${t.type}`}>{TXN_LABEL[t.type]}</span></td>
                  <td data-l="Amount" className={`num strong ${t.type === "payment" ? "pos" : ""}`}>{t.type === "payment" ? "−" : t.type === "adjustment" && t.amount_paise < 0 ? "−" : "+"}{inr(Math.abs(t.amount_paise))}</td>
                  <td data-l="When" className="muted">{dateTime(t.occurred_at)}</td><td data-l="Note" className="muted clip">{t.description || "—"}</td>
                  <td data-l="Status">{t.status === "reversed" ? <span className="pill pill-overdue">Reversed</span> : <span className="pill pill-settled">{t.source === "voice" ? "Voice" : "Active"}</span>}</td></tr>))}</tbody></table>
          </div>
          <div className="pager"><span className="muted">{page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {total}</span>
            <div><Button variant="ghost" size="sm" disabled={page === 0} onClick={() => setPage(page - 1)} icon={<LuChevronLeft />}>Previous</Button><Button variant="ghost" size="sm" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next <LuChevronRight /></Button></div></div>
        </>
      )}
      {adding && <TxnModal customers={customers} onClose={() => setAdding(false)} onSaved={() => setAdding(false)} />}
      {sel && <TxnDetail txn={sel} customers={customers} onClose={() => setSel(null)} />}
      <span hidden>{toast ? "" : ""}</span>
    </div>
  );
}

export function TxnDetail({ txn, customers, onClose }: { txn: Txn; customers: Customer[]; onClose: () => void }) {
  const toast = useToast(); const [mode, setMode] = useState<"view" | "edit" | "reverse">("view");
  const [cust, setCust] = useState(customers);
  if (mode === "edit") return <TxnModal customers={cust} txn={txn} onClose={() => setMode("view")} onSaved={onClose} />;
  if (mode === "reverse") return (
    <ConfirmModal title="Reverse this entry?" danger confirmLabel="Reverse entry" onClose={() => setMode("view")}
      body={<><p>This marks <b>{txn.ref}</b> ({TXN_LABEL[txn.type]}, {inr(Math.abs(txn.amount_paise))} for <b>{txn.customer_name}</b>) as reversed and removes its effect on the balance.</p><p className="muted" style={{ marginTop: 8 }}>The entry stays in the history for your records, but it can't be edited afterwards.</p></>}
      onConfirm={async () => { await api.reverseTxn(txn.id, "Reversed from the transactions page"); toast.ok("Entry reversed — balance updated"); emitLedgerChange(); onClose(); }} />
  );
  const rows: [string, any][] = [["Transaction ID", <span className="mono">{txn.ref}</span>], ["Customer", <Link to={`/app/customers/${txn.customer_id}`} className="link" onClick={onClose}>{txn.customer_name}</Link>], ["Type", TXN_LABEL[txn.type]],
    ["Amount", <b>{inr(Math.abs(txn.amount_paise))}{txn.type === "adjustment" ? (txn.amount_paise < 0 ? " (reduces balance)" : " (increases balance)") : ""}</b>], ["Effect on balance", inr(txn.effect_paise, { sign: true })], ["Date & time", dateLong(txn.occurred_at)], ["Note", txn.description || "—"],
    ["Source", txn.source === "voice" ? "Voice assistant" : txn.source === "demo" ? "Sample data" : "Entered manually"], ["Status", txn.status === "reversed" ? `Reversed${txn.reversal_reason ? ` — ${txn.reversal_reason}` : ""}` : "Active"]];
  return (
    <Modal title="Transaction details" onClose={onClose} footer={txn.status === "active" ? <><Button variant="ghost" icon={<LuUndo2 />} onClick={() => setMode("reverse")}>Reverse</Button><Button icon={<LuPencil />} onClick={async () => { if (!cust.length) setCust((await api.customers()).items); setMode("edit"); }}>Edit</Button></> : <Button variant="ghost" onClick={onClose}>Close</Button>}>
      <dl className="dl">{rows.map(([k, val]) => <div key={k}><dt>{k}</dt><dd>{val}</dd></div>)}</dl>
    </Modal>
  );
}
