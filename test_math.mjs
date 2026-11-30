// Headless verification of the scoring core embedded in index.html.
// Run with: node test_math.mjs
import fs from "node:fs";
import vm from "node:vm";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "index.html"), "utf8");
const scripts = [...html.matchAll(/<script>\s*([\s\S]*?)<\/script>/g)].map(m => m[1]);
if (!scripts.length) throw new Error("No inline script found in index.html");
const source = scripts[scripts.length - 1];

const els = new Map();
const stubEl = id => ({
  id, addEventListener() {}, innerHTML: "", textContent: "", style: {},
  classList: { add() {}, remove() {} },
  querySelectorAll() { return []; }, querySelector() { return null; }, dataset: {},
});
const ctx = vm.createContext({
  document: {
    getElementById(id) { if (!els.has(id)) els.set(id, stubEl(id)); return els.get(id); },
    querySelectorAll() { return []; }
  },
  window: {}, console,
});
vm.runInContext(source, ctx);
const run = expr => vm.runInContext(expr, ctx);

// --- load the generated demo ZIP through Python's zipfile ---
const dir = "/tmp/opencode/renal-demo-extract";
fs.mkdirSync(dir, { recursive: true });
execFileSync("python3", ["-c",
  `import zipfile; zipfile.ZipFile(${JSON.stringify(path.join(here, "demo_profiles.zip"))}).extractall(${JSON.stringify(dir)})`
]);
const stripJsonComments = run("stripJsonComments");
const readJSON = f => JSON.parse(stripJsonComments(fs.readFileSync(path.join(dir, f), "utf8")));
const manifest = readJSON("_manifest.json");
const profileFiles = fs.readdirSync(dir).filter(f => f.endsWith(".json") && f !== "_manifest.json");
const profiles = profileFiles.map(readJSON);

let failures = 0;
function check(name, condition, detail = "") {
  const ok = !!condition;
  if (!ok) failures++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? " — " + detail : ""}`);
}
function approx(a, b, tol = 1e-9) { return Math.abs(a - b) < tol; }

// --- validation of the shipped demo bundle ---
run(`S.errors=[];S.warnings=[];S.infos=[];validateManifest(${JSON.stringify(manifest)},"_manifest.json");
     ${JSON.stringify(profiles)}.forEach(p=>{const q=validateProfile(p,p.id+".json");if(q)S.profiles.push(q)});
     for(const id of S.referenced) S.obs.set(id,{state:0,alpha:1});`);
const errs = run("S.errors"), warns = run("S.warnings");
check("demo ZIP validates with no errors", errs.length === 0, errs.join(" | "));
check("demo ZIP validates with no warnings", warns.length === 0, warns.join(" | "));
check("loaded 5 profiles and 13 signs",
  run("S.profiles.length") === 5 && run("S.referenced.size") === 13);

// --- invariant: all unknown -> posterior proportional to prior_prob + prior0 ---
run("S.last=compute()");
const base = run("JSON.parse(JSON.stringify(S.last))");
const prior0 = run("S.prior0");
const sum = profiles.reduce((a, p) => a + p.prior_prob, 0) + prior0;
for (const row of base.rows) {
  const expected = profiles.find(p => p.id === row.id).prior_prob / sum;
  check(`all-unknown posterior for ${row.id} = prior/(sum+prior0)`,
    approx(row.posterior, expected, 1e-12), `${row.posterior} vs ${expected}`);
}
check("all-unknown residual = prior0/(sum+prior0)",
  approx(base.residual.posterior, prior0 / sum, 1e-12));
check("all-unknown has U = 0", base.residual.U === 0);
check("all-unknown E is null", base.rows.every(r => r.E === null));
run("renderPrint()");
const audit0 = run('document.getElementById("print-sheet").textContent');
check("print audit reports numeric prior0", audit0.includes("prior0=0.050") && !audit0.includes("NaN"));

// --- typical clear-cell presentation ranks ccRCC first ---
function setObs(map) {
  run(`S.obs=new Map(); for(const id of S.referenced) S.obs.set(id,{state:0,alpha:1});
       ${JSON.stringify(map)}.forEach(([id,st,a])=>S.obs.set(id,{state:st,alpha:a})); S.last=compute();`);
  return run("JSON.parse(JSON.stringify(S.last))");
}
let r = setObs([
  ["avid_corticomedullary_enhancement", 1, 1],
  ["washout_on_equilibrium_phase", 1, 1],
  ["opposed_phase_signal_drop", 1, 1],
]);
check("classic ccRCC signs rank ccRCC first", r.rows.slice().sort((a,b)=>b.posterior-a.posterior)[0].id === "ccrcc");

// --- residual fires when every top profile contradicts a finding ---
r = setObs([["macroscopic_fat", 1, 1]]);
check("contradicted finding raises U", r.residual.U > 0, `U=${r.residual.U.toFixed(3)}`);
check("contradicted finding raises residual support",
  r.residual.posterior > base.residual.posterior * 10,
  `${base.residual.posterior.toFixed(4)} -> ${r.residual.posterior.toFixed(4)}`);
check("residual lists the contradicted sign", r.residual.uTerms.some(t => t.id === "macroscopic_fat"));

// --- evidence visualization projections ---
run("S.plotMode='tree'; renderPlot()");
const treeSvg = run('document.getElementById("plot").innerHTML');
check("evidence tree renders an SVG with axes",
  treeSvg.includes("<svg") && treeSvg.includes("Evidence balance E") && treeSvg.includes("None of the above"));
const projected = run("JSON.parse(JSON.stringify(projectPoints(S.last)))");
const resPt = projected.find(p => p.kind === "res");
check("residual projection uses misfit axis with positive shift",
  resPt && resPt.x === -1 && resPt.y > 0, `x=${resPt?.x} y=${resPt?.y}`);
const ccPt = projected.find(p => p.id === "ccrcc");
check("diagnosis projection y = S - log(prior)",
  ccPt && approx(ccPt.y, ccPt.row.S - Math.log(ccPt.row.prior), 1e-12));
run("S.plotMode='heat'; renderPlot()");
const heatHtml = run('document.getElementById("plot").innerHTML');
check("contribution map shows observed sign and residual column",
  heatHtml.includes("Macroscopic fat") && heatHtml.includes(">None<"));
run("S.plotMode='tree3d'; renderPlot()");
const tree3dHtml = run('document.getElementById("plot").innerHTML');
check("3D tree renders a canvas with orbit controls",
  tree3dHtml.includes("<canvas") && tree3dHtml.includes("Auto-rotate") && tree3dHtml.includes("log(prior)"));
const p3 = run("JSON.parse(JSON.stringify(projectPoints3D(S.last)))");
const r3 = p3.pts.find(p => p.kind === "res");
check("3D z axis is log(prior), residual uses prior0",
  p3.pts.filter(p => p.kind === "dx").every(p => approx(p.lp, Math.log(p.row.prior)))
  && approx(r3.lp, Math.log(run("S.prior0"))), `residual z=${r3.lp.toFixed(3)}`);
const byZ = p3.pts.slice().sort((a,b) => a.lp-b.lp);
check("3D scene z preserves prior ordering",
  byZ.every((p,i) => i===0 || p.Z >= byZ[i-1].Z));
run("renderPrint()");
check("print audit records the 3D z coordinate",
  run('document.getElementById("print-sheet").textContent').includes("scene z="));

// --- deterministic evidence embedding ---
run("S.plotMode='embed'; renderPlot()");
const embedHtml = run('document.getElementById("plot").innerHTML');
check("embedding view renders a canvas with component axes",
  embedHtml.includes("<canvas") && embedHtml.includes("Components 1–3"));
const emb = run("JSON.parse(JSON.stringify(embeddingData(S.last,false)))");
const emb2 = run("JSON.parse(JSON.stringify(embeddingData(S.last,false)))");
check("embedding has root, 5 diagnoses and residual",
  emb && emb.pts.filter(p => p.kind === "root").length === 1
  && emb.pts.filter(p => p.kind === "dx").length === 5
  && emb.pts.filter(p => p.kind === "res").length === 1);
check("embedding is deterministic", JSON.stringify(emb.pts) === JSON.stringify(emb2.pts));
check("embedding eigenvalues are non-increasing",
  emb.eigvals.every((v, i) => i === 0 || v <= emb.eigvals[i-1] + 1e-9),
  emb.eigvals.map(v => v.toFixed(3)).join(","));
const rootEmb = emb.pts.find(p => p.kind === "root");
const ccEmb = emb.pts.find(p => p.id === "ccrcc");
const deltaNorm = Math.sqrt(ccEmb.row.contrib.reduce((s, [,d]) => s + d*d, 0));
check("embedding root distance = ‖Δ vector‖",
  rootEmb.rootDist === 0 && approx(ccEmb.rootDist, deltaNorm, 1e-4),
  `${ccEmb.rootDist.toFixed(6)} vs ${deltaNorm.toFixed(6)}`);
run("renderPrint()");
const auditEmb = run('document.getElementById("print-sheet").textContent');
check("print audit records embedding components",
  auditEmb.includes("EVIDENCE EMBEDDING") && auditEmb.includes("dist_from_root="));
run("S.obs=new Map();for(const id of S.referenced)S.obs.set(id,{state:0,alpha:1});S.last=compute();");
check("embedding unavailable with no observations", run("embeddingData(S.last,false)") === null);
run("S.plotMode='tree'");

// --- alpha = 0 is equivalent to unknown ---
r = setObs([["avid_corticomedullary_enhancement", 1, 0]]);
check("alpha=0 equals unknown",
  r.rows.every((row, i) => approx(row.posterior, base.rows[i].posterior, 1e-12)));

// --- E metric: +1, -1, and cancellation ---
function tiny(lrApos, lrAneg, lrBpos, lrBneg) {
  run(`S.profiles=[{id:"a",name:"A",prior:0.5,signs:new Map([["s",{lrPos:${lrApos},lrNeg:${lrAneg},source:"t",definition:"t"}]])},
                {id:"b",name:"B",prior:0.5,signs:new Map([["s",{lrPos:${lrBpos},lrNeg:${lrBneg},source:"t",definition:"t"}]])}];
       S.referenced=new Set(["s"]); S.obs=new Map([["s",{state:0,alpha:1}]]);`);
}
tiny(Math.E, Math.exp(-1), 1, 1);
check("E = +1 for a single supporting sign",
  approx(setObs([["s",1,1]]).rows[0].E, 1));
check("E = -1 for a single contradicting sign",
  approx(setObs([["s",-1,1]]).rows[0].E, -1));
check("E = 0 for alpha=0", setObs([["s",1,0]]).rows[0].E === null);

// --- neutral signs cannot change the ranking ---
run(`S.profiles=[{id:"a",name:"A",prior:0.5,signs:new Map([["s",{lrPos:1,lrNeg:1,source:"t",definition:"t"}]])},
              {id:"b",name:"B",prior:0.5,signs:new Map([["s",{lrPos:1,lrNeg:1,source:"t",definition:"t"}]])}];
     S.referenced=new Set(["s"]); S.obs=new Map([["s",{state:0,alpha:1}]]); S.last=compute();`);
const neutral0 = run("JSON.stringify(S.last)");
const neutral1 = setObs([["s",1,1]]);
check("all-neutral signs leave posterior unchanged",
  approx(neutral1.rows[0].posterior, JSON.parse(neutral0).rows[0].posterior, 1e-12));
check("all-neutral signs leave E null", neutral1.rows.every(x => x.E === null));

// --- deterministic tie-break by profile id ---
check("equal scores tie-break by id", neutral1.rows.map(x => x.id).join(",") === "a,b");

console.log(failures ? `\n${failures} FAILED` : "\nAll checks passed.");
process.exit(failures ? 1 : 0);
