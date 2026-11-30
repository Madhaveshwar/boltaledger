import { useEffect, useState } from "react";
import { LuLayoutDashboard, LuMic, LuUsers, LuReceiptText, LuWallet, LuChartColumn, LuSettings, LuPanelLeftClose, LuPanelLeftOpen, LuMenu, LuLogOut, LuX, LuPlus } from "react-icons/lu";
import { useAuth } from "../lib/auth";
import { useLocal } from "../lib/bus";
import { Link, pathname, useNav } from "../lib/router";
import { Logo, Avatar, cx } from "../ui/primitives";
import { Overview } from "../pages/Overview";
import { VoicePage } from "../pages/VoicePage";
import { Customers, CustomerDetail } from "../pages/Customers";
import { Transactions } from "../pages/Transactions";
import { Payments } from "../pages/Payments";
import { Reports } from "../pages/Reports";
import { Settings } from "../pages/Settings";

const NAV = [
  { to: "/app", label: "Overview", icon: LuLayoutDashboard, exact: true },
  { to: "/app/voice", label: "Voice Assistant", icon: LuMic },
  { to: "/app/customers", label: "Customers", icon: LuUsers },
  { to: "/app/transactions", label: "Transactions", icon: LuReceiptText },
  { to: "/app/payments", label: "Payments", icon: LuWallet },
  { to: "/app/reports", label: "Reports", icon: LuChartColumn },
  { to: "/app/settings", label: "Settings", icon: LuSettings },
];

export function Shell() {
  const { path, go } = useNav(); const { profile, signOut } = useAuth();
  const [collapsed, setCollapsed] = useLocal("bolta.sidebar", false);
  const [drawer, setDrawer] = useState(false);
  const p = pathname(path);
  useEffect(() => setDrawer(false), [p]);

  let page: any; let title = "Overview";
  if (p === "/app") page = <Overview />;
  else if (p === "/app/voice") { page = <VoicePage />; title = "Voice Assistant"; }
  else if (p === "/app/customers") { page = <Customers />; title = "Customers"; }
  else if (/^\/app\/customers\/\d+$/.test(p)) { page = <CustomerDetail id={Number(p.split("/").pop())} key={p} />; title = "Customer"; }
  else if (p === "/app/transactions") { page = <Transactions />; title = "Transactions"; }
  else if (p === "/app/payments") { page = <Payments />; title = "Payments"; }
  else if (p === "/app/reports") { page = <Reports />; title = "Reports"; }
  else if (p === "/app/settings") { page = <Settings />; title = "Settings"; }
  else page = <div className="empty"><h4>Page not found</h4><p>That page doesn't exist.</p><Link to="/app" className="btn btn-primary">Back to overview</Link></div>;
  useEffect(() => { document.title = `${title} · BoltaLedger`; }, [title]);

  const sidebar = (mobile: boolean) => (
    <aside className={cx("side", !mobile && collapsed && "collapsed", mobile && "side-mobile")} aria-label="Main navigation">
      <div className="side-head">
        <Link to="/app" className="side-logo" aria-label="BoltaLedger home"><Logo light size={32} /></Link>
        {mobile ? <button className="icon-btn side-ico" onClick={() => setDrawer(false)} aria-label="Close menu"><LuX /></button>
          : <button className="icon-btn side-ico" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed}>{collapsed ? <LuPanelLeftOpen /> : <LuPanelLeftClose />}</button>}
      </div>
      <nav>
        {NAV.map((n) => {
          const active = n.exact ? p === n.to : p === n.to || p.startsWith(n.to + "/");
          return <Link key={n.to} to={n.to} className={cx("nav-item", active && "active")} aria-current={active ? "page" : undefined} title={n.label}><n.icon /><span>{n.label}</span></Link>;
        })}
      </nav>
      <div className="side-foot">
        <div className="shop-chip"><Avatar name={profile?.shop_name || "S"} size={34} /><div><b>{profile?.shop_name}</b><small>{profile?.owner_name}</small></div></div>
        <button className="nav-item" onClick={async () => { await signOut(); go("/"); }} title="Sign out"><LuLogOut /><span>Sign out</span></button>
      </div>
    </aside>
  );

  return (
    <div className={cx("shell", collapsed && "shell-collapsed")}>
      {sidebar(false)}
      {drawer && <><div className="scrim" onClick={() => setDrawer(false)} />{sidebar(true)}</>}
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setDrawer(true)} aria-label="Open menu"><LuMenu /></button>
          <h1 className="top-title">{title}</h1>
          <div className="top-actions">
            <Link to="/app/voice" className="btn btn-primary btn-sm"><LuMic /> <span className="hide-sm">Speak</span></Link>
          </div>
        </header>
        <main className="content" id="main">{page}</main>
        <nav className="tabbar" aria-label="Quick navigation">
          {[NAV[0], NAV[2], NAV[1], NAV[3], NAV[4]].map((n) => {
            const active = n.exact ? p === n.to : p === n.to || p.startsWith(n.to + "/");
            return <Link key={n.to} to={n.to} className={cx("tab", active && "active", n.to === "/app/voice" && "tab-mic")} aria-current={active ? "page" : undefined}><n.icon /><span>{n.label.replace(" Assistant", "")}</span></Link>;
          })}
        </nav>
      </div>
    </div>
  );
}
export { LuPlus };
