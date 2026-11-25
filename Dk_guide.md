# Dk_guide — authoring a differential bundle for Evidens

This guide is written for an LLM asked to *create a differential-diagnosis bundle* for
Evidens. The bundle is a ZIP containing one canonical manifest and one JSON profile per
diagnosis. Evidens does no AI scoring: it applies deterministic likelihood math to the
numbers you supply.

Your job is to turn a requested clinical topic (or any other classification problem) into
auditable, literature-anchored JSONC files. **Never invent evidence.** If a value is an
approximation or an assumption, say so in a JSON comment and in `source`.

---

## 0. Non-negotiable rules

1. **Exact sign IDs only.** A sign ID must match `^[a-z0-9][a-z0-9_]*$`, be stable ASCII,
   and be declared in `_manifest.json`. A profile may not introduce a new sign.
2. **English display text.** `label`, `category`, `definition`, `name`, `source`, and
   `lr_reference` are English. IDs stay lowercase ASCII.
3. **Explicit LRs only.** Every diagnosis/sign entry must contain positive finite numbers
   `lr_pos` and `lr_neg`, plus non-empty `source` and `definition` strings.
   `OR`-only, probability-only, or free-text-only entries are rejected.
4. **Citations live inside the JSON as comments.** Use `//` or `/* */`. The loader strips
   comments before parsing and preserves strings, so URLs containing `//` are safe.
5. **Priors are probability weights**, not logits: `log(prior_prob)` is added to the score.
   Document where the prior came from. Exact `0` and `1` are clamped.
6. **No hidden clinical claim.** Outputs are normalized relative support, not validated
   probabilities. Include `NOT FOR CLINICAL USE` in file headers.
7. **Conditional independence is assumed.** Avoid redundant signs where possible; if two
   signs are correlated, say so in a comment.
8. **`None of the above` is a misfit residual**, not a diagnosis. Do not encode it as a
   profile.
9. **Respect clamps.** LRs are clamped to `[1e-4, 1e4]`; prefer values inside that range
   and explain any cap in a comment.
10. **Radiologic bundles use a fixed four-category vocabulary.** In `_manifest.json`,
    every sign `category` must be exactly one of `"modality agnostic"`, `"us"`, `"ct"`,
    or `"mri"`. Do not invent labels such as `"Imaging"`, `"Morphology"`,
    `"Ultrasound"`, `"CEUS"`, or `"MR"`. Non-radiologic differentials may use
    topic-specific category labels.

---

## 1. Clarify the task before writing

Ask the requester (or decide and document):

- What is the exact differential set? What is *excluded* and why?
- What population/setting defines the priors (screening, surgical cohort, referral clinic)?
- What observations are available (CT, MRI, labs, examination, history)?
- For radiologic topics, classify each observation as `modality agnostic`, `us`, `ct`,
  or `mri` before writing its ID.
- Should priors be literature-based or explicitly assumed?
- Which sources are allowed? Prefer peer-reviewed studies with extractable counts,
  sensitivity/specificity, or frequencies.

If a sign/diagnosis pair has no usable evidence, either omit it (treated as neutral) or
set `lr_pos = lr_neg = 1` with a comment such as `// assumption: no discriminative
evidence located; neutral LR`. Do not fabricate precision.

---

## 2. Design the sign registry

Choose signs that are:

- **Observable as present / absent / unknown** from the same information source.
- **Discriminating** between at least two diagnoses.
- **Not compound** ("fat + calcification" should be two signs).
- **Not redundant** where avoidable (e.g. washout and prolonged enhancement are opposites;
  keep both only if you want the model to be able to detect contradictory input).

For each sign provide:

| Field | Rule |
| --- | --- |
| `id` | lowercase ASCII, stable, regex-validated |
| `label` | short English label shown in the UI |
| `category` | required grouping label; for radiologic bundles exactly `"modality agnostic"`, `"us"`, `"ct"`, or `"mri"`; non-radiologic bundles may use topic-specific labels |
| `definition` | precise enough that two readers would agree on present/absent |
| `order` | optional number controlling display order |

Only signs referenced by at least one profile appear in the matrix; orphan signs are hidden.

### 2a. Radiologic bundles: category contract

If the differential is radiologic, the sign registry uses **only these four distinct
categories**, with these exact case-sensitive strings:

| Category | Put here | Examples | Do not put here |
| --- | --- | --- | --- |
| `modality agnostic` | Morphology or behaviour that can be defined once and judged on more than one technique | cystic vs solid morphology, wall/septations, calcification when definition is technique-independent, fat when visible on multiple techniques, interval growth | enhancement phases, MR sequences, CEUS behaviour, technique-specific measurement thresholds |
| `us` | Grayscale ultrasound, Doppler, CEUS, elastography, and other US-derived observations | anechoic focus, posterior acoustic enhancement, CEUS centripetal fill-in, US-detected daughter cysts | CT washout, MRI hepatobiliary phase, findings only visible on CT/MRI |
| `ct` | Non-contrast and contrast-enhanced CT observations, including CT attenuation and CT-derived enhancement phases | portal venous washout on CT, arterial hyperenhancement on CT, CT attenuation/HU thresholds | MR sequence features, CEUS timing, generic morphology that belongs in `modality agnostic` |
| `mri` | All MR sequences and MR contrast-agent phases | T1/T2 signal, DWI/ADC, in/opposed phase, dynamic gadolinium washout, hepatobiliary phase hypointensity | CT-only phases, ultrasound-only signs, non-imaging labs or history |

Rules:

- **Do not create extra categories.** CEUS is `us`; DWI/ADC and hepatobiliary phase are
  `mri`; CT perfusion or HU thresholds are `ct`. Do not use `"Imaging"`, `"Morphology"`,
  `"Ultrasound"`, `"MR"`, `"CEUS"`, or mixed labels such as `"CT/MRI"`.
- **The category is metadata, not a fifth LR.** It groups the UI and future modality
  views; it does not change `lr_pos`, `lr_neg`, or the score by itself.
- **Assign by information source, not by the diagnosis.** The same biological feature
  should not be duplicated as both `modality agnostic` and `ct`/`mri` unless you truly
  intend two separate observable inputs with separate definitions and sources.
- **Prefer modality-agnostic signs first.** Put them early in `order` (for example
  `100–199`), then `us` (`200–299`), `ct` (`300–399`), and `mri` (`400–499`).
- **Unused categories may be omitted.** A radiologic bundle does not need to populate all
  four buckets, but it must not invent a fifth.

Example manifest entries:

```js
{"id": "morph_cystic", "label": "Predominantly cystic morphology",
 "category": "modality agnostic", "definition": "...", "order": 100},
{"id": "us_anechoic", "label": "Anechoic on ultrasound",
 "category": "us", "definition": "...", "order": 210},
{"id": "ct_portal_washout", "label": "Portal venous washout on CT",
 "category": "ct", "definition": "...", "order": 310},
{"id": "mri_hbp_hypointensity", "label": "Hepatobiliary phase hypointensity",
 "category": "mri", "definition": "...", "order": 410}
```

---

## 3. Deriving likelihood ratios

Let `D` be the diagnosis and `C` the comparator used by the study. Define sign `+` as
present.

From a 2×2 table:

```
              D      C
sign +        a      b
sign -        c      d

sensitivity = a/(a+c)
specificity = d/(b+d)
LR+ = sensitivity/(1-specificity)
LR- = (1-sensitivity)/specificity
```

From reported group frequencies:

```
LR+ = P(sign + | D) / P(sign + | C)
LR- = P(sign - | D) / P(sign - | C)
```

Write the arithmetic in the comment above the value:

```js
// PMID 12345678: sign present in 78/100 D and 20/100 C.
// LR+ = 0.78/0.20 = 3.90; LR- = 0.22/0.80 = 0.28.
"s": {"lr_pos": 3.90, "lr_neg": 0.28, "source": "PMID 12345678", "definition": "..."}
```

Important direction rule: if the paper reports *the inverse contrast* (C vs D), swap the
numbers before assigning them to D. State the comparator in `lr_reference`.

If only an odds ratio is reported, **do not split it** into `LR+`/`LR-`: many (sens, spec)
pairs share the same OR. Find the underlying counts or sensitivity/specificity instead.
If impossible, use neutral `1/1` with an explicit assumption comment.

PPV/NPV are not LRs by themselves. Convert them only if the study prevalence is known:

```
sens = PPV·prev / [PPV·prev + (1-NPV)·(1-prev)]
spec = NPV·(1-prev) / [(1-NPV)·(1-prev) + PPV·prev]
```

Then use the LR formulas above and show the conversion in the comment.

---

## 4. Priors

Use a cited prevalence or cohort composition when possible. Record it in a header comment:

```js
// Prior: surgical cohort PMID 39881216, D subset 82/561 = 0.146.
```

If priors are assumed, say so:

```js
// Prior: equal-weight working assumption; no prevalence source located.
```

Priors do not need to sum to 1; Evidens renormalizes them together with `prior0`. Do not
use `logit(prior_prob)` — the engine uses `log(prior_prob)`.

---

## 5. JSONC citation style

The app accepts JSON with comments. Prefer comments immediately above each value:

```js
{
  // D — example diagnosis
  "schema_version": 1,
  "id": "d",
  "name": "Example disease",
  "prior_prob": 0.2,
  "lr_reference": "Comparator cohorts of the cited studies; not a single common reference.",
  "signs": {
    // sign_a — short definition of the sign.
    // PMID 111: sens 80%, spec 75% for D vs comparator.
    // LR+ 0.80/0.25 = 3.20; LR- 0.20/0.75 = 0.27.
    "sign_a": {
      "lr_pos": 3.20,
      "lr_neg": 0.27,
      "source": "PMID 111",
      "definition": "Short definition of the sign."
    }
  }
}
```

Block comments also work:

```js
/* Multi-line note:
   - derived from subgroup frequencies, not a validated model
   - comparator: non-D solid lesions
*/
```

---

## 6. Complete minimal example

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
    {"id": "sign_a", "label": "Sign A", "category": "Test", "definition": "Finding A is present.", "order": 10},
    {"id": "sign_b", "label": "Sign B", "category": "Test", "definition": "Finding B is present.", "order": 20}
  ]
}
```

### `d.json`

```js
/**
 * Example disease (d). All citations are comments beside the values they support.
 * NOT FOR CLINICAL USE.
 */
{
  "schema_version": 1,
  "id": "d",
  "name": "Example disease",
  "prior_prob": 0.2,
  "lr_reference": "Comparator cohort from PMID 111 and PMID 222.",
  "signs": {
    // sign_a — Finding A is present.
    // PMID 111: 80/100 D vs 20/100 comparator. LR+ 4.00; LR- 0.25.
    "sign_a": {"lr_pos": 4.00, "lr_neg": 0.25,
               "source": "PMID 111", "definition": "Finding A is present."},
    // sign_b — Finding B is present.
    // PMID 222: sens 50%, spec 90%. LR+ 5.00; LR- 0.56.
    "sign_b": {"lr_pos": 5.00, "lr_neg": 0.56,
               "source": "PMID 222", "definition": "Finding B is present."}
  }
}
```

### `e.json`

```js
{
  "schema_version": 1,
  "id": "e",
  "name": "Alternative disease",
  "prior_prob": 0.8,
  "lr_reference": "Same comparator cohorts as d.json.",
  "signs": {
    // Inverse of the d.json estimates for sign_a.
    "sign_a": {"lr_pos": 0.25, "lr_neg": 4.00,
               "source": "inverse of PMID 111", "definition": "Finding A is present."},
    // Inverse of the d.json estimates for sign_b.
    "sign_b": {"lr_pos": 0.56, "lr_neg": 5.00,
               "source": "inverse of PMID 222", "definition": "Finding B is present."}
  }
}
```

Package those three files into a ZIP. Put `_manifest.json` at the ZIP root.

---

## 7. Packaging and validation

```bash
zip example.zip _manifest.json d.json e.json
node test_math.mjs      # validates the shipped demo; adapt for your bundle if needed
```

Then load the ZIP in Evidens and check the **Validation report**:

- There must be **no errors**.
- Warnings should be understood, not ignored: clamped LRs, missing `lr_reference`,
  zero/one priors, skipped unsafe paths.
- All-unknown state should reproduce normalized priors (plus `prior0`).
- A deliberately contradictory finding should raise the residual `U`, not a diagnosis.

The **Print audit** output is the reproducibility artifact: it records the manifest hash,
all parameters, every observation, every Δ contribution with its source, residual terms,
and all validation messages.

---

## 8. Author checklist

- [ ] Scope and excluded alternatives are stated in comments/README.
- [ ] Every sign ID is manifest-declared, lowercase ASCII, stable.
- [ ] Radiologic bundle: every `category` is exactly `modality agnostic`, `us`, `ct`,
      or `mri`; no extra or free-form imaging categories.
- [ ] Radiologic bundle: modality-agnostic morphology signs come before US, CT, and
      MRI sign groups in `order`.
- [ ] Every profile has a unique valid `id` and non-empty English `name`.
- [ ] Every `prior_prob` has a stated source or explicit assumption.
- [ ] Every diagnosis/sign pair has finite positive `lr_pos` and `lr_neg`.
- [ ] Every value has `source` and `definition`; every source has a PMID/DOI/URL in a comment.
- [ ] Conversion arithmetic is written in the comment (sens/spec, counts, or frequencies).
- [ ] `lr_reference` is present and explains comparator heterogeneity.
- [ ] Correlated or redundant signs are disclosed.
- [ ] No OR was split; no PPV/NPV was used without prevalence.
- [ ] No clinical probability claims; prototype disclaimer retained.
- [ ] ZIP loads with zero validation errors.

---

## 9. Common mistakes

| Mistake | Fix |
| --- | --- |
| Using `logit(prior_prob)` | Use `log(prior_prob)`; the engine applies the log itself. |
| Splitting an OR into `LR+`/`LR-` | Find counts or sens/spec; otherwise use neutral `1/1` with a comment. |
| Reversing the study comparator | Recompute with `D` as numerator; document the direction. |
| Using a sign not in the manifest | Add it to `_manifest.json` or correct the ID. |
| Free-form imaging categories in a radiologic bundle | Use exactly `modality agnostic`, `us`, `ct`, `mri`; map CEUS to `us`, HU/CT washout to `ct`, DWI/HBP to `mri`. |
| Technique-specific sign in `modality agnostic` | Only use `modality agnostic` when the same definition is applicable across more than one modality. |
| Duplicating one finding as morphology plus modality-specific signs | Keep one sign unless you deliberately define two distinct observable inputs with separate sources. |
| Putting citations only in `source` | Also add `//` comments beside the numbers; this is what the user asked for. |
| Exact prior 0 or 1 | Use a small nonzero weight and document why. |
| Treating `None of the above` as a diagnosis | It is computed from misfit `U`; do not create a profile for it. |
| Meaningless "all present" scenario | Mark only observed signs; contradictory inputs legitimately drive the residual. |
