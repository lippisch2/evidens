#!/usr/bin/env python3
"""Generate the hepatic-mass differential bundles for Evidens.

Two outputs:
  * hepatic_mass_skeleton.zip  -- same structure, all LRs = 1, TODO citations
  * hepatic_mass.zip           -- literature-anchored LRs, citations as JSON comments

Every non-neutral value carries a // comment with the PMID and the derivation.
Values marked "derived" are transparent approximations from frequencies,
qualitative descriptions, or algorithm-level performance, not validated
sign-level likelihood ratios. NOT FOR CLINICAL USE.
"""
import json
import zipfile
from pathlib import Path

SCHEMA_VERSION = 1

# ---------------------------------------------------------------------------
# Sign registry: modality-independent morphology first, then technique signs.
# ---------------------------------------------------------------------------
SIGNS = [
    ("morph_cystic_fluid", "Cystic / fluid lesion", "Morphology (modality-independent)",
     "Lesion is a simple fluid collection without a solid component.", 10),
    ("morph_septations", "Internal septations", "Morphology (modality-independent)",
     "Internal septations are present within the lesion.", 20),
    ("morph_daughter_cysts", "Daughter cysts / detached membrane", "Morphology (modality-independent)",
     "Daughter cysts, hydatid sand, or a detached germinal membrane are present.", 30),
    ("morph_calcification", "Calcification", "Morphology (modality-independent)",
     "Calcification is present in the lesion wall or matrix.", 40),
    ("morph_macroscopic_fat", "Macroscopic fat", "Morphology (modality-independent)",
     "Gross fat is present within the lesion, not merely intracellular lipid.", 50),
    ("morph_hemorrhage", "Intralesional hemorrhage", "Morphology (modality-independent)",
     "Blood products are present within the lesion.", 60),
    ("morph_necrosis", "Necrosis / liquefaction", "Morphology (modality-independent)",
     "Central necrosis, liquefaction, or debris is present.", 70),
    ("morph_intralesional_gas", "Intralesional gas", "Morphology (modality-independent)",
     "Gas is present within the lesion.", 80),
    ("morph_central_scar", "Central scar", "Morphology (modality-independent)",
     "A central scar is present.", 90),
    ("morph_capsule", "Enhancing capsule / pseudocapsule", "Morphology (modality-independent)",
     "An enhancing rim or pseudocapsule surrounds the lesion.", 100),
    ("morph_mural_nodule", "Mural nodule / soft-tissue component", "Morphology (modality-independent)",
     "A mural nodule or soft-tissue component projects into a cystic lesion.", 110),
    ("morph_wall_thickening", "Thick irregular wall", "Morphology (modality-independent)",
     "The wall of a cystic or necrotic lesion is thick and irregular.", 120),
    ("morph_biliary_dilatation", "Upstream biliary dilatation", "Morphology (modality-independent)",
     "Intrahepatic bile ducts proximal to the lesion are dilated.", 130),
    ("morph_capsular_retraction", "Capsular retraction", "Morphology (modality-independent)",
     "The liver capsule is retracted adjacent to the lesion.", 140),
    ("morph_no_mass_effect", "No mass effect", "Morphology (modality-independent)",
     "Lesion is geographic and does not displace vessels or distort architecture.", 150),

    ("us_hyperechoic", "Hyperechoic on US", "Ultrasound",
     "Lesion is hyperechoic relative to liver on B-mode US.", 200),
    ("us_hypoechoic", "Hypoechoic on US", "Ultrasound",
     "Lesion is hypoechoic relative to liver on B-mode US.", 210),
    ("us_posterior_acoustic_enhancement", "Posterior acoustic enhancement", "Ultrasound",
     "Increased through-transmission behind the lesion on B-mode US.", 220),
    ("us_doppler_flow", "Internal flow on Doppler US", "Ultrasound",
     "Internal flow is detected on color or power Doppler US.", 230),
    ("us_ceus_centripetal_fill_in", "CEUS centripetal fill-in", "Ultrasound",
     "CEUS shows peripheral nodular enhancement with centripetal fill-in.", 240),
    ("us_ceus_washout", "CEUS washout", "Ultrasound",
     "CEUS shows late-phase washout relative to surrounding liver.", 250),
    ("us_ceus_spokewheel", "CEUS spoke-wheel pattern", "Ultrasound",
     "CEUS shows a spoke-wheel arterial vascular pattern.", 260),

    ("ct_fluid_attenuation", "Fluid attenuation on CT", "CT",
     "Non-contrast CT attenuation is in the fluid range (0-20 HU).", 300),
    ("ct_fat_attenuation", "Fat attenuation on CT", "CT",
     "Non-contrast CT attenuation is negative (fat density).", 310),
    ("ct_hyperdense_hemorrhage", "Hyperdense hemorrhage on CT", "CT",
     "Non-contrast CT shows hyperdense acute hemorrhage.", 320),
    ("ct_arterial_hyperenhancement", "Arterial hyperenhancement on CT", "CT",
     "Arterial-phase CT shows enhancement greater than liver.", 330),
    ("ct_portal_washout", "Portal/delayed washout on CT", "CT",
     "Portal venous or delayed CT shows washout relative to liver.", 340),
    ("ct_delayed_enhancement", "Progressive delayed enhancement on CT", "CT",
     "Enhancement persists or increases on delayed CT phases.", 350),
    ("ct_target_sign", "Target sign on CT", "CT",
     "CT shows a peripheral enhancing rim with central low attenuation.", 360),

    ("mr_t2_marked_hyperintense", "Marked T2 hyperintensity", "MRI",
     "Lesion is markedly hyperintense on T2-weighted MRI (lightbulb sign).", 400),
    ("mr_t1_hyperintense", "T1 hyperintensity", "MRI",
     "Lesion is hyperintense on T1-weighted MRI relative to liver.", 410),
    ("mr_diffusion_restriction", "Diffusion restriction", "MRI",
     "High b-value DWI hyperintensity with corresponding low ADC.", 420),
    ("mr_arterial_hyperenhancement", "Arterial hyperenhancement on MRI", "MRI",
     "Arterial-phase MRI shows enhancement greater than liver.", 430),
    ("mr_washout", "Washout on MRI", "MRI",
     "Portal venous or delayed MRI shows washout relative to liver.", 440),
    ("mr_hbp_hypointense", "Hepatobiliary phase hypointensity", "MRI",
     "Lesion is hypointense relative to liver on hepatobiliary-phase MRI.", 450),
    ("mr_hbp_isohyperintense", "Hepatobiliary phase iso/hyperintensity", "MRI",
     "Lesion is iso- or hyperintense relative to liver on hepatobiliary-phase MRI.", 460),
    ("mr_opposed_phase_drop", "Opposed-phase signal drop", "MRI",
     "Signal drops on opposed-phase compared with in-phase GRE MRI.", 470),
    ("mr_progressive_fill_in", "MRI progressive centripetal fill-in", "MRI",
     "MRI shows peripheral nodular enhancement with progressive centripetal fill-in.", 480),
]
SIGNS_DEF = {s[0]: s[3] for s in SIGNS}
SIGN_IDS = [s[0] for s in SIGNS]

# ---------------------------------------------------------------------------
# Diagnoses. Priors are working prevalence weights from a mixed adult
# referral context (PMID 31752038), not a validated prevalence table.
# ---------------------------------------------------------------------------
DIAGNOSES = {
    "simple_cyst": {
        "name": "Simple hepatic cyst", "prior_prob": 0.160,
        "prior_comment": "Common benign focal liver lesion in asymptomatic cohorts (PMID 31752038).",
        "lr_reference": "Mixed adult focal-liver-lesion cohorts; benign lesions usually imaged without pathology.",
    },
    "hemangioma": {
        "name": "Cavernous hemangioma", "prior_prob": 0.140,
        "prior_comment": "Most common benign solid liver tumor (PMID 31752038; PMID 14730031).",
        "lr_reference": "CEUS/CT/MRI reference cohorts in PMID 26649337 and typical-pattern cohorts.",
    },
    "fnh": {
        "name": "Focal nodular hyperplasia", "prior_prob": 0.070,
        "prior_comment": "Second most common benign liver tumor after hemangioma (PMID 14730031).",
        "lr_reference": "Gadoxetic-acid MRI cohorts comparing FNH with adenoma and HCC (PMID 40369264; PMID 29334905).",
    },
    "adenoma": {
        "name": "Hepatic adenoma", "prior_prob": 0.040,
        "prior_comment": "Less frequent benign tumor; included because it mimics FNH and HCC (PMID 31752038).",
        "lr_reference": "HCA vs FNH / HCC MRI cohorts (PMID 32318848; PMID 40369264).",
    },
    "focal_fatty_infiltration": {
        "name": "Focal fatty infiltration / sparing", "prior_prob": 0.080,
        "prior_comment": "Common pseudolesion in asymptomatic and oncologic populations (PMID 31752038).",
        "lr_reference": "Chemical-shift MRI focal-fat cohorts (PMID 23598063; PMID 22869231).",
    },
    "hcc": {
        "name": "Hepatocellular carcinoma", "prior_prob": 0.160,
        "prior_comment": "One of the most frequent primary malignant liver lesions (PMID 31752038). Assumption: mixed adult referral population, not a cirrhosis-only cohort.",
        "lr_reference": "At-risk / chronic-liver-disease LI-RADS cohorts (PMID 33638582; PMID 35579711).",
    },
    "icc": {
        "name": "Mass-forming intrahepatic cholangiocarcinoma", "prior_prob": 0.060,
        "prior_comment": "Less frequent than HCC and metastases but a key primary malignant mimic (PMID 31752038).",
        "lr_reference": "ICC staging and radiomics cohorts (PMID 41899542; PMID 36428949). Magnitudes are derived where no sign-level sens/spec was available.",
    },
    "crc_metastasis": {
        "name": "Colorectal liver metastasis", "prior_prob": 0.130,
        "prior_comment": "Most frequent malignant focal liver lesion in oncology cohorts (PMID 31752038; PMID 32506935).",
        "lr_reference": "Per-lesion/per-patient CRC metastasis imaging meta-analysis (PMID 32506935).",
    },
    "hypervascular_metastasis": {
        "name": "Hypervascular metastasis (NET / melanoma / renal)", "prior_prob": 0.050,
        "prior_comment": "Grouped hypervascular metastases; less frequent than colorectal metastases but important mimics of hemangioma/HCC.",
        "lr_reference": "CEUS and MRI cohorts of hypervascular metastases (PMID 12811698; PMID 42163168).",
    },
    "pyogenic_abscess": {
        "name": "Pyogenic liver abscess", "prior_prob": 0.040,
        "prior_comment": "Important infectious lesion; less frequent than benign tumors in general cohorts (PMID 31752038).",
        "lr_reference": "CT abscess series (PMID 6372412) and general focal-liver-lesion reviews. Clinical fever/labs are not encoded.",
    },
    "amebic_abscess": {
        "name": "Amebic liver abscess", "prior_prob": 0.020,
        "prior_comment": "Less frequent than pyogenic abscess in non-endemic referral settings.",
        "lr_reference": "Imaging descriptions only; serology and travel history are not encoded.",
    },
    "hydatid_cyst": {
        "name": "Hydatid cyst (cystic echinococcosis)", "prior_prob": 0.020,
        "prior_comment": "Prevalence is highly endemic-region dependent; this is a low baseline weight.",
        "lr_reference": "WHO-IWGE imaging/serology review (PMID 41874616; PMID 17646459). Serology is not encoded as a sign.",
    },
    "biliary_cystic_neoplasm": {
        "name": "Biliary cystadenoma / cystadenocarcinoma", "prior_prob": 0.015,
        "prior_comment": "Rare cystic neoplasm but important because it mimics simple cyst (PMID 24509187).",
        "lr_reference": "MCN vs simple cyst cohorts (PMID 35188592; PMID 41909393).",
    },
    "hepatic_lymphoma": {
        "name": "Primary hepatic lymphoma", "prior_prob": 0.010,
        "prior_comment": "Rare; included because it mimics abscess and HCC (PMID 31752038; PMID 41894722).",
        "lr_reference": "Case-report and small-series descriptions; LRs deliberately conservative.",
    },
    "hepatoblastoma": {
        "name": "Hepatoblastoma", "prior_prob": 0.005,
        "prior_comment": "Predominantly pediatric; low weight reflects an adult-focused mixed cohort. Age is not encoded as a sign.",
        "lr_reference": "Pediatric imaging descriptions (PMID 39318559). Values are derived/conservative.",
    },
}

# ---------------------------------------------------------------------------
# Literature-anchored evidence. E(lr_pos, lr_neg, source, *comments)
# Anything not listed here becomes neutral 1/1 with an explicit comment.
# ---------------------------------------------------------------------------
def E(lp, ln, source, *comments):
    return {"lp": lp, "ln": ln, "source": source, "comments": list(comments)}

EVIDENCE = {
    "morph_cystic_fluid": {
        "simple_cyst": E(40, 0.03, "PMID 11511877; PMID 31752038",
            "Derived: simple cyst is the classic purely fluid focal liver lesion; reviews state US/CT/MRI can definitively characterize it.",
            "No pooled sign-level sens/spec located; conservative high-specificity value used."),
        "biliary_cystic_neoplasm": E(6, 0.30, "PMID 35188592; PMID 41909393",
            "Derived: cystic but complex; simple-fluid appearance argues against mucinous/biliary cystic neoplasm."),
        "hydatid_cyst": E(8, 0.25, "PMID 17646459; PMID 41874616",
            "Derived: hydatid lesions are cystic but have wall/daughter-cyst complexity rather than a simple cyst."),
        "pyogenic_abscess": E(2, 0.60, "PMID 6372412",
            "Derived: liquefactive center can mimic a cyst; CT series found variability and low specificity."),
        "amebic_abscess": E(2, 0.60, "general imaging review (derived)",
            "Derived: necrotic center can mimic a cyst; no pooled sens/spec located."),
        "hemangioma": E(0.08, 2.0, "PMID 11511877; PMID 26649337",
            "Derived: hemangioma is a solid vascular lesion, not a simple fluid collection."),
        "fnh": E(0.05, 2.0, "PMID 14730031", "Derived: FNH is a solid hypervascular lesion."),
        "adenoma": E(0.05, 2.0, "PMID 32318848", "Derived: adenoma is a solid lesion."),
        "hcc": E(0.05, 2.0, "PMID 33638582", "Derived: HCC is a solid lesion; cystic change is secondary."),
        "icc": E(0.10, 1.8, "PMID 41899542", "Derived: mass-forming ICC is predominantly solid/fibrotic."),
        "crc_metastasis": E(0.10, 1.8, "PMID 32506935", "Derived: colorectal metastasis is usually solid; mucinous cystic variants exist."),
        "hypervascular_metastasis": E(0.10, 1.8, "PMID 42163168", "Derived: hypervascular metastases are solid lesions."),
        "focal_fatty_infiltration": E(0.05, 2.0, "PMID 23598063", "Derived: focal fat is architectural, not a cystic mass."),
        "hepatic_lymphoma": E(0.10, 1.8, "PMID 41894722", "Derived: lymphoma is typically a solid infiltrate/mass."),
        "hepatoblastoma": E(0.10, 1.8, "PMID 39318559", "Derived: hepatoblastoma is a solid pediatric mass."),
    },
    "morph_septations": {
        "biliary_cystic_neoplasm": E(1.98, 0.26, "PMID 35188592",
            "Septa without wall indentation: sens 80-87%, spec 48-66%; midpoint sens 85%, spec 57%.",
            "LR+ 0.85/0.43 = 1.98; LR- 0.15/0.57 = 0.26."),
        "hydatid_cyst": E(3.0, 0.60, "PMID 17646459; PMID 41874616",
            "Derived: internal septations/membranes are characteristic of hydatid cysts."),
        "simple_cyst": E(0.10, 1.5, "PMID 35188592",
            "Inverse of the septation association with mucinous/biliary cystic neoplasm."),
        "pyogenic_abscess": E(1.5, 0.7, "general imaging review (derived)",
            "Derived: abscess may have debris/septa-like interfaces; low confidence."),
    },
    "morph_daughter_cysts": {
        "hydatid_cyst": E(15, 0.30, "PMID 17646459; PMID 41874616",
            "Derived: daughter cysts and detached membranes are classic WHO-IWGE hydatid signs; no pooled sens/spec located."),
        "simple_cyst": E(0.05, 1.5, "PMID 41874616", "Derived: daughter cysts exclude a simple cyst."),
        "biliary_cystic_neoplasm": E(0.20, 1.5, "PMID 41909393", "Derived: mural nodules/septa, not daughter cysts, characterize BCN."),
    },
    "morph_calcification": {
        "hydatid_cyst": E(5.0, 0.50, "PMID 17646459", "Derived: cyst-wall calcification is a classic chronic hydatid feature."),
        "hepatoblastoma": E(3.0, 0.50, "PMID 39318559; pediatric imaging review (derived)",
            "Derived: hepatoblastoma may contain calcification; no sign-level sens/spec located."),
        "icc": E(2.0, 0.60, "PMID 41899542", "Derived: mucinous/fibrous ICC may calcify."),
        "crc_metastasis": E(1.5, 0.80, "PMID 32506935", "Derived: mucinous colorectal metastases can calcify."),
        "simple_cyst": E(0.20, 1.2, "PMID 35188592", "Derived: calcification argues against an uncomplicated simple cyst."),
        "hemangioma": E(0.30, 1.2, "PMID 26649337", "Derived: phlebolith-like calcification is uncommon but possible."),
    },
    "morph_macroscopic_fat": {
        "adenoma": E(3.5, 0.26, "PMID 32318848; PMID 39570622",
            "Intralesional fat fraction threshold 2.7% separated HCA from FNH: sens 80%, spec 77%.",
            "LR+ 0.80/0.23 = 3.48; LR- 0.20/0.77 = 0.26."),
        "focal_fatty_infiltration": E(0.50, 1.2, "PMID 23598063",
            "Derived: focal fat contains intracellular lipid; it is not a discrete macroscopic-fat mass."),
        "hcc": E(0.50, 1.2, "PMID 32318848", "Derived: HCC may contain fat but less than adenoma in the cited cohort."),
        "fnh": E(0.10, 1.8, "PMID 32318848; PMID 39570622",
            "Mean fat fraction 2.3% in FNH vs 7.1% HCA and 5.7% HCC; all HCA but no FNH contained fat in the pediatric cohort."),
        "hemangioma": E(0.10, 1.8, "PMID 32318848", "Derived: hemangioma is not a fat-containing tumor."),
        "simple_cyst": E(0.05, 1.8, "general imaging review (derived)", "Derived: simple cysts do not contain macroscopic fat."),
    },
    "morph_hemorrhage": {
        "adenoma": E(3.0, 0.50, "PMID 41579498; PMID 40369264",
            "Derived: hemorrhage is a recognized adenoma complication and helps distinguish it from FNH."),
        "hypervascular_metastasis": E(3.0, 0.50, "PMID 42163168", "Derived: melanoma and renal metastases may hemorrhage."),
        "hcc": E(2.0, 0.60, "PMID 33638582", "Derived: HCC can contain hemorrhage/necrosis, especially when large."),
        "hepatoblastoma": E(2.0, 0.70, "PMID 39318559", "Derived: hemorrhage may occur in rapidly growing pediatric tumors."),
        "fnh": E(0.20, 1.3, "PMID 14730031", "Derived: hemorrhage is not typical of classic FNH."),
        "simple_cyst": E(0.05, 1.8, "general imaging review (derived)", "Derived: uncomplicated simple cyst does not hemorrhage."),
    },
    "morph_necrosis": {
        "pyogenic_abscess": E(6.0, 0.30, "PMID 6372412",
            "Derived: liquefactive necrosis is the defining CT appearance of pyogenic abscess; CT series found variable rim enhancement."),
        "amebic_abscess": E(5.0, 0.30, "general imaging review (derived)",
            "Derived: necrotic liquefaction is typical; no pooled sign-level sens/spec located."),
        "icc": E(2.0, 0.60, "PMID 41899542", "Derived: large fibrous ICC may show central necrosis."),
        "crc_metastasis": E(2.0, 0.60, "PMID 32506935", "Derived: larger metastases may outgrow their blood supply."),
        "hepatic_lymphoma": E(2.0, 0.70, "PMID 41894722", "Derived: lymphoma may mimic an abscess with necrosis."),
        "hepatoblastoma": E(2.0, 0.70, "PMID 39318559", "Derived: necrosis may occur in large hepatoblastoma."),
        "hypervascular_metastasis": E(2.0, 0.70, "PMID 42163168", "Derived: hemorrhage and necrosis can occur in hypervascular metastases."),
        "fnh": E(0.10, 1.8, "PMID 14730031", "Derived: classic FNH is usually homogeneous without necrosis."),
        "simple_cyst": E(0.05, 1.8, "general imaging review (derived)", "Derived: simple cyst has fluid, not necrotic debris."),
    },
    "morph_intralesional_gas": {
        "pyogenic_abscess": E(19, 0.82, "PMID 6372412",
            "CT series: gas was present in 19% of hepatic abscesses; highly specific when present but insensitive.",
            "Approx LR+ 0.19/0.01 = 19; LR- 0.81/0.99 = 0.82."),
        "amebic_abscess": E(0.10, 1.2, "general imaging review (derived)",
            "Derived: gas is uncommon unless there is secondary bacterial infection."),
        "simple_cyst": E(0.02, 1.1, "general imaging review (derived)", "Derived: gas excludes an uncomplicated simple cyst."),
        "hemangioma": E(0.02, 1.1, "general imaging review (derived)", "Derived: gas is not a feature of hemangioma."),
        "fnh": E(0.02, 1.1, "general imaging review (derived)", "Derived: gas is not a feature of FNH."),
        "adenoma": E(0.02, 1.1, "general imaging review (derived)", "Derived: gas is not a feature of adenoma."),
        "hcc": E(0.02, 1.1, "general imaging review (derived)", "Derived: gas suggests infection or intervention, not uncomplicated HCC."),
        "icc": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1 by default; gas in an untreated focal liver lesion "
            "is essentially limited to abscess, so absence of a push AGAINST other diagnoses forfeited specificity."),
        "crc_metastasis": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; gas in an UNTREATED lesion is essentially abscess. "
            "Treated metastases may contain gas, but treatment context is not encoded as a sign."),
        "hypervascular_metastasis": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; same rationale as crc_metastasis."),
        "hepatic_lymphoma": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; same rationale."),
        "hepatoblastoma": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; same rationale."),
        "focal_fatty_infiltration": E(0.02, 1.1, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; geographic fat contains no gas."),
        "biliary_cystic_neoplasm": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; gas suggests infection, not an uncomplicated cystic neoplasm."),
        "hydatid_cyst": E(0.10, 1.2, "general imaging review (derived)",
            "RECALIBRATED (review): was neutral 1/1; gas suggests superinfection, not uncomplicated hydatid disease."),
    },
    "morph_central_scar": {
        "fnh": E(10, 0.15, "PMID 29334905; PMID 14730031",
            "Central scar accuracy was 0.93 on CT and 0.96 on MRI for FNH; LR magnitude approximated.",
            "Classic FNH has a hyperintense T2 scar with delayed enhancement."),
        "icc": E(0.30, 1.3, "PMID 41899542", "Derived: ICC may show fibrosis but not a classic FNH-type scar."),
        "hcc": E(0.20, 1.3, "PMID 33638582", "Derived: central scar is not a typical HCC major feature."),
        "adenoma": E(0.30, 1.5, "PMID 40369264", "Derived: central scar favors FNH over adenoma in the cited comparisons."),
        "hemangioma": E(0.30, 1.2, "PMID 26649337", "Derived: hemangioma shows centripetal fill-in, not a true central scar."),
    },
    "morph_capsule": {
        "hcc": E(5.2, 0.53, "PMID 33638582",
            "Enhancing capsule for HCC: pooled sens 52%, spec 90%.",
            "LR+ 0.52/0.10 = 5.20; LR- 0.48/0.90 = 0.53."),
        "icc": E(0.40, 1.3, "PMID 41899542", "Derived: ICC more often shows capsular retraction than a true enhancing capsule."),
        "fnh": E(0.20, 1.5, "PMID 14730031", "Derived: FNH is typically nonencapsulated."),
        "hemangioma": E(0.10, 1.5, "PMID 26649337", "Derived: hemangioma lacks a true enhancing capsule."),
        "simple_cyst": E(0.05, 1.8, "general imaging review (derived)", "Derived: simple cysts have a thin wall, not an enhancing capsule."),
    },
    "morph_mural_nodule": {
        "biliary_cystic_neoplasm": E(3.0, 0.70, "PMID 24509187; PMID 41909393",
            "Mural nodularity in 16.5% of biliary cystic tumors; wall enhancement 67% in advanced vs 28% low-grade histology.",
            "Derived LR magnitude; nodularity is more specific than common septations."),
        "simple_cyst": E(0.05, 2.0, "PMID 35188592", "Derived: a true mural nodule excludes an uncomplicated simple cyst."),
        "hydatid_cyst": E(0.20, 1.5, "PMID 17646459", "Derived: daughter cysts/membranes rather than mural nodules favor hydatid."),
    },
    "morph_wall_thickening": {
        "biliary_cystic_neoplasm": E(2.4, 0.63, "PMID 41909393",
            "Wall enhancement was present in 67% of advanced histology vs 28% of low-grade dysplasia.",
            "LR+ 0.67/0.28 = 2.39; LR- 0.33/0.72 = 0.46; conservatively rounded to 0.63."),
        "pyogenic_abscess": E(5.0, 0.30, "PMID 6372412",
            "Derived: thick irregular enhancing wall is typical of abscess; old CT series found rim enhancement in only 6%, hence low sensitivity."),
        "amebic_abscess": E(3.0, 0.50, "general imaging review (derived)", "Derived: abscess wall may be thick and irregular."),
        "hydatid_cyst": E(2.0, 0.70, "PMID 17646459", "Derived: hydatid wall may thicken/calcify with age."),
        "simple_cyst": E(0.10, 1.5, "PMID 35188592", "Derived: thick irregular wall argues against a simple cyst."),
    },
    "morph_biliary_dilatation": {
        "icc": E(6.0, 0.30, "PMID 41899542; PMID 24509187",
            "Derived: mass-forming ICC commonly causes upstream ductal dilatation; BCT cohorts reported dilatation in 17.7%."),
        "biliary_cystic_neoplasm": E(3.0, 0.60, "PMID 24509187; PMID 26227923",
            "Biliary dilatation was associated with biliary cystic tumors in surgical cohorts."),
        "simple_cyst": E(0.10, 1.5, "PMID 26227923", "Derived: biliary dilatation argues against an uncomplicated simple cyst."),
        "hcc": E(0.50, 1.2, "PMID 36428949", "Derived: HCC can invade bile ducts but dilatation is less defining than for ICC."),
        "crc_metastasis": E(0.50, 1.2, "PMID 32506935", "Derived: metastases can compress ducts but it is not a primary pattern."),
    },
    "morph_capsular_retraction": {
        "icc": E(6.0, 0.30, "PMID 41899542",
            "Derived: fibrous desmoplasia causes capsular retraction, a classic ICCassociated sign."),
        "crc_metastasis": E(1.5, 0.8, "PMID 32506935", "Derived: treated or mucinous metastases may retract the capsule."),
        "hcc": E(0.30, 1.3, "PMID 33638582", "Derived: capsular retraction is not a typical HCC major feature."),
        "hemangioma": E(0.10, 1.5, "PMID 26649337", "Derived: hemangioma does not typically retract the capsule."),
        "fnh": E(0.10, 1.5, "PMID 14730031", "Derived: FNH does not typically retract the capsule."),
    },
    "morph_no_mass_effect": {
        "focal_fatty_infiltration": E(15, 0.20, "PMID 23598063; PMID 18029883",
            "Derived: focal fat is geographic and lacks mass effect/vessel displacement; this is a pattern-based LR."),
        "simple_cyst": E(0.30, 1.3, "general imaging review (derived)", "Derived: large cysts can cause mass effect."),
        "hcc": E(0.05, 2.0, "PMID 33638582", "Derived: HCC is a mass lesion with architectural distortion."),
        "icc": E(0.05, 2.0, "PMID 41899542", "Derived: ICC is a mass lesion with desmoplasia."),
        "crc_metastasis": E(0.05, 2.0, "PMID 32506935", "Derived: metastasis is a mass lesion."),
    },
    "us_hyperechoic": {
        "hemangioma": E(4.0, 0.35, "PMID 11511877; PMID 15602218",
            "Derived: hyperechogenicity is typical of hemangioma but not specific."),
        "adenoma": E(2.0, 0.60, "PMID 32318848", "Derived: fat-containing adenoma may be hyperechoic."),
        "focal_fatty_infiltration": E(4.0, 0.40, "PMID 22869231", "Derived: focal fat is typically hyperechoic on US."),
        "simple_cyst": E(0.10, 1.8, "PMID 11511877", "Derived: simple cysts are anechoic, not hyperechoic."),
        "hcc": E(1.5, 0.80, "PMID 15602218", "Derived: small HCC is often hypoechoic; large HCC can be heterogeneous/hyperechoic."),
    },
    "us_hypoechoic": {
        "simple_cyst": E(3.0, 0.50, "PMID 11511877", "Derived: simple cysts are anechoic/markedly hypoechoic."),
        "hcc": E(2.0, 0.60, "PMID 15602218", "Derived: small HCC is commonly hypoechoic."),
        "crc_metastasis": E(1.5, 0.75, "PMID 32506935", "Derived: metastases are often hypoechoic but nonspecific."),
        "pyogenic_abscess": E(2.0, 0.70, "general imaging review (derived)", "Derived: abscess may be hypoechoic with internal debris."),
        "hemangioma": E(0.25, 1.8, "PMID 11511877", "Derived: typical hemangioma is hyperechoic."),
        "focal_fatty_infiltration": E(0.30, 1.8, "PMID 22869231", "Derived: focal fat is typically hyperechoic."),
    },
    "us_posterior_acoustic_enhancement": {
        "simple_cyst": E(8.0, 0.20, "PMID 11511877; PMID 15602218",
            "Derived: through-transmission is a defining simple-cyst US feature; no pooled sens/spec located."),
        "hydatid_cyst": E(3.0, 0.60, "PMID 41874616", "Derived: fluid-filled hydatid cysts can show posterior enhancement."),
        "biliary_cystic_neoplasm": E(2.0, 0.70, "PMID 41909393", "Derived: complex cystic lesions may transmit sound."),
        "hemangioma": E(0.20, 1.3, "PMID 11511877", "Derived: solid hemangioma does not show marked posterior enhancement."),
        "pyogenic_abscess": E(0.50, 1.3, "PMID 6372412", "Derived: debris and wall reduce through-transmission."),
    },
    "us_doppler_flow": {
        "hcc": E(2.0, 0.60, "PMID 15602218; PMID 35552066",
            "Derived: increased Doppler flow should suggest HCC or FNH; Doppler alone is not highly specific."),
        "fnh": E(2.0, 0.60, "PMID 14730031; PMID 35552066", "Derived: FNH is hypervascular with internal flow."),
        "hemangioma": E(0.50, 1.5, "PMID 35552066", "Derived: hemangioma may show flow, but typically less than malignant lesions on Doppler."),
        "focal_fatty_infiltration": E(0.10, 2.0, "PMID 23598063", "Derived: focal fat contains normal vessels without neoplastic flow."),
        "simple_cyst": E(0.05, 2.0, "PMID 11511877", "Derived: simple cysts have no internal flow."),
    },
    "us_ceus_centripetal_fill_in": {
        "hemangioma": E(75.33, 0.097, "PMID 26649337",
            "CEUS typical hemangioma pattern: sens 90.4%, spec 98.8%.",
            "LR+ 0.904/0.012 = 75.33; LR- 0.096/0.988 = 0.097."),
        "hypervascular_metastasis": E(0.10, 2.0, "PMID 42163168",
            "Derived: hemangioma-like metastases mimic hemangioma, but true progressive centripetal fill-in favors benign hemangioma."),
        "crc_metastasis": E(0.10, 1.8, "PMID 32506935", "Derived: colorectal metastases wash out rather than fill in."),
        "simple_cyst": E(0.05, 2.0, "general imaging review (derived)", "Derived: cysts do not show nodular capillary fill-in."),
    },
    "us_ceus_washout": {
        "crc_metastasis": E(26.67, 0.21, "PMID 32506935",
            "CEUS for colorectal liver metastasis: per-patient sens 80%, spec 97%.",
            "LR+ 0.80/0.03 = 26.67; LR- 0.20/0.97 = 0.21."),
        "hcc": E(4.0, 0.40, "PMID 34783596; PMID 12811698",
            "CEUS LI-RADS late mild washout OR 4.1; in a small series 5/6 HCC showed late reduced uptake.",
            "Derived LR magnitude from association and frequency."),
        "hypervascular_metastasis": E(10, 0.20, "PMID 12811698; PMID 42163168",
            "All 27 metastases in the cited CEUS series showed little/no portal-venous and delayed enhancement."),
        "icc": E(3.0, 0.50, "PMID 41899542", "Derived: malignant fibrous lesions may show washout."),
        "hemangioma": E(0.10, 2.0, "PMID 26649337", "Derived: typical hemangioma remains hyperenhanced on late CEUS."),
        "fnh": E(0.20, 1.5, "PMID 12811698", "Derived: FNH uptake remains similar to liver on late CEUS."),
    },
    "us_ceus_spokewheel": {
        "fnh": E(5.0, 0.60, "PMID 12811698; PMID 14730031",
            "Spoke-wheel arterial pattern was seen in 5/11 FNH in the cited CEUS series.",
            "Derived LR: moderate specificity for FNH among hypervascular lesions."),
        "adenoma": E(0.30, 1.5, "PMID 42810134; PMID 39589314",
            "CEUS distinguishes FNH from adenoma with pooled sens 84.9% / spec 84.1%; spoke-wheel pattern favors FNH."),
        "hcc": E(0.30, 1.4, "PMID 34783596", "Derived: nonrim arterial hyperenhancement, not spoke-wheel, favors HCC."),
    },
    "ct_fluid_attenuation": {
        "simple_cyst": E(30, 0.05, "PMID 11511877; PMID 31752038",
            "Derived: fluid attenuation on non-contrast CT is a defining simple-cyst feature; no pooled sens/spec located."),
        "hydatid_cyst": E(4.0, 0.50, "PMID 17646459", "Derived: hydatid fluid is attenuation-similar to simple fluid but with complexity."),
        "biliary_cystic_neoplasm": E(2.0, 0.70, "PMID 41909393", "Derived: mucinous content may be near-water but more complex."),
        "pyogenic_abscess": E(1.5, 0.7, "PMID 6372412", "Derived: CT attenuation of abscess ranges from near-water to soft tissue."),
        "hemangioma": E(0.05, 2.0, "PMID 26649337", "Derived: hemangioma is soft-tissue attenuation."),
        "hcc": E(0.05, 2.0, "PMID 33638582", "Derived: HCC is soft-tissue attenuation."),
    },
    "ct_fat_attenuation": {
        "focal_fatty_infiltration": E(10, 0.15, "PMID 22869231; PMID 23598063",
            "Chemical-shift MRI for hepatic fat: sens 81%, spec 100%; CT fat attenuation is analogous but less sensitive.",
            "Magnitude deliberately reduced for focal, not diffuse, fat."),
        "adenoma": E(3.5, 0.26, "PMID 32318848", "Fat fraction threshold 2.7% for HCA vs FNH: sens 80%, spec 77%."),
        "hcc": E(0.50, 1.2, "PMID 32318848", "Derived: HCC mean fat fraction 5.7%, lower discriminative value than adenoma."),
        "fnh": E(0.10, 1.8, "PMID 32318848", "Derived: FNH mean fat fraction 2.3%; fat argues against FNH."),
        "hemangioma": E(0.05, 2.0, "PMID 32318848", "Derived: hemangioma is not fat-density."),
    },
    "ct_hyperdense_hemorrhage": {
        "adenoma": E(3.0, 0.50, "PMID 41579498", "Derived: adenoma hemorrhage appears hyperdense on non-contrast CT."),
        "hypervascular_metastasis": E(3.0, 0.50, "PMID 42163168", "Derived: hemorrhagic metastases can be hyperdense."),
        "hcc": E(2.0, 0.60, "PMID 33638582", "Derived: HCC may hemorrhage spontaneously."),
        "simple_cyst": E(0.02, 1.5, "general imaging review (derived)", "Derived: hyperdensity excludes a simple cyst."),
    },
    "ct_arterial_hyperenhancement": {
        "hcc": E(1.98, 0.26, "PMID 33638582",
            "MRI APHE meta-analysis sens 85%, spec 57%; used as magnitude anchor for CT.",
            "LR+ 0.85/0.43 = 1.98; LR- 0.15/0.57 = 0.26."),
        "fnh": E(8.0, 0.30, "PMID 29334905",
            "MRI homogeneous arterial enhancement + HBP enhancement: sens 89%, spec 97% for FNH.",
            "Derived magnitude for the arterial component."),
        "hypervascular_metastasis": E(6.0, 0.30, "PMID 12811698; PMID 42163168",
            "Derived: hypervascular metastases show arterial enhancement but wash out on portal/delayed phases."),
        "hemangioma": E(2.0, 0.60, "PMID 26649337", "Derived: peripheral nodular arterial enhancement is typical of hemangioma."),
        "adenoma": E(2.0, 0.70, "PMID 32318848", "Derived: adenomas may enhance in the arterial phase."),
        "icc": E(1.5, 0.70, "PMID 41899542", "Derived: ICC may show rim arterial enhancement."),
        "simple_cyst": E(0.05, 1.5, "general imaging review (derived)", "Derived: simple cysts do not enhance."),
        "focal_fatty_infiltration": E(0.20, 1.5, "PMID 23598063", "Derived: focal fat enhances like liver, not as a hypervascular mass."),
    },
    "ct_portal_washout": {
        "hcc": E(2.96, 0.31, "PMID 33638582",
            "MRI washout meta-analysis sens 77%, spec 74%; used as magnitude anchor for CT.",
            "LR+ 0.77/0.26 = 2.96; LR- 0.23/0.74 = 0.31."),
        "crc_metastasis": E(16.8, 0.17, "PMID 32506935",
            "MDCT for colorectal liver metastasis: per-lesion sens 84%, per-patient spec 95%.",
            "LR+ 0.84/0.05 = 16.8; LR- 0.16/0.95 = 0.17."),
        "hypervascular_metastasis": E(8.0, 0.25, "PMID 12811698",
            "All 27 metastases showed little/no portal-venous and delayed enhancement on CEUS; CT magnitude derived."),
        "icc": E(2.0, 0.60, "PMID 41899542", "Derived: fibrous ICC may show progressive rather than classic washout."),
        "hemangioma": E(0.10, 2.0, "PMID 26649337", "Derived: hemangioma remains hyperenhanced/fills in on delayed imaging."),
        "fnh": E(0.20, 1.5, "PMID 12811698", "Derived: FNH enhancement remains similar to liver on later phases."),
        "simple_cyst": E(0.05, 1.5, "general imaging review (derived)", "Derived: cysts do not enhance or wash out."),
    },
    "ct_delayed_enhancement": {
        "hemangioma": E(6.0, 0.25, "PMID 26649337; PMID 11511877",
            "Derived: progressive centripetal fill-in is the classic hemangioma pattern."),
        "icc": E(5.0, 0.30, "PMID 41899542", "Derived: fibrous stroma produces progressive/delayed enhancement in ICC."),
        "fnh": E(2.0, 0.60, "PMID 14730031", "Derived: delayed enhancement of the central scar supports FNH."),
        "pyogenic_abscess": E(0.50, 1.3, "PMID 6372412", "Derived: rim enhancement was uncommon (6%) in the cited CT series."),
        "simple_cyst": E(0.05, 1.5, "general imaging review (derived)", "Derived: simple cysts do not enhance."),
    },
    "ct_target_sign": {
        "crc_metastasis": E(8.0, 0.40, "PMID 31936319; PMID 32506935",
            "Derived: target sign is a classic but insensitive metastasis pattern; magnitude reduced accordingly."),
        "hypervascular_metastasis": E(3.0, 0.70, "PMID 42163168", "Derived: target-like peripheral enhancement can occur."),
        "hcc": E(0.30, 1.3, "PMID 33638582", "Derived: target sign is not an HCC major feature."),
        "hemangioma": E(0.10, 1.8, "PMID 26649337", "Derived: peripheral nodular globular enhancement, not a target sign."),
    },
    "mr_t2_marked_hyperintense": {
        "hemangioma": E(8.0, 0.20, "PMID 14730031; PMID 11511877",
            "Derived: marked T2 'lightbulb' hyperintensity is classic for hemangioma; no pooled sens/spec located."),
        "simple_cyst": E(12, 0.10, "general imaging review (derived)",
            "Derived: simple cysts are markedly T2 hyperintense; magnitude reflects very high specificity."),
        "hydatid_cyst": E(2.0, 0.70, "PMID 17646459", "Derived: hydatid fluid is T2 bright but with membranes/daughter cysts."),
        "pyogenic_abscess": E(2.0, 0.60, "general imaging review (derived)", "Derived: pus/T2 hyperintensity can be marked."),
        "fnh": E(0.30, 1.3, "PMID 14730031", "Derived: FNH is slightly hyper- or isointense on T2, not a lightbulb lesion."),
        "icc": E(0.30, 1.3, "PMID 41899542", "Derived: fibrous ICC is not typically lightbulb bright."),
        "crc_metastasis": E(0.30, 1.3, "PMID 32506935", "Derived: colorectal metastases are not lightbulb lesions."),
        "hcc": E(0.40, 1.3, "PMID 33638582", "Derived: HCC is usually mild-to-moderately T2 hyperintense."),
    },
    "mr_t1_hyperintense": {
        "adenoma": E(2.5, 0.60, "PMID 32318848; PMID 40369264",
            "Derived: fat and hemorrhage can produce T1 hyperintensity in adenoma."),
        "hcc": E(0.50, 1.3, "PMID 33638582", "Derived: HCC is usually iso/hypointense on T1; focal hyperintensity may reflect fat or hemorrhage."),
        "simple_cyst": E(0.10, 1.8, "general imaging review (derived)", "Derived: simple cysts are T1 hypointense."),
        "hemangioma": E(0.10, 1.8, "PMID 14730031", "Derived: hemangioma is T1 iso/hypointense."),
    },
    "mr_diffusion_restriction": {
        "crc_metastasis": E(5.0, 0.30, "PMID 31936319; PMID 25609116",
            "Derived: DWI combined with hepatobiliary MRI had the highest accuracy for colorectal metastases; sign-level LR approximated."),
        "hcc": E(3.0, 0.40, "PMID 32090520",
            "Non-contrast MRI with T2+DWI+dual-GRE: sens 88.2%, spec 90.4% for HCC; DWI contribution not isolated."),
        "hypervascular_metastasis": E(5.0, 0.30, "PMID 42163168", "Derived: hypervascular metastases typically restrict diffusion."),
        "icc": E(4.0, 0.35, "PMID 41899542",
            "Derived: radiomics AI meta-analysis pooled PLR 6.81 for ICC vs non-ICC; used only as an order-of-magnitude anchor."),
        "pyogenic_abscess": E(4.0, 0.30, "general imaging review (derived)", "Derived: viscous pus restricts diffusion."),
        "amebic_abscess": E(3.0, 0.40, "general imaging review (derived)", "Derived: necrotic abscess contents may restrict diffusion."),
        "hepatic_lymphoma": E(6.0, 0.25, "PMID 41894722", "Derived: highly cellular lymphoma typically restricts diffusion."),
        "hepatoblastoma": E(4.0, 0.40, "PMID 39318559", "Derived: highly cellular pediatric tumor; no sign-level sens/spec located."),
        "simple_cyst": E(0.10, 2.0, "general imaging review (derived)", "Derived: simple fluid does not restrict diffusion."),
        "hemangioma": E(0.10, 2.0, "PMID 41196555", "Derived: hemangiomas had higher ADC than metastases in the cited DWI study."),
        "fnh": E(0.20, 1.5, "PMID 40369264", "Derived: FNH usually shows no marked restriction; sinusoid dilatation can mimic on T2."),
        "focal_fatty_infiltration": E(0.10, 2.0, "PMID 23598063", "Derived: focal fat contains normal hepatocytes without densely cellular tumor."),
        "hydatid_cyst": E(0.20, 1.8, "PMID 41874616", "Derived: hydatid fluid does not restrict diffusion like a solid tumor."),
    },
    "mr_arterial_hyperenhancement": {
        "hcc": E(1.98, 0.26, "PMID 33638582",
            "Pooled MRI APHE sens 85%, spec 57% for HCC.",
            "LR+ 0.85/0.43 = 1.98; LR- 0.15/0.57 = 0.26."),
        "fnh": E(8.0, 0.30, "PMID 29334905", "Homogeneous arterial enhancement plus HBP enhancement: sens 89%, spec 97% for FNH."),
        "hypervascular_metastasis": E(6.0, 0.30, "PMID 12811698; PMID 42163168", "Derived from hypervascular metastasis vascular patterns."),
        "hemangioma": E(2.0, 0.60, "PMID 26649337", "Derived: peripheral nodular arterial enhancement is typical."),
        "adenoma": E(2.0, 0.70, "PMID 40369264", "Derived: adenomas may enhance strongly in the arterial phase."),
        "icc": E(1.5, 0.70, "PMID 41899542", "Derived: rim arterial enhancement may occur."),
        "simple_cyst": E(0.05, 1.5, "general imaging review (derived)", "Derived: simple cysts do not enhance."),
        "focal_fatty_infiltration": E(0.20, 1.5, "PMID 23598063", "Derived: focal fat enhances like liver, not as a hypervascular mass."),
    },
    "mr_washout": {
        "hcc": E(2.96, 0.31, "PMID 33638582",
            "Pooled MRI washout sens 77%, spec 74% for HCC.",
            "LR+ 0.77/0.26 = 2.96; LR- 0.23/0.74 = 0.31."),
        "crc_metastasis": E(2.5, 0.70, "PMID 32506935",
            "RECALIBRATED (review): the cited per-lesion sens 89% / per-patient spec 94% describe MRI "
            "DETECTION of CRLM, not the washout sign; using them as a sign-level LR inflated LR+ to 14.83.",
            "Derived conservative magnitude: CRLM washout is typically rim-type; "
            "nonrim washout favors HCC. Approx LR+ 2.5; LR- 0.7."),
        "hypervascular_metastasis": E(8.0, 0.25, "PMID 12811698; PMID 42163168", "Derived from portal/delayed washout descriptions."),
        "icc": E(2.0, 0.60, "PMID 41899542", "Derived: fibrous ICC may show washout or progressive enhancement."),
        "hemangioma": E(0.10, 2.0, "PMID 26649337", "Derived: hemangioma fills in rather than washes out."),
        "fnh": E(0.20, 1.5, "PMID 12811698", "Derived: FNH remains near liver on later phases."),
    },
    "mr_hbp_hypointense": {
        "hcc": E(10.88, 0.14, "PMID 35579711",
            "Gd-EOB-DTPA MRI with hepatobiliary phase algorithm: sens 87%, spec 92% for HCC ≤3 cm.",
            "Algorithm-level LR used as a magnitude anchor, not an isolated-feature LR.",
            "LR+ 0.87/0.08 = 10.88; LR- 0.13/0.92 = 0.14."),
        "crc_metastasis": E(14.83, 0.12, "PMID 32506935; PMID 25609116",
            "MRI sens 89%, spec 94% for colorectal metastasis; small-equivocal-lesion cohort reported sens 100%, spec 95.2%.",
            "Conservative meta-analysis LR used.",
            "DETECTION-LEVEL anchor (like the HCC entry): these are study-level detection "
            "figures used as a magnitude anchor, not an isolated-sign LR."),
        "hypervascular_metastasis": E(8.0, 0.20, "PMID 42163168", "Derived: metastases lack hepatocytes and are hypointense on HBP."),
        "icc": E(5.0, 0.30, "PMID 41899542", "Derived: fibrous malignant tumor lacks hepatobiliary uptake."),
        "adenoma": E(2.58, 0.39, "PMID 40369264",
            "HBP iso/hyperintensity in 28.8% of U-HCA vs 72.4% of atypical FNH; hypointensity ~71.2% vs 27.6%.",
            "LR+ 0.712/0.276 = 2.58; LR- 0.288/0.724 = 0.40 (rounded 0.39)."),
        "hemangioma": E(3.0, 0.50, "general imaging review (derived)", "Derived: hemangioma lacks hepatocytes and is HBP hypointense."),
        "pyogenic_abscess": E(3.0, 0.50, "general imaging review (derived)", "Derived: abscess cavity lacks hepatocytes."),
        "focal_fatty_infiltration": E(3.0, 0.50, "PMID 23598063", "77.8% of focal fat deposits were hypointense on HBP."),
        "hepatic_lymphoma": E(3.0, 0.50, "PMID 41894722", "Derived: lymphoma lacks hepatocytes."),
        "fnh": E(0.20, 3.0, "PMID 40369264; PMID 39570622; PMID 29334905",
            "HBP iso/hyperintensity in 72.4% of atypical FNH and 100% of pediatric FNH; HBP-enhancing lesion had high specificity for FNH."),
        "simple_cyst": E(0.10, 2.0, "general imaging review (derived)", "Derived: cysts are fluid and do not take up hepatobiliary agent."),
    },
    "mr_hbp_isohyperintense": {
        "fnh": E(3.5, 0.30, "PMID 40369264; PMID 39570622; PMID 38900280",
            "HBP iso/hyperintensity favors FNH but can occur in adenoma and HCC; magnitude conservative.",
            "Cohort frequencies: 72.4% atypical FNH vs 28.8% U-HCA; 100% pediatric FNH vs 1/6 HCA."),
        "adenoma": E(0.39, 2.58, "PMID 40369264", "Inverse of the HCA HBP-hypointensity estimate."),
        "hcc": E(0.20, 2.5, "PMID 39134943", "Derived: most HCC are HBP hypointense; a well-differentiated subset can be iso/hyperintense."),
        "hemangioma": E(0.15, 1.8, "general imaging review (derived)", "Derived: hemangioma lacks hepatocytes."),
        "icc": E(0.15, 2.0, "PMID 41899542", "Derived: ICC lacks hepatocytes."),
        "crc_metastasis": E(0.10, 2.0, "PMID 32506935", "Derived: metastases lack hepatocytes."),
    },
    "mr_opposed_phase_drop": {
        "adenoma": E(3.5, 0.26, "PMID 32318848; PMID 39570622",
            "Fat fraction threshold 2.7% separated HCA from FNH: sens 80%, spec 77%.",
            "LR+ 0.80/0.23 = 3.48; LR- 0.20/0.77 = 0.26."),
        "focal_fatty_infiltration": E(20, 0.15, "PMID 22869231; PMID 23598063",
            "Chemical-shift MRI for hepatic fat: sens 81%, spec 100%; magnitude reduced for focal disease.",
            "Raw LR+ would be 81; conservative 20 used to avoid overconfidence."),
        "hcc": E(0.50, 1.2, "PMID 32318848", "Derived: HCC mean fat fraction 5.7%, less discriminative than adenoma."),
        "fnh": E(0.10, 1.8, "PMID 32318848; PMID 39570622", "Derived: FNH mean fat fraction 2.3%; no FNH contained fat in the pediatric cohort."),
        "hemangioma": E(0.10, 1.8, "PMID 32318848", "Derived: hemangioma is not fat-containing."),
        "simple_cyst": E(0.05, 1.8, "general imaging review (derived)", "Derived: simple cyst has no intracellular lipid."),
    },
    "mr_progressive_fill_in": {
        "hemangioma": E(20, 0.10, "PMID 26649337; PMID 11511877",
            "CEUS typical pattern sens 90.4%, spec 98.8%; MRI pattern described as progressive centripetal fill-in.",
            "Derived magnitude for MRI based on the CEUS accuracy anchor."),
        "hypervascular_metastasis": E(0.10, 2.0, "PMID 42163168",
            "Hemangioma-like metastases are a known mimic, but true progressive fill-in favors benign hemangioma."),
        "crc_metastasis": E(0.10, 1.8, "PMID 32506935", "Derived: colorectal metastases wash out."),
        "simple_cyst": E(0.05, 2.0, "general imaging review (derived)", "Derived: cysts do not show nodular fill-in."),
    },
}

# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------
def jdump(value):
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))

MANIFEST_HEADER = """/*
 * Hepatic mass — differential sign registry for Evidens.
 * Morphology signs are independent of imaging modality; US/CT/MRI signs are
 * technique-dependent. IDs are stable ASCII; labels are display-only English.
 * SCOPE: adults (and hepatoblastoma for children) with a focal liver lesion.
 * EXCLUDED: diffuse infiltrative disease, biliary hamartomas / von Meyenburg
 * complexes and polycystic liver disease (multiple-lesion syndromes),
 * hepatic pseudolesions (focal fat, perfusion anomalies), solitary necrotic
 * nodule, fibrolamellar HCC, epithelioid hemangioendothelioma, angiosarcoma,
 * undifferentiated embryonal sarcoma. Unclassifiable lesions fall to the
 * misfit residual ("None of the above"), not a profile.
 * DESIGN NOTES:
 *   - Enter technique signs from ONE modality's workup: the ct_, mr_ and us_
 *     signs are counterparts of the same observation; marking both modalities
 *     present double counts it under the conditional-independence assumption.
 *   - ct_target_sign and morph_daughter_cysts are named composite patterns kept
 *     as single signs because the cited literature reports them as units.
 *   - Priors are working weights for a mixed adult referral cohort
 *     (PMID 31752038) and sum to 1.
 * NOT FOR CLINICAL USE.
 */
"""

def manifest_text(skeleton=False):
    title = "Hepatic mass — skeleton sign registry" if skeleton else "Hepatic mass — literature-anchored sign registry"
    note = ("Skeleton bundle: all likelihood ratios are neutral placeholders."
            if skeleton else
            "Literature-anchored demo bundle. Derived values are labelled in profile comments.")
    body = {
        "schema_version": SCHEMA_VERSION,
        "title": title,
        "notes": note,
        "signs": [
            {"id": sid, "label": label, "category": cat, "definition": definition, "order": order}
            for sid, label, cat, definition, order in SIGNS
        ],
    }
    return MANIFEST_HEADER + json.dumps(body, indent=2, ensure_ascii=False) + "\n"

def profile_text(pid, data, skeleton=False):
    lines = ["/**"]
    if skeleton:
        lines += [f" * {data['name']} ({pid}) — SKELETON profile.",
                  " * All LRs are neutral 1/1 placeholders. Replace before clinical or research use.",
                  " * NOT FOR CLINICAL USE."]
    else:
        lines += [f" * {data['name']} ({pid}) — imaging sign likelihood ratios.",
                  " * Citations are // comments beside the values they justify.",
                  f" * Prior: {data['prior_comment']}",
                  " * NOT FOR CLINICAL USE."]
    lines += [" */", "{", f'  "schema_version": {SCHEMA_VERSION},',
              f'  "id": {jdump(pid)},', f'  "name": {jdump(data["name"])},',
              f'  "prior_prob": {data["prior_prob"]},']
    if skeleton:
        lines.append('  "lr_reference": "SKELETON — replace with comparator description.",')
    else:
        lines.append(f'  "lr_reference": {jdump(data["lr_reference"])},')
    lines.append('  "signs": {')

    for idx, sid in enumerate(SIGN_IDS):
        ev = EVIDENCE.get(sid, {}).get(pid)
        lines.append(f"    // {sid} — {SIGNS_DEF[sid]}")
        if skeleton:
            lines.append("    // SKELETON: replace with literature-derived LR and PMID/DOI citation.")
            lp, ln = 1, 1
            source = "SKELETON — replace with literature value"
        elif ev:
            for c in ev["comments"]:
                lines.append("    // " + c)
            lp, ln, source = ev["lp"], ev["ln"], ev["source"]
        else:
            lines.append("    // No discriminative literature located; neutral LR 1/1 assumption.")
            lp, ln, source = 1, 1, "neutral default (no discriminative evidence located)"
        obj = {"lr_pos": lp, "lr_neg": ln, "source": source, "definition": SIGNS_DEF[sid]}
        comma = "," if idx < len(SIGN_IDS) - 1 else ""
        lines.append(f"    {jdump(sid)}: {jdump(obj)}{comma}")
    lines += ["  }", "}", ""]
    return "\n".join(lines)

def write_bundle(outdir, zipname, skeleton):
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "_manifest.json").write_text(manifest_text(skeleton), encoding="utf-8")
    for pid, data in DIAGNOSES.items():
        (outdir / f"{pid}.json").write_text(profile_text(pid, data, skeleton), encoding="utf-8")
    with zipfile.ZipFile(zipname, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("_manifest.json", manifest_text(skeleton))
        for pid, data in DIAGNOSES.items():
            z.writestr(f"{pid}.json", profile_text(pid, data, skeleton))

base = Path(__file__).with_name("demo_profiles.zip").parent
write_bundle(base / "hepatic_mass_skeleton", base / "hepatic_mass_skeleton.zip", True)
write_bundle(base / "hepatic_mass", base / "hepatic_mass.zip", False)
print(f"Wrote hepatic bundles: {len(SIGN_IDS)} signs, {len(DIAGNOSES)} diagnoses.")
