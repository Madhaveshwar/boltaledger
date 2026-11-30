import { useState } from "react";
import { LuUsers, LuHandCoins, LuTrendingUp, LuBanknote, LuMic, LuPlus, LuSparkles, LuArrowRight, LuUserPlus, LuBookOpen } from "react-icons/lu";
import { api } from "../lib/api";
import { emitLedgerChange, useLedgerVersion } from "../lib/bus";
import { useAuth } from "../lib/auth";
import { dateShort, inr, relTime, TXN_LABEL } from "../lib/format";
import { Link, useNav } from "../lib/router";
import { useToast } from "../lib/toast";
import { AreaChart, BarChart } from "../ui/charts";
import { Avatar, Button, DemoTag, Empty, ErrorBox, Spinner, StatusPill, useAsync } from "../ui/primitives";
import { CustomerModal, TxnModal } from "../app/forms";
import type { Customer } from "../lib/types";

export function Overview() {
  const v = useLedgerVersion(); const { go } = useNav(); const { profile } = useAuth(); const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.overview(), [v]);
  const [addCust, setAddCust] = useState(false); const [addTxn, setAddTxn] = useState(false);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [busy, setBusy] = useState(false);

  if (loading && !data) return <Spinner />;
  if (error || !data) return <ErrorBox message={error || "Couldn't load your dashboard."} retry={reload} />;
  const hr = new Date().getHours(); const greet = hr < 12 ? "Good morning" : hr < 17 ? "Good afternoon" : "Good evening";
  const brandNew = data.total_customers === 0;

  const openTxn = async () => { const r = await api.customers(); setCustomers(r.items); setAddTxn(true); };
  const loadSample = async () => { setBusy(true); try { await api.loadSample(); toast.ok("Sample data added — clear it any time in Settings"); emitLedgerChange(); } catch (e: any) { toast.err(e.message); } finally { setBusy(false); } };

  return (
    <div className="page">
      <div className="page-head">
        <div><h2>{greet}, {profile?.owner_name?.split(" ")[0] || "there"}</h2><p className="muted">Here's how {profile?.shop_name} is doing today.</p></div>
        <div className="head-actions"><Button variant="ghost" icon={<LuUserPlus />} onClick={() => setAddCust(true)}>Add customer</Button><Button icon={<LuPlus />} onClick={openTxn} disabled={brandNew} title={brandNew ? "Add a customer first" : undefined}>New entry</Button></div>
      </div>

      {data.has_demo_data && (
        <div className="banner banner-amber"><LuSparkles /><p><b>Sample data is mixed into this dashboard.</b> Entries tagged <DemoTag /> are examples, not real transactions. {data.has_own_data ? "Your own entries are counted alongside them." : ""}</p><Link to="/app/settings#data" className="btn btn-ghost btn-sm">Manage</Link></div>
      )}

      {brandNew ? (
        <div className="card welcome">
          <div className="welcome-ico"><LuBookOpen /></div>
          <h3>Your ledger is empty — let's fill it</h3>
          <p>Add your first customer, or just tell BoltaLedger what happened in your shop. Every number on this page is calculated from the entries you save.</p>
          <div className="head-actions center">
            <Button icon={<LuMic />} onClick={() => go("/app/voice")}>Try the voice assistant</Button>
            <Button variant="ghost" icon={<LuUserPlus />} onClick={() => setAddCust(true)}>Add a customer</Button>
            <Button variant="ghost" loading={busy} icon={<LuSparkles />} onClick={loadSample}>Load sample data</Button>
          </div>
        </div>
      ) : (
        <>
          <div className="stats">
            <Stat icon={<LuUsers />} label="Customers" value={String(data.total_customers)} sub={`${data.customers_owing} with pending payments`} />
            <Stat icon={<LuHandCoins />} tone="amber" label="Total outstanding" value={inr(data.outstanding_paise)} sub={data.advance_paise ? `${inr(data.advance_paise)} held as advance` : "Credit not yet collected"} />
            <Stat icon={<LuTrendingUp />} label="Today's sales" value={inr(data.today.credit_paise)} sub="Credit given today" />
            <Stat icon={<LuBanknote />} tone="mint" label="Today's collections" value={inr(data.today.collections_paise)} sub={`${data.today.count} entr${data.today.count === 1 ? "y" : "ies"} today`} />
          </div>

          <div className="cols-2">
            <section className="card"><div className="card-head"><div><h3>Last 30 days</h3><p className="muted">Credit given vs. payments received</p></div></div>
              <AreaChart data={data.daily_30} xKey="date" xLabel={(d) => dateShort(d + "T00:00:00")} series={[{ key: "credit_paise", label: "Credit given", color: "#C98A14" }, { key: "payments_paise", label: "Collected", color: "#1B6B4E" }]} /></section>
            <section className="card"><div className="card-head"><div><h3>Monthly activity</h3><p className="muted">Last 6 months</p></div></div>
              <BarChart data={data.monthly_6} xKey="month" xLabel={(m) => new Date(m + "-01T00:00:00").toLocaleString("en-IN", { month: "short" })} series={[{ key: "credit_paise", label: "Credit given", color: "#C98A14" }, { key: "payments_paise", label: "Collected", color: "#1B6B4E" }]} /></section>
          </div>

          <div className="cols-2 wide-left">
            <section className="card"><div className="card-head"><h3>Recent transactions</h3><Link to="/app/transactions" className="link">View all <LuArrowRight /></Link></div>
              {data.recent_transactions.length === 0 ? <Empty title="No transactions yet" text="Record a credit or payment to see it here." /> : (
                <ul className="list">{data.recent_transactions.map((t) => (
                  <li key={t.id} className={t.status === "reversed" ? "rev" : ""}>
                    <Avatar name={t.customer_name} /><div className="grow"><b>{t.customer_name}{t.is_demo && <DemoTag />}</b><small>{t.description || TXN_LABEL[t.type]} · {relTime(t.occurred_at)}</small></div>
                    <b className={t.type === "payment" ? "pos" : ""}>{t.type === "payment" ? "−" : "+"}{inr(Math.abs(t.amount_paise))}</b>
                  </li>))}</ul>)}
            </section>
            <section className="card"><div className="card-head"><h3>Pending payments</h3><Link to="/app/payments" className="link">Collect <LuArrowRight /></Link></div>
              {data.pending_customers.length === 0 ? <Empty title="All settled" text="Nobody owes you anything right now." /> : (
                <ul className="list">{data.pending_customers.map((c) => (
                  <li key={c.id}><Avatar name={c.name} /><div className="grow"><Link to={`/app/customers/${c.id}`}><b>{c.name}</b></Link><small>Last activity {relTime(c.last_txn_at)}</small></div><div className="right"><b className="owe">{inr(c.balance_paise)}</b><StatusPill status={c.status} /></div></li>))}</ul>)}
            </section>
          </div>
        </>
      )}
      {addCust && <CustomerModal onClose={() => setAddCust(false)} onSaved={() => setAddCust(false)} />}
      {addTxn && <TxnModal customers={customers} onClose={() => setAddTxn(false)} onSaved={() => setAddTxn(false)} />}
    </div>
  );
}
export function Stat({ icon, label, value, sub, tone }: { icon: any; label: string; value: string; sub?: string; tone?: "amber" | "mint" }) {
  return <div className={`stat ${tone ? `stat-${tone}` : ""}`}><div className="stat-ico">{icon}</div><small>{label}</small><b>{value}</b>{sub && <span>{sub}</span>}</div>;
}
