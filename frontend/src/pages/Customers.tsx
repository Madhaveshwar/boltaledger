import { useState } from "react";
import { LuPlus, LuSearch, LuPencil, LuTrash2, LuPhone, LuChevronRight, LuArrowLeft, LuBell, LuUndo2, LuUsers } from "react-icons/lu";
import { api, ApiError } from "../lib/api";
import { emitLedgerChange, useDebounced, useLedgerVersion } from "../lib/bus";
import { dateTime, inr, relTime, TXN_LABEL } from "../lib/format";
import { Link, useNav } from "../lib/router";
import { useToast } from "../lib/toast";
import type { Customer, Txn } from "../lib/types";
import { Avatar, Button, DemoTag, Empty, ErrorBox, Spinner, StatusPill, useAsync } from "../ui/primitives";
import { ConfirmModal, CustomerModal, TxnModal } from "../app/forms";
import { ReminderModal } from "./Payments";
import { TxnDetail } from "./Transactions";

export function Customers() {
  const v = useLedgerVersion(); const { go } = useNav();
  const [q, setQ] = useState(""); const dq = useDebounced(q);
  const [adding, setAdding] = useState(false);
  const { data, error, loading, reload } = useAsync(() => api.customers(dq), [dq, v]);
  const items = data?.items ?? [];
  return (
    <div className="page">
      <div className="page-head"><div><h2>Customers</h2><p className="muted">Everyone who buys on credit — and what they owe.</p></div><Button icon={<LuPlus />} onClick={() => setAdding(true)}>Add customer</Button></div>
      <div className="toolbar"><div className="search"><LuSearch aria-hidden /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or phone" aria-label="Search customers" /></div></div>
      {loading && !data ? <Spinner /> : error ? <ErrorBox message={error} retry={reload} /> : items.length === 0 ? (
        <div className="card"><Empty icon={<LuUsers />} title={dq ? `No customers match “${dq}”` : "No customers yet"} text={dq ? "Check the spelling or try a shorter name." : "Add your first customer to start tracking udhaar."} action={!dq && <Button onClick={() => setAdding(true)} icon={<LuPlus />}>Add customer</Button>} /></div>
      ) : (
        <div className="card flush">
          <table className="tbl tbl-cards"><thead><tr><th>Customer</th><th className="num">Total credit</th><th className="num">Paid</th><th className="num">Balance</th><th>Status</th><th>Last activity</th><th /></tr></thead>
            <tbody>{items.map((c) => (
              <tr key={c.id} className="row-link" onClick={() => go(`/app/customers/${c.id}`)}>
                <td data-l="Customer"><div className="cell-user"><Avatar name={c.name} /><div><Link to={`/app/customers/${c.id}`} onClick={(e: any) => e.stopPropagation()}><b>{c.name}</b></Link>{c.is_demo && <DemoTag />}<small>{c.phone || "No phone"}</small></div></div></td>
                <td data-l="Total credit" className="num">{inr(c.total_credit_paise)}</td><td data-l="Paid" className="num">{inr(c.total_payments_paise)}</td>
                <td data-l="Balance" className={`num strong ${c.balance_paise > 0 ? "owe" : c.balance_paise < 0 ? "pos" : ""}`}>{inr(c.balance_paise)}</td>
                <td data-l="Status"><StatusPill status={c.status} /></td><td data-l="Last activity" className="muted">{relTime(c.last_txn_at)}</td><td className="chev"><LuChevronRight /></td>
              </tr>))}</tbody></table>
        </div>
      )}
      {adding && <CustomerModal onClose={() => setAdding(false)} onSaved={(c) => { setAdding(false); go(`/app/customers/${c.id}`); }} />}
    </div>
  );
}

export function CustomerDetail({ id }: { id: number }) {
  const v = useLedgerVersion(); const { go } = useNav(); const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.customer(id), [id, v]);
  const [modal, setModal] = useState<null | "edit" | "credit" | "payment" | "delete" | "remind">(null);
  const [detail, setDetail] = useState<Txn | null>(null);
  const [all, setAll] = useState<Customer[]>([]);
  const open = async (m: "credit" | "payment") => { if (!all.length) setAll((await api.customers()).items); setModal(m); };

  if (loading && !data) return <Spinner />;
  if (error || !data) return <div className="page"><Link to="/app/customers" className="back"><LuArrowLeft /> Customers</Link><ErrorBox message={error || "Customer not found."} retry={reload} /></div>;
  const c = data.customer; const txns = data.transactions.items;
  return (
    <div className="page">
      <Link to="/app/customers" className="back"><LuArrowLeft /> All customers</Link>
      <div className="profile-head card">
        <Avatar name={c.name} size={64} />
        <div className="grow"><h2>{c.name}{c.is_demo && <DemoTag />}</h2>
          <p className="muted">{c.phone ? <><LuPhone className="inl" /> {c.phone}</> : "No phone number"} · Customer since {new Date(c.created_at).toLocaleDateString("en-IN", { month: "short", year: "numeric" })}</p>{c.notes && <p className="notes">{c.notes}</p>}</div>
        <div className="head-actions"><button className="icon-btn" aria-label="Edit customer" onClick={() => setModal("edit")}><LuPencil /></button><button className="icon-btn danger" aria-label="Delete customer" onClick={() => setModal("delete")}><LuTrash2 /></button></div>
      </div>
      <div className="stats three">
        <div className="stat"><small>Total credit given</small><b>{inr(c.total_credit_paise)}</b></div>
        <div className="stat stat-mint"><small>Total payments</small><b>{inr(c.total_payments_paise)}</b></div>
        <div className={`stat ${c.balance_paise > 0 ? "stat-amber" : ""}`}><small>{c.balance_paise < 0 ? "Advance held" : "Outstanding balance"}</small><b>{inr(Math.abs(c.balance_paise))}</b><span><StatusPill status={c.status} /></span></div>
      </div>
      <div className="action-row">
        <Button icon={<LuPlus />} onClick={() => open("credit")}>Record credit</Button>
        <Button variant="ghost" icon={<LuPlus />} onClick={() => open("payment")}>Record payment</Button>
        <Button variant="ghost" icon={<LuBell />} onClick={() => setModal("remind")} disabled={c.balance_paise <= 0} title={c.balance_paise <= 0 ? "Nothing pending" : undefined}>Payment reminder</Button>
      </div>
      <section className="card flush"><div className="card-head pad-x"><h3>Transaction history</h3><span className="muted">{c.txn_count} entr{c.txn_count === 1 ? "y" : "ies"}</span></div>
        {txns.length === 0 ? <Empty title="No transactions yet" text="Record a credit or payment to start this customer's ledger." /> : (
          <ul className="list pad-x">{txns.map((t) => (
            <li key={t.id} className={`clickable ${t.status === "reversed" ? "rev" : ""}`} onClick={() => setDetail(t)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setDetail(t)}>
              <span className={`dot lg t-${t.type}`} /><div className="grow"><b>{TXN_LABEL[t.type]}{t.status === "reversed" && <em className="rev-tag">Reversed</em>}{t.is_demo && <DemoTag />}</b><small>{t.description || "—"} · {dateTime(t.occurred_at)} · {t.ref}</small></div>
              <b className={t.type === "payment" ? "pos" : ""}>{t.type === "payment" ? "−" : "+"}{inr(Math.abs(t.amount_paise))}</b></li>))}</ul>)}
      </section>
      {modal === "edit" && <CustomerModal customer={c} onClose={() => setModal(null)} onSaved={() => setModal(null)} />}
      {(modal === "credit" || modal === "payment") && <TxnModal customers={all} customerId={c.id} type={modal} onClose={() => setModal(null)} onSaved={() => setModal(null)} />}
      {modal === "remind" && <ReminderModal customer={c} onClose={() => setModal(null)} />}
      {modal === "delete" && (
        <ConfirmModal title={`Delete ${c.name}?`} danger confirmLabel="Delete customer" onClose={() => setModal(null)}
          body={<><p>This permanently deletes <b>{c.name}</b>{c.txn_count ? <> and all <b>{c.txn_count}</b> of their transactions</> : ""}. {c.balance_paise > 0 && <>They currently owe <b>{inr(c.balance_paise)}</b>. </>}This can't be undone.</p><p className="muted" style={{ marginTop: 8 }}>Tip: if you only made a mistake in one entry, reverse that entry instead.</p></>}
          onConfirm={async () => { try { await api.deleteCustomer(c.id); } catch (e) { throw e instanceof ApiError ? e : new Error("Couldn't delete."); } toast.ok(`${c.name} deleted`); emitLedgerChange(); go("/app/customers"); }} />
      )}
      {detail && <TxnDetail txn={detail} onClose={() => setDetail(null)} customers={all} />}
    </div>
  );
}
export { LuUndo2 };
