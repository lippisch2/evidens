// Validate the adrenal_incidentaloma bundle using index.html's own validation logic.
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";

const here = "/home/hamza/evidens";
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
const readJSON = f => JSON.parse(stripJsonComments(fs.readFileSync(f, "utf8")));

const dir = "/tmp/opencode/adrenal-extract";
const manifest = readJSON(path.join(dir, "_manifest.json"));
const profileFiles = fs.readdirSync(dir).filter(f => f.endsWith(".json") && f !== "_manifest.json").sort();
const profiles = profileFiles.map(f => readJSON(path.join(dir, f)));

let failures = 0;
function check(name, condition, detail = "") {
  const ok = !!condition;
  if (!ok) failures++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? " — " + detail : ""}`);
}

run(`S.errors=[];S.warnings=[];S.infos=[];S.profiles=[];S.referenced=new Set();S.signIndex=new Map();S.obs=new Map();S.last=null;
     validateManifest(${JSON.stringify(manifest)},"_manifest.json");
     ${JSON.stringify(profiles)}.forEach(p=>{const q=validateProfile(p,p.id+".json");if(q)S.profiles.push(q)});
     for(const id of S.referenced) S.obs.set(id,{state:0,alpha:1});`);
const errs = run("S.errors"), warns = run("S.warnings");

check("zero errors", errs.length === 0, errs.join(" | "));
check("zero warnings", warns.length === 0, warns.join(" | "));
check("loaded 8 profiles and 14 signs",
  run("S.profiles.length") === 8 && run("S.referenced.size") === 14,
  `profiles=${run("S.profiles.length")} signs=${run("S.referenced.size")}`);

const manifestIds = new Set(manifest.signs.map(s => s.id));
check("manifest has 14 signs", manifest.signs.length === 14, `got ${manifest.signs.length}`);
const refIds = run("S.referenced");
let allDeclared = true;
refIds.forEach(id => { if (!manifestIds.has(id)) allDeclared = false; });
check("every referenced sign declared", allDeclared);
check("no orphan signs", refIds.size === manifestIds.size, `ref=${refIds.size} decl=${manifestIds.size}`);
for (const p of profiles) {
  check(`profile ${p.id} covers all 14 signs`, Object.keys(p.signs).length === 14, `has ${Object.keys(p.signs).length}`);
  check(`prior ${p.id} in (0,1)`, p.prior_prob > 0 && p.prior_prob < 1, `prior_prob=${p.prior_prob}`);
  check(`lr_reference ${p.id} non-empty`, typeof p.lr_reference === "string" && p.lr_reference.trim().length > 0);
}

const ID_RE = /^[a-z0-9][a-z0-9_]*$/;
for (const s of manifest.signs) check(`sign id ${s.id} valid`, ID_RE.test(s.id));
for (const p of profiles) check(`profile id ${p.id} valid`, ID_RE.test(p.id));

// --- clinical smoke tests ---
function setObs(map) {
  run(`S.obs=new Map(); for(const id of S.referenced) S.obs.set(id,{state:0,alpha:1});
       ${JSON.stringify(map)}.forEach(([id,st,a])=>S.obs.set(id,{state:st,alpha:a})); S.last=compute();`);
  return run("JSON.parse(JSON.stringify(S.last))");
}
const top = r => r.rows.slice().sort((a, b) => b.posterior - a.posterior)[0].id;
const top3 = r => r.rows.slice().sort((a, b) => b.posterior - a.posterior)
  .slice(0, 3).map(x => `${x.id}:${x.posterior.toFixed(3)}`).join(" ");

let r = setObs([["nc_ct_lt_10hu", 1, 1], ["ct_rapid_washout", 1, 1], ["mr_opposed_phase_signal_drop", 1, 1]]);
check("lipid-rich + washout + chemical-shift drop ranks adenoma first",
  top(r) === "adenoma", top3(r));

r = setObs([["nc_ct_hyperdense_hemorrhage", 1, 1], ["size_gt_4cm", 1, 1], ["morph_heterogeneous", 1, 1]]);
check("hyperdense hemorrhage + large + heterogeneous ranks hematoma first",
  top(r) === "hematoma", top3(r));

r = setObs([["cystic_fluid_attenuation", 1, 1], ["mr_t2_very_hyperintense", 1, 1], ["morph_smooth_well_circumscribed", 1, 1]]);
check("water density + T2 bright + smooth ranks simple cyst first",
  top(r) === "simple_cyst", top3(r));

r = setObs([["bilateral", 1, 1], ["bilateral_multiple_nodules", 1, 1]]);
check("bilateral multiple small nodules ranks hyperplasia first",
  top(r) === "bilateral_hyperplasia", top3(r));

r = setObs([["fat_within_lesion", 1, 1]]);
check("macroscopic fat ranks myelolipoma first", top(r) === "myelolipoma", top3(r));

r = setObs([["local_invasion", 1, 1], ["size_gt_4cm", 1, 1], ["morph_heterogeneous", 1, 1], ["morph_calcification", 1, 1]]);
check("invasion + large + heterogeneous + calcification ranks ACC first",
  top(r) === "acc", top3(r));

r = setObs([["mr_t2_very_hyperintense", 1, 1], ["morph_heterogeneous", 1, 1], ["nc_ct_hyperdense_hemorrhage", 0, 1]]);
check("T2 lightbulb + heterogeneity (no hemorrhage) ranks pheochromocytoma first",
  top(r) === "pheochromocytoma", top3(r));

console.log(failures ? `\n${failures} FAILED` : "\nAll checks passed.");
process.exit(failures ? 1 : 0);
