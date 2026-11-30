# Evidens — Differential Evidence Engine

A zero-backend, single-file HTML/JS tool that scores **any user-supplied differential
diagnosis bundle** against a case observation vector. Scoring is deterministic: no AI,
no free-text sign matching, no server, no hidden model weights.

## Principle

Most clinical practice runs on diagnostic scores and decision rules — Wells, LI-RADS,
Fleischner, ACR appropriateness criteria, and the like. Each one is a useful, bounded
instrument for a specific question, but they are usually hand-tuned, opaque in their
weighting, and tied to a narrow clinical context. Evidens is a generalization of that
idea: a single, transparent scoring engine for **any** differential diagnosis set,
where every weight is an explicit likelihood ratio sourced from the literature, every
sign is toggled by the clinician, and the arithmetic is visible at every step.

Instead of a black-box algorithm, Evidens treats each candidate diagnosis as a separate
Bayesian hypothesis. For each observed sign it applies the sign's positive/negative
likelihood ratio (`lr_pos` / `lr_neg`), weights it by a user-set confidence `αᵢ`,
and accumulates the log-evidence shift:

```
Δ'ₖᵢ = αᵢ · log(LRₖᵢ)      # LR+ if sign present, LR− if absent
Sₖ   = log(prior_probₖ) + Σ Δ'ₖᵢ
```

A residual hypothesis ("None of the above") captures findings no top-3 diagnosis can
explain, so contradictory or unexpected evidence raises the misfit index rather than
silently forcing a wrong choice:

```
S₀ = log(prior₀) + γ · U        # U = misfit, γ = residual gain
```

The result is fully auditable: every `Δ'` contribution carries its source citation,
the print sheet records all coordinates and validation messages, and nothing is
learned or fit — the math is the same on every run. It is a general-purpose shell for
evidence-based differential scoring, not a replacement for clinical judgment.

> **Research / decision-support prototype only.** Conditional independence between signs
> is assumed. Outputs are normalized *relative support*, not clinical probabilities.
> The demo bundles are not validated models and must not be used for patient care.

The shipped bundles are a solid-renal-mass example (`demo_profiles.zip`), a hepatic-mass
example (`hepatic_mass.zip` / `hepatic_mass_skeleton.zip`), an adrenal-incidentaloma
example (`adrenal_incidentaloma.zip`), and a diffuse-parenchymal-lung-disease example
(`pid_interstitial.zip`). The engine and schema are domain-agnostic — to author a bundle
for another topic, follow [`Dk_guide.md`](Dk_guide.md).

## What you see

- **Observations matrix** — collapsible sign categories (morphology first, then
  modality-specific `us` / `ct` / `mri` signs for radiologic bundles), tri-state
  `+` / `?` / `−` buttons, per-sign `α` weight slider, live filter.
- **Ranked differential** — every diagnosis with relative support, `E` evidence
  balance, and an expandable evidence breakdown showing each sign's contribution
  and source.
- **Evidence map** — four live views: 2D Evidence tree (zoomable, panable), 3D
  tree (`z = log(prior)`), 3D embedding (classical MDS over the Δ matrix), and
  Δ contribution heatmap. All render on a dependency-free canvas/SVG — no WebGL,
  no Three.js, no CDN for the plots.
- **Print audit** — browser print/screenshot as the export artifact.

![Dashboard: observations matrix (left) and ranked differential (right)](docs/screenshots/hepatic-tree.png)

![Evidence map — 3D tree](docs/screenshots/hepatic-tree3d.png)

![Evidence map — 3D embedding](docs/screenshots/hepatic-embed.png)

## Run

Open `index.html` in a modern browser, or serve the folder locally:

```bash
python3 -m http.server 8000
# then visit http://localhost:8000/
```

JSZip is loaded from a CDN, so first load needs network access (or vendor
`jszip.min.js` next to `index.html` and change the `<script src>`). The manifest
hash uses FNV-1a so it works even from `file://`.

Load any of the ZIP bundles with the file picker or drag-and-drop. Regenerate them with:

```bash
python3 make_demo_zip.py        # renal mass
python3 make_hepatic_zip.py     # hepatic mass: skeleton + literature-weighted
```

The active bundle title is shown in the header.

## ZIP layout

```
_manifest.json      canonical sign registry (required)
profile_a.json      one JSON per diagnosis
profile_b.json
...
```

**JSON comments are supported.** The loader strips `//` and `/* */` comments before
parsing, so citations can live beside the values they justify. Strings containing `//`
(such as URLs) are preserved.

### `_manifest.json`

```js
/*
 * Example differential — sign registry.
 * NOT FOR CLINICAL USE.
 */
{
  "schema_version": 1,
  "title": "Example differential (demo)",
  "signs": [
    {
      "id": "sign_a",
      "label": "Sign A",
      "category": "Test",
      "definition": "Finding A is present.",
      "order": 10
    }
  ]
}
```

`id` must match `^[a-z0-9][a-z0-9_]*$` and be unique. `label` is the display text
(English). `category` and `order` are optional UI metadata. Only signs referenced
by at least one profile appear in the matrix.

### Diagnosis profile

```js
{
  "schema_version": 1,
  "id": "d",
  "name": "Example disease",
  "prior_prob": 0.2,
  "lr_reference": "Comparator cohorts of the cited studies",
  "signs": {
    // PMID 12345678: sens 57.5%, spec 96.5% for D vs comparator.
    // LR+ 0.575/0.035 = 16.43; LR- 0.425/0.965 = 0.44.
    "sign_a": {
      "lr_pos": 16.43,
      "lr_neg": 0.44,
      "source": "PMID 12345678",
      "definition": "Finding A is present."
    }
  }
}
```

`lr_pos` / `lr_neg` must be positive finite numbers; they are clamped to
`[1e-4, 1e4]`. `source` and `definition` are required. A sign absent from a
profile contributes neutral evidence. `lr_reference` is optional free text; the
validation report lists every reference note because profiles built against
different comparator cohorts are not strictly comparable.

Validation collects *all* errors and warnings with file/sign context.

## Literature basis of the shipped demo

The renal-mass demo has 12 CT/MRI/morphology signs across 5 diagnoses. Where a
paper reported sensitivity/specificity, likelihood ratios were computed as
`LR+ = sens/(1−spec)` and `LR− = (1−sens)/spec`; the arithmetic is written in
the JSON comment above each value. Where only group frequencies, mean
enhancement indices, or PPV/NPV were reported, the value is marked `derived`.

Key sources (all cited inline in the profiles):

| Source | Data used |
| --- | --- |
| PMID 33779302 | Cortical-phase iodine concentration, high-grade ccRCC vs papillary II: sens 78.9%, spec 77.0% |
| PMID 19244046 | DCE-MRI tumor-to-cortex enhancement index: ccRCC 1.4, papillary 0.2, chromophobe 0.6 |
| PMID 36517429 | Central scar 53.5% vs 11.6% and SEI 41.9% vs 7.0%, oncocytoma vs ccRCC |
| PMID 26102422 | Chemical-shift signal drop >20% for ccRCC: sens 57.5%, spec 96.5%; low T2 frequencies |
| PMID 16507752 | Chemical-shift index for minimal-fat AML: sens 96%, spec 93% |
| PMID 29069911 | Hemorrhage on chemical-shift MRI, papillary RCC vs fat-poor AML: sens 75%, spec 78.6% |
| PMID 26663389 | Minimal-fat AML non-round/uncapsulated and prolonged enhancement: PPV/NPV converted to LR |
| PMID 16758161 | Low homogeneous T2 signal in 94% of papillary tumors; all clear cell hyperintense |
| PMID 26486936 | T2 ratio, chemical-shift index and CE-AUC across AMLwvf / cc / p / ch RCC |
| PMID 35371954 | CT features distinguishing chromophobe RCC from oncocytoma and AML without visible fat |
| PMID 15908544, 11144520, 18635625 | Macroscopic fat specificity, oncocytoma morphology, papillary encapsulation |
| PMID 39881216, 34097117 | Approximate subtype priors from surgical cohorts |

## Hepatic mass bundle

Two additional bundles are generated by `make_hepatic_zip.py`:

| File | Contents |
| --- | --- |
| `hepatic_mass_skeleton.zip` | 38 signs × 15 diagnoses, all LRs = 1/1, TODO citation comments. Safe template to fill in. |
| `hepatic_mass.zip` | Same skeleton with literature-anchored LRs and `//` citation/derivation comments. |

The sign registry is deliberately split into **modality-independent morphology** first
(`morph_*`: cystic fluid, septations, daughter cysts, calcification, macroscopic fat,
hemorrhage, necrosis, gas, central scar, capsule, mural nodule, thick wall, biliary
dilatation, capsular retraction, no mass effect), then **technique-dependent signs**
(`us_*` B-mode / Doppler / CEUS, `ct_*` non-contrast and dynamic phases, `mr_*` T1/T2,
DWI/ADC, dynamic phases, hepatobiliary phase, opposed phase). This lets the same
morphologic observation be reused across modalities without double-counting a
technique-specific duplicate.

The 15 diagnoses cover benign (simple cyst, hemangioma, FNH, adenoma, focal fatty
infiltration), malignant primary (HCC, mass-forming ICC, hepatic lymphoma,
hepatoblastoma), metastatic (colorectal, hypervascular), infectious (pyogenic and
amebic abscess, hydatid cyst), and cystic neoplasm (biliary cystadenoma /
cystadenocarcinoma). Priors are working weights for a mixed adult referral cohort
(PMID 31752038), not a prevalence table; they sum to 1.

Where a paper reported sensitivity/specificity, `LR+ = sens/(1−spec)` and
`LR− = (1−sens)/spec` are written out in comments. Examples: CEUS centripetal
fill-in for hemangioma (PMID 26649337), enhancing capsule and MRI APHE/washout for
HCC (PMID 33638582), HBP hypointensity (PMID 35579711), CRC metastasis CT/MRI
(PMID 32506935), septations/mural nodularity for biliary cystic neoplasm
(PMID 35188592; PMID 41909393), and fat fraction for adenoma vs FNH
(PMID 32318848). Many values are labelled **derived** — they come from group
frequencies, qualitative descriptions, or algorithm-level accuracy rather than
isolated sign-level likelihood ratios, and are intentionally conservative.
No serum labs, fever, travel history, age, or cirrhosis status are encoded as signs.

A review pass added scope/exclusion and design notes to the manifest headers
(technique signs from `ct_`/`mr_`/`us_` must be entered from ONE modality to avoid
double counting) and recalibrated two values: `morph_intralesional_gas` no longer
defaults to neutral 1/1 outside the abscess profiles (gas in an untreated focal
liver lesion is essentially abscess, so neutral entries forfeited the specificity
of the finding), and `crc_metastasis` `mr_washout` was reduced from 14.83 to 2.5 —
the cited per-lesion sens 89%/spec 94% describe MRI *detection* of CRLM, not the
washout sign, and CRLM washout is typically rim-type. Detection-level anchors are
now disclosed explicitly wherever they are used. Validate with
`node validate_hepatic.mjs`.

## Interstitial lung disease (PID) bundle

`pid_interstitial.zip` covers 12 diffuse parenchymal lung disease diagnoses
(UIP/IPF, idiopathic and CTD-associated NSIP, COP, chronic hypersensitivity
pneumonitis, sarcoidosis, LAM, PLCH, DIP, RB-ILD, LIP, pneumoconiosis) across 56
signs: HRCT patterns/findings/distribution, PFT physiology, demographics,
exposures (smoking, occupational dust, avian, mold, ILD-causing drugs), clinical
symptoms and physical signs, serology (ANA, RF, anti-CCP, ANCA, anti-Ro/La) and
biology (CRP/ESR, KL-6, SP-D, ACE, immunoglobulins, BAL lymphocytosis and
CD4/CD8 ratio). Scope and exclusions are stated in the manifest header;
composite HRCT "pattern" signs were deliberately removed because they double
count their own component findings under the conditional-independence assumption,
and near-universal symptoms (dyspnea, cough, fatigue) are held near LR 1 so they
cannot inflate the most common diagnosis. Priors are working weights that do not
sum to 1; the engine renormalizes with `prior0`. Regenerate with
`python3 make_pid_zip.py` or re-zip the `pid_interstitial/` folder directly.

## Adrenal incidentaloma bundle

`adrenal_incidentaloma.zip` covers 8 incidentaloma diagnoses (adenoma,
metastasis, pheochromocytoma, ACC, myelolipoma, hematoma, simple cyst, bilateral
nodular hyperplasia) across 14 signs: non-contrast HU (<10 / water-density /
hyperdense hemorrhage), washout, chemical-shift opposed-phase signal drop, marked
T2 hyperintensity, size >4 cm, heterogeneity, calcification, laterality
(bilateral, multiple nodules), local invasion, smooth margins and macroscopic
fat. A review pass added the two hallmark MRI discriminators (chemical-shift
drop for lipid-rich adenoma, T2 lightbulb for pheochromocytoma), scope and
exclusion notes (hormonal workup signs are out of scope by design), and a
disclosure that the priors are working weights summing to 1.11 — the engine
renormalizes them with `prior0`, so posteriors are unaffected. Validate with
`node validate_adrenal.mjs`.

## Scoring

For observed sign `i` and diagnosis `k`:

```
Δ'ₖᵢ = αᵢ · log(LRₖᵢ)          # LR+ if present, LR− if absent
Sₖ   = log(prior_probₖ) + Σ Δ'ₖᵢ
```

`αᵢ ∈ [0,1]` is the confidence multiplier; `α = 0` is equivalent to unknown.
Unobserved signs contribute nothing.

The residual ("None of the above") is an evidence-driven misfit index:

```
top-N       = 3 diagnoses ranked by Sₖ, tie-broken by id
U           = Σᵢ max(0, −maxₖ∈topN Δ'ₖᵢ)
S₀          = log(prior₀) + γ·U
```

γ (default 0.5) and prior₀ (default 0.05, log₁₀ slider) are user-adjustable.
Final relative support uses log-sum-exp over `[S₀, S₁ … Sₖ]`. In the renal demo,
toggling **Macroscopic fat** to present exercises the residual: classic AML is
excluded from that differential, so every loaded profile contradicts it.

A second, diagnosis-local metric is shown alongside support:

```
Eₖ = Σ Δ'ₖᵢ / Σ |Δ'ₖᵢ|        over observed signs only, in [−1, 1]
```

`E` answers "how well does this match the profile" independently of the
competitor set; `null` means insufficient evidence.

## Evidence map

Inspired by volBrain's cognitiveTree idea of branches representing candidate
conditions, the **Evidence map** panel has four live views:

### Evidence tree (default)

A dependency-free SVG projection of the full evidence vector:

- **Root** = prior / no-evidence state.
- **Branch** = one diagnosis; branch thickness scales with relative support.
- **x-axis** = `E`, evidence balance (`−1` coherent contradiction, `+1` coherent support).
- **y-axis** = `ΔS = S − log(prior) = Σ α·log(LR)`, net log-likelihood shift.
- **Node area** = normalized posterior support.
- **Purple diamond** = misfit residual; it uses the misfit axis `U`, not `E`.

This is a two-dimensional projection, not a learned embedding or a calibrated
probability surface. It is deterministic and refreshes with every toggle/slider.

### 3D tree (optional)

A software-rendered canvas view — no WebGL, Three.js, or CDN dependency, so it works
offline and in `file://`. Drag to orbit, use the wheel to zoom, and hover a node for
its support/E/ΔS/top drivers. "Reset view" and "Auto-rotate" are available.

- **x** = `E`, evidence balance (`−1` contradiction, `+1` support).
- **y** = `ΔS = S − log(prior)`, net log-likelihood shift.
- **z** = `log(prior)`, the remaining component of `S`. Each diagnosis lives on its
  own z-plane; its branch starts at the prior spine on the z-axis and runs in that
  plane to its current evidence state.
- **Sphere area** = posterior support; **purple diamond** = residual at `log(prior₀)`
  on the misfit axis.
- Grid = `z = 0` plane; tick labels show the corresponding `ΔS` and prior values.

The 3D tree view is still a three-axis projection of the evidence vector. Conditional
independence remains assumed. The exact coordinates are written into the print audit.

### 3D embedding (optional)

Uses the **full evidence vector** instead of three hand-picked axes. For each observed
sign, every diagnosis has a contribution `Δ′ₖᵢ = αᵢ·log(LRₖᵢ)`. Three extra rows are
appended: the no-evidence root (all zeros) and the residual misfit vector
(`max(0, −maxₖ∈topN Δ′ₖᵢ)`). Pairwise Euclidean distances between these vectors are
double-centred, and the leading three eigenvectors are extracted by power iteration
plus deflation. Deterministic seeds and a fixed sign/order convention make the result
reproducible; a basis-alignment step keeps the component orientation stable across
live toggles.

- **Distance** between nodes reflects how differently two diagnoses explain the
  observed findings; distance from the root equals `√(Σ Δ′²)`, the total evidence magnitude.
- **Geometry** is a deterministic classical-MDS projection, not a learned model.
- **Axes are an arbitrary rotation** — components 1–3 have no standalone clinical
  meaning. Neighbourhoods and distances are what matter.
- Node size = posterior support; white sphere = no-evidence root; purple diamond =
  residual. Same orbit/zoom/hover controls as the 3D tree.
- With no observations the view shows a prompt instead of an embedding.

The print audit records the observed sign list, eigenvalues, raw component
coordinates, and root distances. The audit calls the embedding without basis
alignment so printed coordinates are independent of UI history.

### Δ contribution map

A sign × diagnosis heatmap. Green cells support a column, red cells contradict it,
and `·` is neutral. The final column shows the best contradicted `Δ` among the
pre-residual top-N for the misfit residual.

## Print audit

**Print audit** renders a full audit sheet: timestamp, bundle title, manifest hash,
all profile priors and reference notes, parameters, top-N membership, every
observation with α, every Δ contribution with its source, residual terms, both the
analytic projection coordinates and the embedding components/root distances, and all
validation messages. Printing or screenshotting is the only export.

## Authoring another differential

See [`Dk_guide.md`](Dk_guide.md). It covers sign design, priors, LR derivation
from counts/sens/spec/frequencies, the OR trap, JSONC citation style, packaging,
validation, and an author checklist for LLMs.

## Tests

```bash
node test_math.mjs
```

Verified invariants: clean demo validation with commented JSON, numeric print audit,
all-unknown posterior equals normalized `prior_prob + prior₀`, `U = 0` with no
observations, residual rises only when a finding is contradicted by the top-N,
2D/3D/heatmap projections render (3D z = log(prior) with the residual at log(prior₀)),
the embedding is deterministic with non-increasing eigenvalues and root distance equal
to `‖Δ‖`, `α = 0` ≡ unknown, `E ∈ {−1,0,+1}`, neutral signs change nothing, and
deterministic id tie-breaking (38 checks).

A headless-browser smoke test additionally checks ZIP loading, live toggles, SVG
rendering, heatmap toggling, and print output. Both hepatic bundles pass the same
checks: 15 profiles / 38 signs / 38 matrix rows / 16 result rows, zero validation
errors or warnings, and working evidence-map and print projections. In the weighted
bundle, intralesional gas promotes pyogenic abscess, CEUS centripetal fill-in promotes
hemangioma, and daughter cysts promote hydatid cyst; in the skeleton bundle no sign
changes the ranking, confirming all placeholders are neutral. The same smoke tests
exercise the 3D canvas (drawing, pointer rotation, auto-rotate) and the embedding
view (root + diagnoses + residual, canvas drawing, print block).

## Known limitations

- Conditional independence is assumed; correlated signs double-count.
- Some demo LRs are derived approximations, flagged in their comments.
- `lr_reference` is not enforced; cross-study LRs may not be comparable.
- Literature ORs are not accepted — `OR = LR+/LR−` cannot be split without a convention.
- No synonym/phrasing resolution. The user must select the exact manifest labels.
- The evidence map is an interpretable projection, not a high-dimensional model.
