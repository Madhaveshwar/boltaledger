import { createRoot } from "react-dom/client";
import "./styles.css";
import "./styles-app.css";
import "./styles-land.css";
import { App } from "./App";
import { AuthProvider } from "./lib/auth";
import { Router } from "./lib/router";
import { ToastProvider } from "./lib/toast";

createRoot(document.getElementById("root")!).render(
  <Router><ToastProvider><AuthProvider><App /></AuthProvider></ToastProvider></Router>
);
