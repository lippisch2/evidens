// Validate both hepatic bundles using index.html's own validation logic.
// Run with: node validate_hepatic.mjs
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "index.html"), "utf8");
const scripts = [...html.matchAll(/<script>\s*([\s\S]*?)<\/script>/g)].map(m => m[1]);
const source = scripts[scripts.length - 1];

const els = new Map();
const stubEl = id => ({
  id, addEventListener() {}, innerHTML: "", textContent: "", style: {},
  classList: { add() {}, remove() {} }, querySelectorAll() { return []; }, querySelector() { return null; }, dataset: {},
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

const stripJsonComments = run("stripJsonComments");

let failures = 0;
function check(name, condition, detail = "") {
  const ok = !!condition;
  if (!ok) failures++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? " — " + detail : ""}`);
}

function validateBundle(dir, expectProfiles, expectSigns) {
  const readJSON = f => JSON.parse(stripJsonComments(fs.readFileSync(f, "utf8")));
  const manifest = readJSON(path.join(dir, "_manifest.json"));
  const profileFiles = fs.readdirSync(dir).filter(f => f.endsWith(".json") && f !== "_manifest.json").sort();
  const profiles = profileFiles.map(f => readJSON(path.join(dir, f)));
  // full state reset: this validator validates TWO bundles in one process
  run(`S.errors=[];S.warnings=[];S.infos=[];S.profiles=[];S.referenced=new Set();S.signIndex=new Map();S.obs=new Map();S.last=null;
       validateManifest(${JSON.stringify(manifest)},"_manifest.json");
       ${JSON.stringify(profiles)}.forEach(p=>{const q=validateProfile(p,p.id+".json");if(q)S.profiles.push(q)});
       for(const id of S.referenced) S.obs.set(id,{state:0,alpha:1});`);
  const errs = run("S.errors"), warns = run("S.warnings");
  check(`${dir}: zero errors`, errs.length === 0, errs.join(" | "));
  check(`${dir}: zero warnings`, warns.length === 0, warns.join(" | "));
  check(`${dir}: loaded ${expectProfiles} profiles and ${expectSigns} signs`,
    run("S.profiles.length") === expectProfiles && run("S.referenced.size") === expectSigns,
    `profiles=${run("S.profiles.length")} signs=${run("S.referenced.size")}`);
  const manifestIds = new Set(manifest.signs.map(s => s.id));
  const refIds = run("S.referenced");
  let ok = true;
  refIds.forEach(id => { if (!manifestIds.has(id)) ok = false; });
  check(`${dir}: every referenced sign declared`, ok);
  check(`${dir}: no orphan signs`, refIds.size === manifestIds.size, `ref=${refIds.size} decl=${manifestIds.size}`);
  return { manifest, profiles };
}

function setObs(map) {
  run(`S.obs=new Map(); for(const id of S.referenced) S.obs.set(id,{state:0,alpha:1});
       ${JSON.stringify(map)}.forEach(([id,st,a])=>S.obs.set(id,{state:st,alpha:a})); S.last=compute();`);
  return run("JSON.parse(JSON.stringify(S.last))");
}
const top = r => r.rows.slice().sort((a, b) => b.posterior - a.posterior)[0].id;
const top3 = r => r.rows.slice().sort((a, b) => b.posterior - a.posterior)
  .slice(0, 3).map(x => `${x.id}:${x.posterior.toFixed(3)}`).join(" ");

// ---- weighted bundle ----
validateBundle("/tmp/opencode/hep-extract/weighted", 15, 38);

let r = setObs([["morph_intralesional_gas", 1, 1], ["ct_target_sign", 1, 1]]);
check("gas + target sign ranks pyogenic abscess first", top(r) === "pyogenic_abscess", top3(r));

r = setObs([["morph_daughter_cysts", 1, 1], ["morph_cystic_fluid", 1, 1]]);
check("daughter cysts rank hydatid cyst first", top(r) === "hydatid_cyst", top3(r));

r = setObs([["us_ceus_centripetal_fill_in", 1, 1], ["mr_t2_marked_hyperintense", 1, 1]]);
check("centripetal fill-in + T2 lightbulb ranks hemangioma first", top(r) === "hemangioma", top3(r));

r = setObs([["ct_fluid_attenuation", 1, 1], ["us_posterior_acoustic_enhancement", 1, 1]]);
check("fluid attenuation + through-transmission ranks simple cyst first", top(r) === "simple_cyst", top3(r));

r = setObs([["mr_arterial_hyperenhancement", 1, 1], ["mr_washout", 1, 1], ["mr_hbp_hypointense", 1, 1], ["morph_capsule", 1, 1]]);
check("APHE + washout + capsule + HBP hypointensity ranks HCC first", top(r) === "hcc", top3(r));

r = setObs([["mr_arterial_hyperenhancement", 1, 1], ["mr_washout", 1, 1]]);
check("APHE + washout keeps HCC within top 3 (no cirrhosis sign encoded)",
  r.rows.slice().sort((a, b) => b.posterior - a.posterior).slice(0, 3).some(x => x.id === "hcc"), top3(r));

r = setObs([["mr_opposed_phase_drop", 1, 1], ["us_hyperechoic", 1, 1]]);
check("fat signs rank focal fatty infiltration or adenoma in top 2",
  ["focal_fatty_infiltration", "adenoma"].includes(top(r)), top3(r));

// ---- skeleton bundle: neutral placeholders must not change the ranking ----
validateBundle("/tmp/opencode/hep-extract/skeleton", 15, 38);
run("S.last=compute();");
const base = run("JSON.parse(JSON.stringify(S.last))");
const r2 = setObs([["morph_intralesional_gas", 1, 1], ["mr_t2_marked_hyperintense", 1, 1]]);
const sameOrder = JSON.stringify(r2.rows.map(x => [x.id, x.posterior.toFixed(12)])) ===
                  JSON.stringify(base.rows.map(x => [x.id, x.posterior.toFixed(12)]));
check("skeleton: toggled signs leave posterior unchanged (all neutral)", sameOrder && r2.residual.U === 0);

console.log(failures ? `\n${failures} FAILED` : "\nAll checks passed.");
process.exit(failures ? 1 : 0);
