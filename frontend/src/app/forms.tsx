import { useState } from "react";
import { LuTriangleAlert } from "react-icons/lu";
import { api, ApiError } from "../lib/api";
import { emitLedgerChange } from "../lib/bus";
import { parseRupees, todayISO, inr, localDay } from "../lib/format";
import { useToast } from "../lib/toast";
import type { Customer, Txn, TxnType } from "../lib/types";
import { Button, Field, Modal } from "../ui/primitives";

export function CustomerModal({ customer, onClose, onSaved }: { customer?: Customer; onClose: () => void; onSaved: (c: Customer) => void }) {
  const toast = useToast();
  const [name, setName] = useState(customer?.name ?? "");
  const [phone, setPhone] = useState(customer?.phone ?? "");
  const [notes, setNotes] = useState(customer?.notes ?? "");
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const submit = async (e: any) => {
    e.preventDefault(); setErrs({});
    if (!name.trim()) return setErrs({ name: "Enter the customer's name." });
    setBusy(true);
    try {
      const body = { name, phone: phone.trim() || null, notes: notes.trim() || null };
      const c = customer ? await api.updateCustomer(customer.id, body) : await api.createCustomer(body);
      toast.ok(customer ? "Customer updated" : `${c.name} added`); emitLedgerChange(); onSaved(c);
    } catch (er: any) { setErrs(er instanceof ApiError && Object.keys(er.fields).length ? er.fields : { form: er.message }); }
    finally { setBusy(false); }
  };
  return (
    <Modal title={customer ? "Edit customer" : "Add customer"} onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button loading={busy} form="cust-form" type="submit">{customer ? "Save changes" : "Add customer"}</Button></>}>
      <form id="cust-form" onSubmit={submit} noValidate>
        {errs.form && <div className="form-err" role="alert">{errs.form}</div>}
        <Field label="Name" error={errs.name} htmlFor="c-name"><input id="c-name" value={name} onChange={(e: any) => setName(e.target.value)} maxLength={80} placeholder="e.g. Ramesh Kumar" /></Field>
        <Field label="Phone (optional)" error={errs.phone} hint="10-digit mobile number" htmlFor="c-phone"><input id="c-phone" inputMode="tel" value={phone} onChange={(e: any) => setPhone(e.target.value)} placeholder="98480 12345" /></Field>
        <Field label="Notes (optional)" error={errs.notes} htmlFor="c-notes"><textarea id="c-notes" value={notes} onChange={(e: any) => setNotes(e.target.value)} maxLength={300} /></Field>
      </form>
    </Modal>
  );
}

export function TxnModal({ customers, customerId, type: initialType, txn, onClose, onSaved }: {
  customers: Customer[]; customerId?: number; type?: TxnType; txn?: Txn; onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const [cid, setCid] = useState<string>(String(txn?.customer_id ?? customerId ?? ""));
  const [type, setType] = useState<TxnType>(txn?.type ?? initialType ?? "credit");
  const [amount, setAmount] = useState(txn ? String(Math.abs(txn.amount_paise) / 100 * (txn.amount_paise < 0 ? -1 : 1)) : "");
  const [desc, setDesc] = useState(txn?.description ?? "");
  const [date, setDate] = useState(txn ? localDay(txn.occurred_at) : todayISO());
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [dup, setDup] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [key] = useState(() => (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2)));
  const cust = customers.find((c) => String(c.id) === cid);

  const submit = async (allowDuplicate = false) => {
    setErrs({}); setDup(null);
    const e: Record<string, string> = {};
    if (!txn && !cid) e.customer_id = "Choose a customer.";
    const amt = parseRupees(amount, type === "adjustment");
    if (!amt) e.amount = type === "adjustment" ? "Enter a non-zero amount (use − to reduce the balance)." : "Enter an amount above ₹0, like 500 or 249.50.";
    if (Object.keys(e).length) return setErrs(e);
    setBusy(true);
    try {
      if (txn) {
        await api.updateTxn(txn.id, { type: txn.type === "adjustment" ? undefined : type, amount: amt!, description: desc, occurred_at: date !== localDay(txn.occurred_at) ? date : undefined });
        toast.ok("Entry updated");
      } else {
        await api.createTxn({ customer_id: Number(cid), type, amount: amt!, description: desc || undefined, occurred_at: date === todayISO() ? undefined : date, idempotency_key: key, allow_duplicate: allowDuplicate });
        toast.ok(type === "payment" ? "Payment recorded" : type === "credit" ? "Credit recorded" : "Adjustment recorded");
      }
      emitLedgerChange(); onSaved();
    } catch (er: any) {
      if (er instanceof ApiError && er.code === "possible_duplicate") setDup(er.message);
      else setErrs(er instanceof ApiError && Object.keys(er.fields).length ? er.fields : { form: er.message });
    } finally { setBusy(false); }
  };
  const after = cust && parseRupees(amount, type === "adjustment") ? cust.balance_paise + (type === "payment" ? -1 : 1) * Math.round(Number(parseRupees(amount, type === "adjustment")) * 100) : null;

  return (
    <Modal title={txn ? `Edit ${txn.ref}` : "Add transaction"} onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={() => submit(false)}>{txn ? "Save changes" : "Save entry"}</Button></>}>
      <form onSubmit={(e) => { e.preventDefault(); submit(false); }} noValidate>
        {errs.form && <div className="form-err" role="alert">{errs.form}</div>}
        {!txn && (
          <Field label="Customer" error={errs.customer_id} htmlFor="t-cust">
            <select id="t-cust" value={cid} onChange={(e: any) => setCid(e.target.value)}><option value="">Select customer…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
          </Field>
        )}
        {txn && <p className="muted" style={{ marginBottom: 14 }}>Customer: <b style={{ color: "var(--ink)" }}>{txn.customer_name}</b></p>}
        <Field label="Type" htmlFor="t-type">
          <div className="seg" role="radiogroup" aria-label="Transaction type">
            {([["credit", "Credit given"], ["payment", "Payment received"], ["adjustment", "Adjustment"]] as const).map(([v, l]) => (
              <button type="button" key={v} role="radio" aria-checked={type === v} className={type === v ? "on" : ""} disabled={!!txn && (txn.type === "adjustment" ? v !== "adjustment" : v === "adjustment")} onClick={() => setType(v)}>{l}</button>
            ))}
          </div>
        </Field>
        <div className="grid2">
          <Field label="Amount (₹)" error={errs.amount} htmlFor="t-amt"><input id="t-amt" inputMode="decimal" value={amount} onChange={(e: any) => setAmount(e.target.value)} placeholder="500" /></Field>
          <Field label="Date" error={errs.occurred_at} htmlFor="t-date"><input id="t-date" type="date" max={todayISO()} value={date} onChange={(e: any) => setDate(e.target.value)} /></Field>
        </div>
        <Field label="Note (optional)" error={errs.description} htmlFor="t-desc"><input id="t-desc" value={desc} maxLength={200} onChange={(e: any) => setDesc(e.target.value)} placeholder="e.g. rice, dal, oil" /></Field>
        {cust && !txn && after !== null && <p className="preview">{cust.name}'s balance: <b>{inr(cust.balance_paise)}</b> → <b>{inr(after)}</b>{after < 0 && <span> (advance)</span>}</p>}
        {type === "adjustment" && <p className="field-msg">An adjustment corrects a balance. Positive raises what the customer owes; negative lowers it.</p>}
        {dup && <div className="p-dup" style={{ marginTop: 12 }}><LuTriangleAlert /><p>{dup}</p><button type="button" className="btn btn-amber btn-sm" onClick={() => submit(true)}>Save anyway</button></div>}
      </form>
    </Modal>
  );
}

export function ConfirmModal({ title, body, confirmLabel, danger, onClose, onConfirm }: { title: string; body: any; confirmLabel: string; danger?: boolean; onClose: () => void; onConfirm: () => Promise<void> }) {
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title={title} onClose={onClose} footer={<><Button variant="ghost" onClick={onClose}>Keep it</Button>
      <Button variant={danger ? "danger" : "primary"} loading={busy} onClick={async () => { setBusy(true); setErr(null); try { await onConfirm(); } catch (e: any) { setErr(e.message); setBusy(false); } }}>{confirmLabel}</Button></>}>
      {err && <div className="form-err" role="alert">{err}</div>}<div className="modal-text">{body}</div>
    </Modal>
  );
}
