// Bundles the app with esbuild (the sandbox this was built in had no access to the npm registry,
// so Vite/Tailwind could not be installed; esbuild + hand-written CSS give the same output shape).
import { cpSync, mkdirSync, readFileSync, writeFileSync, rmSync, existsSync } from "node:fs";
import { createRequire } from "node:module";

const watch = process.argv.includes("--watch");
const require = createRequire(import.meta.url);
// Normal installs resolve esbuild from ./node_modules. In the offline sandbox it lives in a shared tools folder.
const FALLBACK = "/opt/npm-tools/node_modules";
let esbuild;
try { esbuild = require("esbuild"); } catch { esbuild = createRequire(FALLBACK + "/")("esbuild"); }
const { build, context } = esbuild;
const nodePaths = [FALLBACK].filter(existsSync);

rmSync("dist", { recursive: true, force: true });
mkdirSync("dist/assets", { recursive: true });

const opts = {
  entryPoints: { app: "src/main.tsx" },
  bundle: true,
  outdir: "dist/assets",
  format: "esm",
  target: "es2022",
  jsx: "automatic",
  minify: !watch,
  sourcemap: watch ? "inline" : false,
  entryNames: "[name]-[hash]",
  metafile: true,
  nodePaths,
  define: { "process.env.NODE_ENV": watch ? '"development"' : '"production"' },
  logLevel: "info",
};

function emitHtml(meta) {
  const outs = Object.keys(meta.outputs);
  const js = outs.find((f) => f.endsWith(".js")).replace(/^dist\//, "");
  const css = outs.find((f) => f.endsWith(".css"))?.replace(/^dist\//, "");
  let html = readFileSync("index.html", "utf8");
  html = html.replace("<!--CSS-->", css ? `<link rel="stylesheet" href="/${css}">` : "");
  html = html.replace("<!--JS-->", `<script type="module" src="/${js}"></script>`);
  writeFileSync("dist/index.html", html);
  cpSync("public", "dist", { recursive: true });
}

if (watch) {
  const ctx = await context({ ...opts, plugins: [{ name: "html", setup(b) { b.onEnd((r) => r.metafile && emitHtml(r.metafile)); } }] });
  await ctx.watch();
  console.log("watching…");
} else {
  const r = await build(opts);
  emitHtml(r.metafile);
}
