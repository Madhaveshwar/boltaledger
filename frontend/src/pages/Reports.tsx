import { useState } from "react";
import { LuDownload, LuTrendingUp, LuBanknote, LuHandCoins, LuPercent } from "react-icons/lu";
import { api } from "../lib/api";
import { useLedgerVersion } from "../lib/bus";
import { addDays, dateShort, inr, todayISO } from "../lib/format";
import { useToast } from "../lib/toast";
import { AreaChart, BarChart, HBars } from "../ui/charts";
import { Button, Empty, ErrorBox, Spinner, useAsync } from "../ui/primitives";
import { Stat } from "./Overview";

const PRESETS: [string, () => [string, string]][] = [
  ["7 days", () => [addDays(todayISO(), -6), todayISO()]],
  ["30 days", () => [addDays(todayISO(), -29), todayISO()]],
  ["This month", () => [todayISO().slice(0, 8) + "01", todayISO()]],
  ["90 days", () => [addDays(todayISO(), -89), todayISO()]],
];
export function Reports() {
  const v = useLedgerVersion(); const toast = useToast();
  const [[from, to], setRange] = useState<[string, string]>(PRESETS[1][1]()); const [preset, setPreset] = useState("30 days");
  const bad = from > to;
  const { data, error, loading, reload } = useAsync(() => (bad ? Promise.resolve(null) : api.report(from, to)), [from, to, v]);
  const [busy, setBusy] = useState("");
  const exp = async (kind: string, label: string) => { setBusy(kind); try { await api.exportCsv(kind, from, to); toast.ok(`${label} exported`); } catch (e: any) { toast.err(e.message); } finally { setBusy(""); } };
  const empty = data && data.totals.count === 0;
  return (
    <div className="page">
      <div className="page-head"><div><h2>Reports</h2><p className="muted">Calculated live from your saved entries.</p></div>
        <div className="head-actions"><Button variant="ghost" icon={<LuDownload />} loading={busy === "transactions"} onClick={() => exp("transactions", "Transactions")}>Transactions CSV</Button><Button variant="ghost" icon={<LuDownload />} loading={busy === "daily"} onClick={() => exp("daily", "Daily sales")}>Daily sales CSV</Button><Button variant="ghost" icon={<LuDownload />} loading={busy === "outstanding"} onClick={() => exp("outstanding", "Outstanding balances")}>Outstanding CSV</Button></div></div>
      <div className="toolbar wrap">
        <div className="lang-seg" role="group" aria-label="Date range presets">{PRESETS.map(([l, f]) => <button key={l} className={preset === l ? "on" : ""} onClick={() => { setPreset(l); setRange(f()); }}>{l}</button>)}</div>
        <label className="dt"><span>From</span><input type="date" value={from} max={to} onChange={(e) => { setPreset(""); setRange([e.target.value, to]); }} /></label>
        <label className="dt"><span>To</span><input type="date" value={to} max={todayISO()} onChange={(e) => { setPreset(""); setRange([from, e.target.value]); }} /></label>
      </div>
      {bad && <div className="form-err">“From” must be on or before “To”.</div>}
      {loading && !data ? <Spinner /> : error ? <ErrorBox message={error} retry={reload} /> : data && (
        <>
          <div className="stats">
            <Stat icon={<LuTrendingUp />} label="Total credit (sales)" value={inr(data.totals.credit_paise)} sub={`${data.totals.count} entries in range`} />
            <Stat icon={<LuBanknote />} tone="mint" label="Total collections" value={inr(data.totals.payments_paise)} sub={`${data.collection_rate_percent}% of credit collected`} />
            <Stat icon={<LuPercent />} label="Net change" value={inr(data.totals.net_change_paise, { sign: true })} sub="Credit − collections" />
            <Stat icon={<LuHandCoins />} tone="amber" label="Outstanding now" value={inr(data.outstanding_paise)} sub={`${data.customers_owing} customers owe`} />
          </div>
          {empty && <div className="banner"><p>No transactions between {dateShort(from + "T00:00:00")} and {dateShort(to + "T00:00:00")}. Pick a wider range to see more.</p></div>}
          <section className="card"><div className="card-head"><div><h3>Daily sales &amp; collections</h3><p className="muted">Credit given vs. payments received each day</p></div></div>
            <BarChart data={data.daily} xKey="date" xLabel={(d) => dateShort(d + "T00:00:00")} series={[{ key: "credit_paise", label: "Credit given", color: "#C98A14" }, { key: "payments_paise", label: "Collected", color: "#1B6B4E" }]} /></section>
          <div className="cols-2">
            <section className="card"><div className="card-head"><div><h3>Monthly sales</h3><p className="muted">Last 6 months</p></div></div>
              <AreaChart data={data.monthly} xKey="month" xLabel={(m) => new Date(m + "-01T00:00:00").toLocaleString("en-IN", { month: "short" })} series={[{ key: "credit_paise", label: "Credit given", color: "#C98A14" }, { key: "payments_paise", label: "Collected", color: "#1B6B4E" }]} /></section>
            <section className="card"><div className="card-head"><div><h3>Top customers by balance</h3><p className="muted">Who owes the most right now</p></div></div>
              {data.top_outstanding.length ? <HBars rows={data.top_outstanding.map((c) => ({ label: c.name, value: c.balance_paise }))} /> : <Empty title="No outstanding balances" text="Everyone is settled." />}</section>
          </div>
        </>
      )}
    </div>
  );
}
