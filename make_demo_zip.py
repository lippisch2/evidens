#!/usr/bin/env python3
"""Generate the literature-anchored demo profile ZIP.

Every likelihood ratio carries its citation as a // comment inside the JSON.
Where a paper reports sensitivity/specificity, LR+ = sens/(1-spec) and
LR- = (1-sens)/spec are computed explicitly in the comment. Where only group
frequencies, mean enhancement indices, PPV/NPV, or a qualitative association
are reported, the LR is marked "derived" and the basis is stated.

This is a demonstration bundle, not a validated clinical model.
"""
import json
import zipfile
from pathlib import Path

SCHEMA_VERSION = 1

SIGNS = [
    ("avid_corticomedullary_enhancement", "Avid corticomedullary enhancement", "Enhancement",
     "Marked enhancement during the corticomedullary phase (high enhancement index or iodine concentration).", 10),
    ("washout_on_equilibrium_phase", "Washout on equilibrium phase", "Enhancement",
     "Decrease in attenuation from corticomedullary to equilibrium phase (absence of prolonged enhancement).", 20),
    ("prolonged_enhancement", "Prolonged enhancement", "Enhancement",
     "Persistent or progressive enhancement on delayed phases rather than washout.", 30),
    ("segmental_enhancement_inversion", "Segmental enhancement inversion", "Enhancement",
     "Reciprocal enhancement between two segments of the mass on biphasic CT.", 40),
    ("intratumoral_necrosis", "Intratumoral necrosis", "Morphology",
     "Non-enhancing necrotic/cystic degeneration within a solid mass (distinct from a central scar).", 45),
    ("central_scar", "Central scar", "Morphology",
     "Centrally located stellate low-attenuation or low-signal scar.", 50),
    ("capsule", "Capsule / pseudocapsule", "Morphology",
     "Well-defined low-signal rim surrounding the lesion.", 60),
    ("non_round_shape_without_capsule", "Non-round shape without capsule", "Morphology",
     "Irregular, non-round mass lacking a capsule on contrast-enhanced CT.", 70),
    ("macroscopic_fat", "Macroscopic fat", "Morphology",
     "Visible macroscopic fat (negative HU on CT / chemical-shift artefact); classic AML excluded here.", 80),
    ("calcification", "Calcification", "Morphology",
     "Calcific foci within the mass on unenhanced CT.", 90),
    ("opposed_phase_signal_drop", "Signal drop on opposed-phase MRI", "MRI",
     "Signal loss greater than 20% on opposed-phase compared with in-phase GRE (intracytoplasmic lipid).", 100),
    ("low_t2_signal", "Low T2 signal", "MRI",
     "Mass predominantly hypointense relative to renal cortex on T2-weighted MRI.", 110),
    ("intratumoral_hemorrhage", "Intratumoral hemorrhage", "MRI",
     "Blood products or susceptibility effect within the mass on MRI.", 120),
]
SIGNS_DEF = {s[0]: s[3] for s in SIGNS}


def E(lr_pos, lr_neg, source, *comments):
    return {"lr_pos": lr_pos, "lr_neg": lr_neg, "source": source, "comments": list(comments)}


CCLS = "PMID 36517429"
AMPLL = "PMID 26663389"
CHEM = "PMID 26102422"
HEM = "PMID 29069911"
DCE = "PMID 19244046"
CSAML = "PMID 16507752"
LOW_T2 = "PMID 16758161"

PROFILES = {
    "ccrcc": {
        "name": "Clear cell RCC", "prior_prob": 0.415,
        "prior_comment": "Prior approximated from surgical cohort PMID 39881216 (233/561 clear cell RCC).",
        "signs": {
            "avid_corticomedullary_enhancement": E(3.43, 0.27, "PMID 33779302; PMID 19244046",
                "PMID 33779302: cortical-phase normalized iodine concentration, high-grade ccRCC vs papillary type II.",
                "sens 78.9%, spec 77.0% -> LR+ 0.789/0.230 = 3.43; LR- 0.211/0.770 = 0.27.",
                "PMID 19244046: tumor-to-cortex enhancement index ccRCC 1.4 vs papillary 0.2 (supporting direction)."),
            "washout_on_equilibrium_phase": E(2.51, 0.15, AMPLL,
                "PMID 26663389: prolonged enhancement in 69% of minimal-fat AML vs about 10% of RCC (derived from PPV/NPV).",
                "Washout vs AML: LR+ 0.902/0.359 = 2.51; LR- 0.098/0.641 = 0.15."),
            "prolonged_enhancement": E(0.15, 2.51, AMPLL,
                "Inverse of the washout estimate derived from PMID 26663389 (PPV 62.5%, NPV 90.8%)."),
            "segmental_enhancement_inversion": E(0.17, 1.60, CCLS,
                "PMID 36517429: SEI in 7.0% ccRCC vs 41.9% oncocytoma.",
                "LR+ 0.070/0.419 = 0.17; LR- 0.930/0.581 = 1.60."),
            "intratumoral_necrosis": E(3.00, 0.50, "general radiology review (derived)",
                "derived: necrosis is a common high-grade ccRCC feature and is part of the high-risk phenotype."),
            "central_scar": E(0.22, 1.90, CCLS,
                "PMID 36517429: central scar in 11.6% ccRCC vs 53.5% oncocytoma.",
                "LR+ 0.116/0.535 = 0.22; LR- 0.884/0.465 = 1.90."),
            "capsule": E(0.50, 1.30, "PMID 26663389; PMID 18635625",
                "derived: capsule uncommon in the non-round minimal-fat AML phenotype; ccRCC usually capsulated only when small."),
            "non_round_shape_without_capsule": E(0.15, 2.51, AMPLL,
                "PMID 26663389: derived sens 64.1%, spec 90.2% from PPV 82.8% / NPV 95.6% at prevalence 29/143.",
                "Inverse for RCC: LR+ 0.098/0.641 = 0.15; LR- 0.902/0.359 = 2.51."),
            "macroscopic_fat": E(0.05, 1.05, "PMID 15908544",
                "PMID 15908544: intra-artefact signal loss in 23/23 AML vs 1/23 non-AML solid masses.",
                "Fat is highly specific for classic AML, which is excluded from this differential set."),
            "calcification": E(0.70, 1.10, "PMID 35371954",
                "derived direction only: calcification distinguished chromophobe RCC from oncocytoma (P=0.035); ccRCC intermediate."),
            "opposed_phase_signal_drop": E(16.43, 0.44, CHEM,
                "PMID 26102422: tumor-to-kidney signal drop >20% for ccRCC, sens 57.5%, spec 96.5%.",
                "LR+ 0.575/0.035 = 16.43; LR- 0.425/0.965 = 0.44."),
            "low_t2_signal": E(0.08, 4.00, "PMID 26102422; PMID 16758161",
                "PMID 26102422: homogeneous low T2 signal in 5% ccRCC vs 46.2% minimal-fat AML.",
                "PMID 16758161: all 42 clear cell carcinomas were hyperintense on T2 (derived)."),
            "intratumoral_hemorrhage": E(2.00, 0.70, "PMID 18635625",
                "derived from qualitative description: ccRCC appearance varies with hemorrhage and necrosis."),
        },
    },
    "prcc": {
        "name": "Papillary RCC", "prior_prob": 0.146,
        "prior_comment": "Prior approximated from surgical cohort PMID 39881216 (82/561 papillary RCC).",
        "signs": {
            "avid_corticomedullary_enhancement": E(0.29, 3.65, "PMID 33779302",
                "Inverse of the ccRCC estimate in PMID 33779302 (sens 78.9%, spec 77.0% for high-grade ccRCC vs papillary II).",
                "LR+ 0.230/0.789 = 0.29; LR- 0.770/0.211 = 3.65."),
            "washout_on_equilibrium_phase": E(1.20, 0.85, LOW_T2,
                "derived: papillary RCC shows lower and delayed enhancement than clear cell (PMID 16758161)."),
            "prolonged_enhancement": E(2.00, 0.60, LOW_T2,
                "derived: gradual/delayed enhancement pattern described for papillary tumors (PMID 16758161)."),
            "segmental_enhancement_inversion": E(0.30, 1.10, CCLS,
                "derived: SEI strongly favors oncocytoma over RCC in PMID 36517429; papillary assigned a weak inverse value."),
            "intratumoral_necrosis": E(1.50, 0.90, "general radiology review (derived)",
                "derived: papillary RCC may necrose or degenerate, less frequently than clear cell."),
            "central_scar": E(0.40, 1.10, CCLS,
                "derived: central scar favors oncocytoma over RCC in PMID 36517429."),
            "capsule": E(2.50, 0.60, "PMID 18635625",
                "derived from description of papillary RCC as well-encapsulated masses with low-level enhancement."),
            "non_round_shape_without_capsule": E(0.15, 2.51, AMPLL,
                "derived from the RCC comparator group in PMID 26663389."),
            "macroscopic_fat": E(0.05, 1.05, "PMID 15908544",
                "Macroscopic fat indicates classic AML (23/23 vs 1/23 non-AML); excluded here."),
            "calcification": E(2.00, 0.70, "PMID 35371954",
                "derived: calcification is reported in papillary RCC; magnitude approximated from the chromophobe comparison."),
            "opposed_phase_signal_drop": E(0.35, 1.25, "PMID 26486936",
                "derived: chemical-shift signal index -5.2% in papillary RCC vs +16.1% in AML without visible fat (P=0.02)."),
            "low_t2_signal": E(10.00, 0.10, LOW_T2,
                "PMID 16758161: 94% of papillary tumors showed homogeneous low T2 signal; all 42 clear cell RCC were hyperintense.",
                "Conservative spec 0.99 used to avoid an infinite LR: LR+ 0.94/0.01 = 94, capped to 10 for this demo."),
            "intratumoral_hemorrhage": E(3.50, 0.32, HEM,
                "PMID 29069911: hemorrhage on chemical-shift MRI for papillary RCC vs fat-poor AML, sens 75%, spec 78.6%.",
                "LR+ 0.750/0.214 = 3.50; LR- 0.250/0.786 = 0.32."),
        },
    },
    "chrc": {
        "name": "Chromophobe RCC", "prior_prob": 0.132,
        "prior_comment": "Prior approximated from surgical cohort PMID 39881216 (74/561 chromophobe RCC).",
        "signs": {
            "avid_corticomedullary_enhancement": E(1.30, 0.85, DCE,
                "derived from PMID 19244046: tumor-to-cortex enhancement index 0.6, intermediate between ccRCC (1.4) and papillary (0.2)."),
            "washout_on_equilibrium_phase": E(2.00, 0.50, DCE,
                "derived from intermediate enhancement pattern in PMID 19244046 and washout contrast in PMID 26663389."),
            "prolonged_enhancement": E(0.50, 2.00, DCE,
                "derived as the inverse of the washout estimate."),
            "segmental_enhancement_inversion": E(0.60, 1.20, "PMID 35371954",
                "derived direction: SEI differed significantly between chRCC and AML without visible fat (P=0.006)."),
            "intratumoral_necrosis": E(0.30, 1.40, "general radiology review (derived)",
                "derived: necrosis is rare in chromophobe RCC."),
            "central_scar": E(2.00, 0.70, "PMID 35371954",
                "derived direction: central scar differed between chRCC and AML without visible fat (P<0.001)."),
            "capsule": E(1.00, 1.00, "PMID 35371954",
                "derived: no significant capsule signal identified; neutral value."),
            "non_round_shape_without_capsule": E(0.15, 2.51, AMPLL,
                "derived from the RCC comparator group in PMID 26663389."),
            "macroscopic_fat": E(0.05, 1.05, "PMID 15908544",
                "Macroscopic fat indicates classic AML (23/23 vs 1/23 non-AML); excluded here."),
            "calcification": E(2.50, 0.60, "PMID 35371954",
                "derived direction: calcification distinguished chRCC from oncocytoma (P=0.035); magnitude approximated."),
            "opposed_phase_signal_drop": E(0.70, 1.10, "PMID 26486936",
                "derived: chemical-shift signal index 3.0% in chromophobe RCC vs 16.1% in AML without visible fat (P=0.1)."),
            "low_t2_signal": E(0.60, 1.30, "PMID 26486936",
                "derived: T2 signal-intensity ratio 0.94 in chRCC vs 0.64 in AML without visible fat (P=0.005)."),
            "intratumoral_hemorrhage": E(0.80, 1.10, "PMID 18635625",
                "derived: hemorrhage is not a defining feature of chromophobe RCC."),
        },
    },
    "oncocytoma": {
        "name": "Oncocytoma", "prior_prob": 0.120,
        "prior_comment": "Prior approximated from benign share of small renal masses in PMID 34097117 (12.4% oncocytoma).",
        "signs": {
            "avid_corticomedullary_enhancement": E(1.50, 0.80, CCLS,
                "derived from PMID 36517429 clear cell likelihood score distribution in oncocytoma vs ccRCC."),
            "washout_on_equilibrium_phase": E(1.20, 0.90, "PMID 11144520",
                "derived: homogeneous enhancement on CT, no strong washout description."),
            "prolonged_enhancement": E(0.90, 1.10, "PMID 11144520",
                "derived: no prolonged enhancement pattern described; near-neutral value."),
            "segmental_enhancement_inversion": E(5.99, 0.63, CCLS,
                "PMID 36517429: SEI in 41.9% oncocytoma vs 7.0% ccRCC.",
                "LR+ 0.419/0.070 = 5.99; LR- 0.581/0.930 = 0.63."),
            "intratumoral_necrosis": E(0.20, 1.60, "general radiology review (derived)",
                "derived: oncocytoma is classically homogeneous; a central scar is not necrosis."),
            "central_scar": E(4.61, 0.53, CCLS,
                "PMID 36517429: central scar in 53.5% oncocytoma vs 11.6% ccRCC.",
                "LR+ 0.535/0.116 = 4.61; LR- 0.465/0.884 = 0.53."),
            "capsule": E(2.00, 0.70, "PMID 11144520",
                "derived from described pseudocapsule and sharp margin in renal oncocytoma."),
            "non_round_shape_without_capsule": E(0.30, 2.00, "PMID 11144520",
                "derived: smooth contour and capsule argue against the non-round uncapsulated phenotype."),
            "macroscopic_fat": E(0.05, 1.05, "PMID 15908544",
                "Macroscopic fat indicates classic AML (23/23 vs 1/23 non-AML); excluded here."),
            "calcification": E(0.40, 1.20, "PMID 35371954",
                "derived direction: less calcification than chromophobe RCC (P=0.035)."),
            "opposed_phase_signal_drop": E(0.30, 1.10, CSAML,
                "derived: minimal-fat AML signal index 42% vs non-AML 5%; oncocytoma belongs to the non-AML group."),
            "low_t2_signal": E(0.30, 1.40, "PMID 11144520",
                "derived: oncocytoma described as hyperintense on T2-weighted images."),
            "intratumoral_hemorrhage": E(0.30, 1.40, "PMID 11144520",
                "derived: absence of hemorrhage and necrosis described as a differentiating feature."),
        },
    },
    "fpaml": {
        "name": "Fat-poor AML", "prior_prob": 0.187,
        "prior_comment": "Remainder after the three RCC subtype priors; AML share approximated from PMID 39881216.",
        "signs": {
            "avid_corticomedullary_enhancement": E(1.20, 0.90, AMPLL,
                "derived: minimal-fat AML showed higher attenuation in all imaging phases (PMID 26663389)."),
            "washout_on_equilibrium_phase": E(0.40, 6.54, AMPLL,
                "Inverse of prolonged enhancement, which was present in 69% of minimal-fat AML (PMID 26663389)."),
            "prolonged_enhancement": E(6.54, 0.40, AMPLL,
                "PMID 26663389: prolonged enhancement PPV 62.5%, NPV 90.8% at prevalence 29/143.",
                "Derived sens 64.1%, spec 90.2% -> LR+ 0.641/0.098 = 6.54; LR- 0.359/0.902 = 0.40."),
            "segmental_enhancement_inversion": E(0.30, 1.10, "PMID 35371954",
                "derived: SEI differed between chRCC and AML without visible fat (P=0.006)."),
            "intratumoral_necrosis": E(0.30, 1.40, "general radiology review (derived)",
                "derived: necrosis is not a reported feature of minimal-fat AML."),
            "central_scar": E(0.40, 1.10, "PMID 35371954",
                "derived: central scar differed between chRCC and AML without visible fat (P<0.001)."),
            "capsule": E(0.18, 5.50, AMPLL,
                "derived from non-round appearance without capsule in 83% of minimal-fat AML (PMID 26663389)."),
            "non_round_shape_without_capsule": E(18.80, 0.18, AMPLL,
                "PMID 26663389: non-round shape without capsule, PPV 82.8%, NPV 95.6% at prevalence 29/143.",
                "Derived sens 82.7%, spec 95.6% -> LR+ 0.827/0.044 = 18.80; LR- 0.173/0.956 = 0.18."),
            "macroscopic_fat": E(0.02, 1.10, "PMID 15908544",
                "Fat-poor AML lacks visible macroscopic fat by definition; see classic AML literature in PMID 15908544."),
            "calcification": E(0.50, 1.10, "PMID 35371954",
                "derived: calcification not a reported feature of AML without visible fat."),
            "opposed_phase_signal_drop": E(13.71, 0.04, CSAML,
                "PMID 16507752: chemical-shift signal index for minimal-fat AML vs non-AML, sens 96%, spec 93%.",
                "LR+ 0.96/0.07 = 13.71; LR- 0.04/0.93 = 0.04."),
            "low_t2_signal": E(1.59, 0.75, CHEM,
                "derived from PMID 26102422: low T2 signal in 46.2% minimal-fat AML vs 29% of non-clear-cell RCC."),
            "intratumoral_hemorrhage": E(0.29, 3.14, HEM,
                "Derived from PMID 29069911: hemorrhage in 21.4% fat-poor AML vs 75% papillary RCC.",
                "LR+ 0.214/0.750 = 0.29; LR- 0.786/0.250 = 3.14."),
        },
    },
}

MANIFEST_HEADER = """/*
 * Solid renal mass — literature-anchored sign registry (demo).
 * Canonical IDs are stable; English labels are display-only.
 * Profile likelihood ratios are derived from published sensitivity/specificity,
 * group frequencies, PPV/NPV, or mean enhancement indices. Each entry records
 * its source and derivation as JSON comments, which the loader strips.
 * SCOPE: adults with a solid renal mass on CT/MRI; simple (Bosniak I-II) cysts are
 * out of scope and are handled by the misfit residual, not a profile.
 * EXCLUDED: classic angiomyolipoma with macroscopic fat (diagnostic on CT),
 * cystic nephroma / MEST, metanephric adenoma, renal metastases,
 * collecting-duct and medullary carcinoma, hereditary syndromic tumors.
 * DESIGN NOTES:
 *   - washout_on_equilibrium_phase and prolonged_enhancement are retained as
 *     inverse counterparts so contradictory input can raise the misfit residual U.
 *   - non_round_shape_without_capsule is an acknowledged compound sign kept as one
 *     because PMID 26663389 reports the combined phenotype; splitting it would
 *     fabricate precision the source does not provide.
 *   - Priors are surgical-cohort weights and sum to 1.
 * NOT FOR CLINICAL USE.
 */
"""


def jdump(value):
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def profile_text(pid, data):
    lines = ["/**",
             f" * {data['name']} ({pid}) — imaging sign likelihood ratios.",
             " * lr_reference: comparator population of each cited study (see per-sign comments).",
             f" * Prior: {data['prior_comment']}",
             " * NOT FOR CLINICAL USE.",
             " */",
             "{",
             f'  "schema_version": {SCHEMA_VERSION},',
             f'  "id": {jdump(pid)},',
             f'  "name": {jdump(data["name"])},',
             f'  "prior_prob": {data["prior_prob"]},',
             f'  "lr_reference": "Comparator cohorts of the cited studies; not a single common reference.",',
             '  "signs": {']
    items = list(data["signs"].items())
    for idx, (sid, e) in enumerate(items):
        lines.append(f"    // {sid} — {SIGNS_DEF[sid]}")
        for c in e["comments"]:
            lines.append("    // " + c)
        comma = "," if idx < len(items) - 1 else ""
        obj = {
            "lr_pos": e["lr_pos"],
            "lr_neg": e["lr_neg"],
            "source": e["source"],
            "definition": SIGNS_DEF[sid],
        }
        lines.append(f"    {jdump(sid)}: {jdump(obj)}{comma}")
    lines += ["  }", "}", ""]
    return "\n".join(lines)


out = Path(__file__).with_name("demo_profiles.zip")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    manifest_text = MANIFEST_HEADER + json.dumps({
        "schema_version": SCHEMA_VERSION,
        "title": "Solid renal mass — literature-anchored sign registry",
        "notes": "Synthetic packaging of published imaging performance data; not a validated model.",
        "signs": [
            {"id": sid, "label": label, "category": cat, "definition": definition, "order": order}
            for sid, label, cat, definition, order in SIGNS
        ],
    }, indent=2, ensure_ascii=False) + "\n"
    z.writestr("_manifest.json", manifest_text)
    for pid, data in PROFILES.items():
        z.writestr(f"{pid}.json", profile_text(pid, data))

print(f"Wrote {out}: {len(SIGNS)} signs, {len(PROFILES)} literature-anchored profiles.")
