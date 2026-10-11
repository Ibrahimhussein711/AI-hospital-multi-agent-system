"""Per-test clinical knowledge base.

Everything the engine needs to *interpret* (not just flag) a result lives here,
in one auditable table:

* diagnostic label for a low / high result  (e.g. "Hypernatremia")
* severity policy appropriate to that test  (clinical bands or fold-change)
* physiologic plausibility limits           (to catch entry / unit / analyzer errors)
* common causes, selective context requests, and follow-up tests
* default expected state for categorical tests

The values are conservative decision-support defaults, NOT a substitute for the
issuing laboratory's own reference intervals and critical-value policy. Anything
a laboratory supplies (reference ranges, units) always takes precedence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from .schemas import Severity

_ORDER = [Severity.SLIGHT, Severity.MILD, Severity.MODERATE, Severity.SEVERE, Severity.CRITICAL]


def severity_rank(sev: Severity) -> int:
    return _ORDER.index(sev) if sev in _ORDER else -1


def max_severity(a: Severity, b: Severity) -> Severity:
    return a if severity_rank(a) >= severity_rank(b) else b


# --------------------------------------------------------------------------- #
# Units
# --------------------------------------------------------------------------- #
def unit_key(unit: str | None) -> str:
    text = (unit or "").strip().casefold().replace(" ", "")
    return text.replace("µ", "u").replace("μ", "u").replace("mcg", "ug")


# --------------------------------------------------------------------------- #
# Context requests (asked only when the test + direction make them matter)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Ctx:
    label: str
    terms: tuple[str, ...]
    when: str = "both"        # "low" | "high" | "both"
    material: bool = False    # True: interpretation itself changes without it


FASTING = Ctx("fasting status", ("fasting", "fasted", "non-fasting", "nonfasting", "random"), "high", True)
MEDS = Ctx("current medications", ("medication", "medications", "meds", "drug", "taking"), "both")
SEX = Ctx("biological sex", ("sex", "gender", "male", "female"), "both", False)
SEX_ESSENTIAL = Ctx("biological sex", ("sex", "gender", "male", "female"), "both", True)
AGE = Ctx("age", ("age", "years old", "yo"), "both")
HYDRATION = Ctx("hydration / volume status", ("hydration", "dehydrat", "volume status", "fluid"), "both")
SYMPTOMS = Ctx("presenting symptoms", ("symptom", "complaint", "presenting", "fever", "pain"), "both")
HEMOLYSIS = Ctx("sample hemolysis / delayed processing", ("hemoly", "sample quality", "delayed", "tourniquet"), "high", True)
ECG = Ctx("ECG findings", ("ecg", "ekg"), "both", True)
RENAL = Ctx("renal function baseline (eGFR / prior creatinine)", ("egfr", "baseline creatinine", "baseline", "ckd"), "both")
DIABETES_MEDS = Ctx("diabetes treatment (insulin / sulfonylurea / SGLT2 inhibitor)", ("insulin", "sulfonylurea", "sglt2", "metformin", "diabetes", "antidiabetic"), "both", True)
OXYGEN = Ctx("FiO2 / oxygen therapy", ("fio2", "oxygen", "room air", "supplemental"), "both", True)
ARTERIAL = Ctx("sample type (arterial vs venous)", ("arterial", "venous", "capillary"), "both", True)
TIME_OF_DAY = Ctx("time of collection", ("time of day", "morning", "collection time", "am sample", "pm sample"), "both", True)
PREGNANCY = Ctx("pregnancy status / last menstrual period", ("pregnan", "lmp", "menstrual"), "both", True)
ALCOHOL = Ctx("alcohol intake", ("alcohol", "ethanol", "drinking"), "both")
SUPPLEMENTS = Ctx("supplements / vitamin intake", ("supplement", "vitamin", "biotin", "multivitamin"), "both")
TRANSFUSION = Ctx("recent transfusion", ("transfus",), "both")
ANTICOAG = Ctx("anticoagulant use (warfarin / heparin / DOAC)", ("warfarin", "heparin", "doac", "anticoag", "apixaban", "rivaroxaban"), "high", True)
BLEEDING = Ctx("bleeding history / melena / hematochezia", ("bleed", "melena", "hematochezia", "blood in stool"), "both")
INFECTION = Ctx("infection symptoms / fever", ("fever", "infection", "symptom", "cough", "dysuria"), "both")
STEROIDS = Ctx("corticosteroid use", ("steroid", "prednis", "hydrocortisone", "dexamethasone"), "high")
LAST_DOSE = Ctx("time since last dose", ("last dose", "trough", "hours after", "time since"), "both", True)
DIGOXIN_USE = Ctx("whether the patient is prescribed digoxin", ("digoxin", "prescribed"), "low", True)
UROLOGIC = Ctx("recent ejaculation / urologic instrumentation / UTI / 5-alpha-reductase inhibitor", ("ejaculat", "catheter", "uti", "finasteride", "dutasteride", "biopsy", "instrumentation"), "high", True)
SAMPLE_PAIR = Ctx("paired same-time serum value", ("paired", "serum glucose", "serum protein", "serum albumin", "simultaneous"), "both", True)
TRAUMATIC_TAP = Ctx("CSF RBC count / traumatic tap, Gram stain and culture", ("traumatic", "csf rbc", "gram stain", "csf culture"), "both", True)
SPECIMEN = Ctx("specimen source (site, sterile vs non-sterile)", ("specimen", "source", "blood culture", "urine culture", "sputum", "wound"), "both", True)
ORGANISM = Ctx("organism identified and antibiotic tested", ("organism", "species", "antibiotic", "drug tested"), "both", True)
FLUID_CRYSTALS = Ctx("crystal analysis, Gram stain and culture", ("crystal", "gram stain", "synovial culture"), "high", True)
LIGHTS = Ctx("pleural LDH and paired serum protein/LDH (Light's criteria)", ("ldh", "light", "serum protein"), "high", True)
CARDIAC_SYMPTOMS = Ctx("chest pain / dyspnea / symptom onset time", ("chest pain", "dyspnea", "symptom onset", "onset"), "both", True)
FAMILY_HISTORY = Ctx("family history / cardiovascular risk factors", ("family history", "risk factor", "smok"), "both")
MENSTRUAL = Ctx("menstrual cycle phase / menopausal status", ("menstrual", "menopaus", "cycle", "postmenopaus"), "both", True)
EXOGENOUS_HORMONES = Ctx("exogenous hormone / anabolic steroid use", ("testosterone therapy", "anabolic", "hormone therapy", "steroid"), "high", True)
DIET = Ctx("diet / nutritional intake", ("diet", "nutrition", "malnutrition", "intake"), "low")
INFLAMMATION = Ctx("inflammatory state (CRP / acute illness)", ("crp", "inflammation", "acute illness"), "both")
LIVER_HISTORY = Ctx("liver disease history / hepatotoxic drugs / alcohol", ("liver", "hepat", "hepatotoxic", "alcohol"), "high")
GI_SYMPTOMS = Ctx("GI symptoms (diarrhea, abdominal pain, weight loss)", ("diarrhea", "abdominal", "weight loss", "gi symptom"), "high", True)
NSAID = Ctx("NSAID / aspirin / anticoagulant use", ("nsaid", "aspirin", "ibuprofen", "anticoag"), "high")
TRAVEL = Ctx("sick contacts / vaccination status", ("sick contact", "vaccin", "exposure"), "high")


# --------------------------------------------------------------------------- #
# Profile
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class TestProfile:
    name: str
    category: str
    kind: str = "numeric"                       # numeric | qualitative | informational
    aliases: tuple[str, ...] = ()
    unit: str | None = None                     # canonical unit
    alt_units: tuple[tuple[str, float], ...] = ()   # (unit, factor -> canonical)
    plausible: tuple[float | None, float | None] = (None, None)  # in canonical unit
    low_finding: str = ""
    high_finding: str = ""
    low_causes: tuple[str, ...] = ()
    high_causes: tuple[str, ...] = ()
    bands_low: tuple[tuple[float, Severity], ...] = ()    # value >= threshold -> severity
    bands_high: tuple[tuple[float, Severity], ...] = ()   # value <= threshold -> severity
    fold_low: tuple[float, float, float] | None = None    # value/LLN >= a,b,c -> slight,mild,moderate
    fold_high: tuple[float, float, float] | None = None   # value/ULN <= a,b,c -> slight,mild,moderate
    low_nonspecific: bool = False   # low values are usually clinically minor -> cap at MILD
    high_nonspecific: bool = False
    context: tuple[Ctx, ...] = ()
    followup: tuple[str, ...] = ()
    specificity: int = 1            # 0 = very nonspecific marker, 2 = highly specific
    # qualitative tests
    expected_state: str | None = None
    state_finding: dict[str, str] = field(default_factory=dict)
    state_causes: tuple[str, ...] = ()
    state_priority: str = "routine"
    note: str = ""

    def factor(self, unit: str | None) -> float | None:
        """Factor converting ``unit`` to the canonical unit, or None if unknown."""
        key = unit_key(unit)
        if not key:
            return None
        if self.unit and key == unit_key(self.unit):
            return 1.0
        for u, f in self.alt_units:
            if key == unit_key(u):
                return f
        return None


_S, _M, _MO, _SV, _C = Severity.SLIGHT, Severity.MILD, Severity.MODERATE, Severity.SEVERE, Severity.CRITICAL
_PROFILES: dict[str, TestProfile] = {}


def _add(p: TestProfile) -> None:
    _PROFILES[p.name] = p


def N(name, category, unit=None, **kw):
    _add(TestProfile(name=name, category=category, unit=unit, **kw))


def Q(name, category, *, expected="negative", **kw):
    _add(TestProfile(name=name, category=category, kind="qualitative", expected_state=expected, **kw))


# ----------------------------- Hematology --------------------------------- #
_CBC_UNITS = (("x10^9/L", 1.0), ("10*9/L", 1.0), ("K/uL", 1.0), ("10^3/uL", 1.0), ("x10^3/uL", 1.0), ("x10e9/L", 1.0))
N("wbc", "hematology", "10^9/L", aliases=("white blood cells", "white blood cell count", "leukocyte count", "leukocytes", "wbc count"), alt_units=_CBC_UNITS,
  plausible=(0.05, 500), low_finding="Leukopenia", high_finding="Leukocytosis",
  low_causes=("viral infection", "drug effect (chemotherapy, antithyroid drugs, clozapine)", "marrow failure or infiltration", "autoimmune disease", "B12/folate deficiency"),
  high_causes=("bacterial infection", "inflammation or stress/steroids", "smoking", "myeloproliferative or leukemic process (esp. if very high or blasts)"),
  bands_low=((3.0, _S), (2.0, _M), (1.0, _MO), (0.0, _SV)), bands_high=((12.0, _S), (15.0, _M), (30.0, _MO)),
  context=(INFECTION, STEROIDS, MEDS), followup=("WBC differential (ANC, lymphocytes, eosinophils)", "peripheral blood smear"), specificity=1)
N("hemoglobin", "hematology", "g/dL", aliases=("hb", "hgb", "haemoglobin", "hemoglobin level"), alt_units=(("g/L", 0.1),),
  plausible=(1.5, 26), low_finding="Anemia", high_finding="Erythrocytosis / elevated hemoglobin",
  low_causes=("iron deficiency", "blood loss", "B12/folate deficiency", "chronic disease or inflammation", "hemolysis", "marrow failure or infiltration", "kidney disease"),
  high_causes=("dehydration / hemoconcentration", "chronic hypoxia (lung disease, sleep apnea, altitude, smoking)", "testosterone or EPO use", "polycythemia vera"),
  bands_low=((11.0, _M), (8.0, _MO), (0.0, _SV)), bands_high=((17.0, _S), (18.5, _M), (20.0, _MO)),
  context=(SEX, BLEEDING, HYDRATION), followup=("MCV/MCH/RDW (red-cell indices)", "reticulocyte count", "ferritin, iron studies", "B12 and folate", "peripheral blood smear"), specificity=2)
N("platelets", "hematology", "10^9/L", aliases=("plt", "platelet", "platelet count"), alt_units=_CBC_UNITS,
  plausible=(1, 3000), low_finding="Thrombocytopenia", high_finding="Thrombocytosis",
  low_causes=("immune thrombocytopenia", "marrow suppression or infiltration", "DIC or consumption", "drug effect (heparin, chemotherapy)", "liver disease / hypersplenism", "pseudothrombocytopenia (clumping)"),
  high_causes=("reactive (infection, inflammation, iron deficiency, post-splenectomy)", "essential thrombocythemia / myeloproliferative neoplasm"),
  bands_low=((100.0, _S), (75.0, _M), (50.0, _MO), (20.0, _SV)), bands_high=((450.0, _S), (600.0, _M), (1000.0, _MO)),
  context=(MEDS, BLEEDING), followup=("peripheral blood smear (clumping, schistocytes)", "repeat in citrate tube if clumping suspected"), specificity=2)
N("reticulocyte count", "hematology", "%", aliases=("reticulocytes", "retic count", "reticulocyte"), plausible=(0, 60),
  low_finding="Reticulocytopenia (inadequate marrow response)", high_finding="Reticulocytosis",
  low_causes=("marrow failure or suppression", "B12/folate/iron deficiency", "chronic kidney disease"),
  high_causes=("hemolysis", "recovery from blood loss", "response to iron/B12/folate therapy"),
  fold_high=(1.25, 2.0, 4.0), fold_low=(0.8, 0.6, 0.4),
  context=(), followup=("absolute reticulocyte count / reticulocyte index", "LDH, haptoglobin, indirect bilirubin, direct antiglobulin test"), specificity=1)
Q("peripheral smear blast cells", "hematology", expected="absent",
  aliases=("blasts", "blast cells", "peripheral blasts", "smear blasts"),
  state_finding={"present": "Circulating blasts (peripheral blood blast cells)"},
  state_causes=("acute leukemia", "myelodysplastic syndrome with excess blasts", "myeloproliferative neoplasm in blast transformation", "rarely, marked marrow regeneration"),
  state_priority="critical",
  context=(SYMPTOMS, MEDS), followup=("urgent manual smear review by hematopathology", "flow cytometry of peripheral blood", "bone marrow evaluation", "coagulation screen with fibrinogen and D-dimer"))

# ----------------------------- Electrolytes ------------------------------- #
N("sodium", "electrolytes", "mmol/L", aliases=("na", "na+", "serum sodium"), alt_units=(("mEq/L", 1.0),), plausible=(90, 180),
  low_finding="Hyponatremia", high_finding="Hypernatremia",
  low_causes=("SIADH", "diuretics (thiazides)", "hypovolemia or hypervolemia (heart failure, cirrhosis)", "adrenal/thyroid insufficiency", "excess free-water intake", "pseudohyponatremia (severe hyperglycemia / lipids)"),
  high_causes=("free-water deficit / dehydration", "diabetes insipidus", "inadequate water access", "excess sodium intake or hypertonic fluids"),
  bands_low=((133.0, _S), (130.0, _M), (125.0, _MO), (0.0, _SV)), bands_high=((147.0, _S), (150.0, _M), (155.0, _MO)),
  context=(HYDRATION, MEDS, SYMPTOMS), followup=("serum osmolality", "urine sodium and osmolality", "chloride (anion gap)"), specificity=2)
N("potassium", "electrolytes", "mmol/L", aliases=("k", "k+", "serum potassium"), alt_units=(("mEq/L", 1.0),), plausible=(1.0, 9.5),
  low_finding="Hypokalemia", high_finding="Hyperkalemia",
  low_causes=("diuretics", "GI losses (vomiting, diarrhea)", "hypomagnesemia", "insulin/beta-agonist effect", "hyperaldosteronism"),
  high_causes=("pseudohyperkalemia (hemolysis, delayed processing, thrombocytosis)", "acute/chronic kidney injury", "ACE inhibitor/ARB/potassium-sparing diuretic", "acidosis", "tissue breakdown (rhabdomyolysis, tumor lysis)", "adrenal insufficiency"),
  bands_low=((3.3, _S), (3.0, _M), (2.5, _MO), (0.0, _SV)), bands_high=((5.5, _S), (5.9, _M), (6.4, _MO)),
  context=(HEMOLYSIS, ECG, RENAL, MEDS), followup=("repeat on a non-hemolyzed sample (plasma/whole-blood K)", "12-lead ECG", "creatinine / eGFR", "magnesium"), specificity=2)
N("chloride", "electrolytes", "mmol/L", aliases=("cl", "cl-"), alt_units=(("mEq/L", 1.0),), plausible=(50, 150),
  low_finding="Hypochloremia", high_finding="Hyperchloremia", low_causes=("vomiting", "diuretics", "metabolic alkalosis"), high_causes=("non-anion-gap metabolic acidosis", "saline administration", "dehydration"),
  fold_low=(0.97, 0.93, 0.85), fold_high=(1.03, 1.07, 1.15), context=(), followup=("anion gap calculation",), specificity=1)
N("calcium", "electrolytes and minerals", "mg/dL", aliases=("ca", "serum calcium", "total calcium"), alt_units=(("mmol/L", 4.008),), plausible=(3.0, 20.0),
  low_finding="Hypocalcemia", high_finding="Hypercalcemia",
  low_causes=("hypoalbuminemia (pseudo-hypocalcemia)", "vitamin D deficiency", "hypoparathyroidism", "CKD / hyperphosphatemia", "hypomagnesemia", "pancreatitis"),
  high_causes=("primary hyperparathyroidism", "malignancy-associated hypercalcemia", "vitamin D / calcium excess", "granulomatous disease", "thiazides", "immobilization"),
  bands_low=((8.0, _S), (7.5, _M), (7.0, _MO), (0.0, _SV)), bands_high=((11.0, _S), (11.9, _M), (13.9, _MO)),
  context=(Ctx("serum albumin (for corrected calcium)", ("albumin",), "both", True), SYMPTOMS, MEDS),
  followup=("albumin-corrected or ionized calcium", "intact PTH", "25-OH vitamin D", "PTHrP if PTH suppressed", "phosphate, magnesium, creatinine", "ECG if marked"), specificity=2)
N("magnesium", "electrolytes and minerals", "mg/dL", aliases=("mg", "serum magnesium"), alt_units=(("mmol/L", 2.431), ("mEq/L", 1.215)), plausible=(0.3, 12.0),
  low_finding="Hypomagnesemia", high_finding="Hypermagnesemia",
  low_causes=("PPIs and diuretics", "alcohol use / malnutrition", "GI losses", "diabetes"), high_causes=("renal impairment", "magnesium-containing antacids/laxatives", "IV magnesium (e.g., obstetric)"),
  bands_low=((1.5, _S), (1.2, _M), (1.0, _MO), (0.0, _SV)), bands_high=((2.5, _S), (3.5, _M), (4.9, _MO)),
  context=(MEDS, RENAL), followup=("creatinine / eGFR", "potassium and calcium"), specificity=1)
N("phosphate", "electrolytes and minerals", "mg/dL", aliases=("phosphorus", "serum phosphate", "inorganic phosphate"), alt_units=(("mmol/L", 3.097),), plausible=(0.3, 20.0),
  low_finding="Hypophosphatemia", high_finding="Hyperphosphatemia",
  low_causes=("refeeding", "vitamin D deficiency", "hyperparathyroidism", "alcohol use", "respiratory alkalosis"),
  high_causes=("reduced kidney function", "hypoparathyroidism", "cell lysis / hemolysis (tumor lysis, rhabdomyolysis)", "vitamin D excess"),
  bands_low=((2.0, _S), (1.5, _M), (1.0, _MO), (0.0, _SV)), bands_high=((5.5, _S), (7.0, _M), (9.0, _MO)),
  context=(HEMOLYSIS, RENAL), followup=("creatinine / eGFR", "calcium and PTH"), specificity=1)

# ----------------------------- Renal -------------------------------------- #
N("creatinine", "renal", "mg/dL", aliases=("serum creatinine", "creatinine level"), alt_units=(("umol/L", 0.01131), ("µmol/L", 0.01131)), plausible=(0.15, 30.0),
  low_finding="Low serum creatinine", high_finding="Elevated creatinine (reduced GFR / possible acute or chronic kidney injury)",
  low_causes=("low muscle mass", "malnutrition", "pregnancy", "overhydration"),
  high_causes=("acute kidney injury (prerenal, intrinsic, postrenal)", "chronic kidney disease", "dehydration", "drugs (trimethoprim, cimetidine) or high muscle mass / creatine supplements"),
  bands_high=((1.5, _S), (2.0, _M), (4.0, _MO)), fold_low=(0.85, 0.65, 0.4), low_nonspecific=True,
  context=(AGE, SEX, RENAL, HYDRATION), followup=("eGFR", "urinalysis with microscopy and urine ACR", "renal ultrasound if persistent"), specificity=2)
N("urea", "renal", "mg/dL", aliases=("bun", "blood urea nitrogen", "serum urea"), alt_units=(("mmol/L", 6.006),), plausible=(1, 400),
  low_finding="Low urea / BUN", high_finding="Elevated urea / BUN (azotemia)",
  low_causes=("low protein intake", "overhydration / SIADH", "severe liver disease", "pregnancy"),
  high_causes=("dehydration / prerenal state", "reduced GFR", "GI bleeding", "high protein intake or catabolism", "corticosteroids"),
  fold_high=(1.25, 2.0, 4.0), fold_low=(0.8, 0.5, 0.3), low_nonspecific=True,
  context=(HYDRATION, RENAL), followup=("creatinine / eGFR",), specificity=1)
N("egfr", "renal", "mL/min/1.73m2", aliases=("estimated gfr", "gfr", "e gfr"), alt_units=(("mL/min", 1.0),), plausible=(0, 150),
  low_finding="Reduced eGFR (impaired kidney function)", high_finding="Supranormal eGFR (usually artifact or hyperfiltration)",
  low_causes=("chronic kidney disease", "acute kidney injury", "dehydration"), high_causes=("falsely low creatinine (low muscle mass, entry error)", "pregnancy / early diabetic hyperfiltration"),
  bands_low=((60.0, _S), (45.0, _M), (30.0, _MO), (0.0, _SV)), fold_high=(1.25, 1.6, 2.0), high_nonspecific=True, low_nonspecific=False,
  context=(AGE, SEX), followup=("repeat creatinine", "urine ACR"), specificity=1)

# ----------------------------- Liver -------------------------------------- #
_ENZ = (1.5, 3.0, 5.0)
N("alt", "liver", "U/L", aliases=("sgpt", "alanine aminotransferase", "alt level"), plausible=(1, 20000),
  low_finding="Low ALT (nonspecific)", high_finding="Hepatocellular enzyme elevation (elevated ALT)",
  low_causes=("often normal variation", "vitamin B6 deficiency", "advanced frailty"),
  high_causes=("MASLD / fatty liver", "viral or autoimmune hepatitis", "drug-induced liver injury (incl. acetaminophen)", "alcohol", "muscle injury (less liver-specific)", "cholestatic liver disease"),
  fold_high=_ENZ, fold_low=(0.8, 0.6, 0.4), low_nonspecific=True, context=(LIVER_HISTORY, MEDS), followup=("AST, ALP, GGT, bilirubin pattern (R-ratio)", "viral hepatitis serology", "liver ultrasound"), specificity=1)
N("ast", "liver", "U/L", aliases=("sgot", "aspartate aminotransferase", "ast level"), plausible=(1, 20000),
  low_finding="Low AST (nonspecific)", high_finding="Elevated AST (hepatic or muscle/cardiac source)",
  low_causes=("often normal variation", "vitamin B6 deficiency", "uremia"),
  high_causes=("liver injury", "alcohol-related liver disease", "muscle injury / rhabdomyolysis", "myocardial injury", "hemolysis"),
  fold_high=_ENZ, fold_low=(0.8, 0.6, 0.4), low_nonspecific=True, context=(LIVER_HISTORY, MEDS), followup=("CK", "ALT / GGT"), specificity=1)
N("alp", "liver", "U/L", aliases=("alkaline phosphatase", "alk phos"), plausible=(5, 5000),
  low_finding="Low ALP", high_finding="Elevated ALP (cholestatic or bone source)",
  low_causes=("zinc deficiency", "hypophosphatasia", "malnutrition"),
  high_causes=("cholestasis / biliary obstruction", "infiltrative liver disease", "bone disease or growth", "pregnancy", "drug effect"),
  fold_high=_ENZ, fold_low=(0.8, 0.6, 0.4), low_nonspecific=True, context=(AGE, MEDS), followup=("GGT (to separate hepatic from bone source)", "fractionated bilirubin", "liver ultrasound / imaging"), specificity=1)
N("bilirubin total", "liver", "mg/dL", aliases=("total bilirubin", "tbili", "bilirubin"), alt_units=(("umol/L", 0.05848),), plausible=(0.0, 60),
  low_finding="Low bilirubin (clinically insignificant)", high_finding="Hyperbilirubinemia",
  low_causes=("not clinically significant",), high_causes=("hemolysis", "Gilbert syndrome", "hepatocellular disease", "biliary obstruction / cholestasis", "ineffective erythropoiesis"),
  fold_high=(1.5, 3.0, 10.0), low_nonspecific=True, fold_low=(0.5, 0.3, 0.1),
  followup=("direct/indirect bilirubin fractionation", "LDH, haptoglobin, reticulocytes if indirect", "ALP/GGT if direct"), context=(MEDS,), specificity=1)
N("albumin", "liver and nutrition", "g/dL", aliases=("serum albumin",), alt_units=(("g/L", 0.1),), plausible=(0.5, 6.0),
  low_finding="Hypoalbuminemia", high_finding="Hyperalbuminemia (usually dehydration or artifact)",
  low_causes=("inflammation / acute illness", "liver synthetic dysfunction", "nephrotic syndrome / protein loss", "malnutrition", "protein-losing enteropathy"),
  high_causes=("dehydration / hemoconcentration", "prolonged tourniquet", "transcription or analyzer error"),
  fold_low=(0.9, 0.75, 0.6), fold_high=(1.1, 1.25, 1.5), high_nonspecific=True, context=(HYDRATION,), followup=("urine albumin/protein quantification", "liver synthetic tests (INR)"), specificity=1)
N("total protein", "liver and nutrition", "g/dL", aliases=("serum total protein", "protein total"), alt_units=(("g/L", 0.1),), plausible=(2.0, 12.0),
  low_finding="Hypoproteinemia", high_finding="Hyperproteinemia",
  low_causes=("hypoalbuminemia", "protein loss (renal, GI)", "malnutrition / malabsorption", "overhydration"), high_causes=("dehydration", "monoclonal gammopathy / chronic inflammation"),
  fold_low=(0.9, 0.75, 0.6), fold_high=(1.1, 1.25, 1.5), context=(HYDRATION,), followup=("albumin / globulin gap", "serum protein electrophoresis if globulins high"), specificity=1)

# ----------------------------- Glycemia / metabolic ------------------------ #
N("glucose", "metabolic", "mg/dL", aliases=("blood glucose", "fasting glucose", "blood sugar", "serum glucose", "plasma glucose"), alt_units=(("mmol/L", 18.0182),), plausible=(5, 1500),
  low_finding="Hypoglycemia", high_finding="Hyperglycemia",
  low_causes=("insulin or sulfonylurea excess", "fasting / poor intake", "alcohol", "adrenal or pituitary insufficiency", "severe liver disease or sepsis", "insulinoma (rare)"),
  high_causes=("diabetes mellitus", "stress / acute illness", "corticosteroids", "non-fasting sample", "pancreatic disease"),
  bands_low=((60.0, _S), (54.0, _M), (40.0, _MO), (0.0, _SV)), bands_high=((125.0, _S), (200.0, _M), (300.0, _MO)),
  context=(FASTING, DIABETES_MEDS, SYMPTOMS), followup=("repeat / point-of-care glucose now (if low)", "HbA1c", "insulin + C-peptide + ketones during hypoglycemia"), specificity=2)
N("hba1c", "diabetes and metabolic", "%", aliases=("a1c", "glycated hemoglobin", "glycosylated hemoglobin", "hemoglobin a1c"), alt_units=(("mmol/mol", 0.09148),), plausible=(2.5, 20),
  low_finding="Low HbA1c", high_finding="Chronic hyperglycemia (HbA1c above reference)",
  low_causes=("recent hemolysis or blood loss", "hemoglobin variants", "recent transfusion"), high_causes=("diabetes mellitus", "prediabetes", "iron-deficiency anemia (falsely raised)"),
  bands_high=((6.4, _S), (8.0, _M), (10.0, _MO)), fold_low=(0.9, 0.8, 0.7), low_nonspecific=True,
  context=(DIABETES_MEDS, TRANSFUSION), followup=("repeat HbA1c or fasting glucose to confirm", "hemoglobin variant screen if discordant"), specificity=2)
N("lactate", "metabolic", "mmol/L", aliases=("lactic acid", "serum lactate"), alt_units=(("mg/dL", 0.111),), plausible=(0.1, 30),
  low_finding="", high_finding="Hyperlactatemia",
  high_causes=("tissue hypoperfusion / sepsis", "seizure or intense exercise", "metformin", "liver disease", "thiamine deficiency", "ischemic bowel"),
  bands_high=((2.9, _S), (3.9, _MO), (7.0, _SV)), context=(SYMPTOMS, MEDS, Ctx("sample handling (tourniquet, delay on ice)", ("tourniquet", "on ice", "delay"), "high")),
  followup=("repeat lactate in 2 h", "blood gas with anion gap", "blood cultures if infection suspected"), specificity=1)
N("total cholesterol", "lipid", "mg/dL", aliases=("cholesterol", "cholesterol total", "tc"), alt_units=(("mmol/L", 38.67),), plausible=(30, 1200),
  low_finding="Low total cholesterol", high_finding="Hypercholesterolemia", low_causes=("malnutrition", "hyperthyroidism", "liver disease"),
  high_causes=("primary dyslipidemia", "hypothyroidism", "diabetes", "nephrotic syndrome", "high saturated-fat diet / medications"),
  bands_high=((239.0, _S), (299.0, _M), (400.0, _MO)), context=(FASTING, FAMILY_HISTORY, MEDS), followup=("full lipid panel with non-HDL-C", "TSH if lipids unexpectedly high"), specificity=1)
N("ldl cholesterol", "lipid", "mg/dL", aliases=("ldl", "ldl-c"), alt_units=(("mmol/L", 38.67),), plausible=(5, 800),
  low_finding="Low LDL-C", high_finding="Elevated LDL-C (hyper-LDL-cholesterolemia)", low_causes=("hypobetalipoproteinemia", "malnutrition", "hyperthyroidism"),
  high_causes=("familial hypercholesterolemia", "high saturated-fat diet", "hypothyroidism", "nephrotic syndrome"),
  bands_high=((159.0, _S), (189.0, _M), (250.0, _MO)), context=(FAMILY_HISTORY, AGE, MEDS), followup=("lipoprotein(a)", "secondary-cause screen (TSH, glucose, urine protein)"), specificity=1)
N("hdl cholesterol", "lipid", "mg/dL", aliases=("hdl", "hdl-c"), alt_units=(("mmol/L", 38.67),), plausible=(3, 200),
  low_finding="Low HDL-C", high_finding="High HDL-C", low_causes=("insulin resistance / metabolic syndrome", "smoking", "sedentary lifestyle", "high triglycerides", "genetic causes"),
  high_causes=("genetic or exercise-related", "alcohol use", "estrogen"),
  bands_low=((35.0, _S), (25.0, _M), (0.0, _MO)), fold_high=(1.25, 1.6, 2.0), high_nonspecific=True, context=(FAMILY_HISTORY,), followup=("full lipid panel",), specificity=1)
N("triglycerides", "lipid", "mg/dL", aliases=("tg", "triglyceride"), alt_units=(("mmol/L", 88.57),), plausible=(10, 20000),
  low_finding="Low triglycerides", high_finding="Hypertriglyceridemia", low_causes=("malnutrition", "hyperthyroidism"),
  high_causes=("insulin resistance / diabetes", "non-fasting sample", "alcohol", "obesity", "hypothyroidism", "medications"),
  bands_high=((199.0, _S), (499.0, _M), (999.0, _MO)), context=(FASTING, ALCOHOL), followup=("repeat fasting; assess pancreatitis risk if very high",), specificity=1)

# ----------------------------- Endocrine ---------------------------------- #
N("tsh", "thyroid", "mIU/L", aliases=("thyroid stimulating hormone", "thyrotropin"), alt_units=(("uIU/mL", 1.0),), plausible=(0.0, 500),
  low_finding="Suppressed TSH", high_finding="Elevated TSH",
  low_causes=("hyperthyroidism (Graves, toxic nodule, thyroiditis)", "exogenous thyroid hormone / biotin interference", "central hypothyroidism", "non-thyroidal illness", "first-trimester pregnancy"),
  high_causes=("primary hypothyroidism (e.g., Hashimoto)", "inadequate levothyroxine", "recovery from non-thyroidal illness", "TSH-secreting tumor (rare)"),
  bands_low=((0.1, _M), (0.01, _MO), (-1.0, _SV)), fold_high=(1.5, 3.0, 10.0), context=(MEDS, SUPPLEMENTS, PREGNANCY), followup=("free T4 and free T3", "TSH-receptor antibodies / TPO antibodies"), specificity=2)
N("free t4", "thyroid", "ng/dL", aliases=("ft4", "free thyroxine", "t4 free"), alt_units=(("pmol/L", 0.0777),), plausible=(0.05, 10),
  low_finding="Low free T4 (hypothyroxinemia)", high_finding="Elevated free T4 (hyperthyroxinemia)",
  low_causes=("primary hypothyroidism", "central hypothyroidism", "non-thyroidal illness"), high_causes=("hyperthyroidism", "excess levothyroxine", "thyroiditis", "heparin / assay interference"),
  fold_low=(0.9, 0.7, 0.5), fold_high=(1.25, 1.6, 2.5), context=(MEDS, SUPPLEMENTS), followup=("TSH", "free T3", "TSH-receptor antibodies"), specificity=2)
N("cortisol", "endocrine", "ug/dL", aliases=("serum cortisol", "morning cortisol"), alt_units=(("nmol/L", 0.03625),), plausible=(0.1, 200),
  low_finding="Low cortisol (possible adrenal insufficiency)", high_finding="Elevated cortisol",
  low_causes=("adrenal insufficiency", "pituitary disease", "exogenous glucocorticoid suppression"),
  high_causes=("physiologic stress / acute illness", "estrogen or oral contraceptives (raised CBG)", "Cushing syndrome", "pregnancy", "depression / alcohol"),
  fold_low=(0.8, 0.5, 0.3), fold_high=(1.25, 2.0, 4.0), context=(TIME_OF_DAY, STEROIDS, EXOGENOUS_HORMONES), followup=("1 mg overnight dexamethasone suppression or late-night salivary cortisol (if Cushing suspected)", "ACTH stimulation test (if low)"), specificity=1)
N("prolactin", "endocrine", "ng/mL", aliases=("prl",), alt_units=(("ug/L", 1.0),), plausible=(0.1, 5000),
  low_finding="Low prolactin", high_finding="Hyperprolactinemia", low_causes=("pituitary insufficiency (rare)",),
  high_causes=("pregnancy / lactation", "dopamine antagonists (antipsychotics, metoclopramide)", "prolactinoma", "hypothyroidism", "chronic kidney disease", "stress / macroprolactin"),
  fold_high=(1.25, 2.0, 5.0), fold_low=(0.7, 0.5, 0.3), context=(PREGNANCY, MEDS), followup=("repeat fasting rested sample", "TSH", "pituitary MRI if persistently >2x ULN"), specificity=1)
N("testosterone", "endocrine", "ng/dL", aliases=("total testosterone",), alt_units=(("nmol/L", 28.84),), plausible=(1, 3000),
  low_finding="Low testosterone (hypogonadism)", high_finding="Elevated testosterone", low_causes=("primary or secondary hypogonadism", "obesity / metabolic syndrome", "opioids", "acute illness"),
  high_causes=("exogenous testosterone / anabolic steroids", "PCOS or androgen-secreting tumor (in females)", "androgen-secreting adrenal tumor"),
  fold_high=(1.25, 2.0, 4.0), fold_low=(0.8, 0.6, 0.4), context=(SEX_ESSENTIAL, AGE, EXOGENOUS_HORMONES, TIME_OF_DAY), followup=("repeat morning sample", "LH, FSH, SHBG / free testosterone", "DHEA-S if adrenal source suspected"), specificity=1)
N("estradiol", "endocrine", "pg/mL", aliases=("e2", "oestradiol"), alt_units=(("pmol/L", 0.2724),), plausible=(1, 5000),
  low_finding="Low estradiol", high_finding="Elevated estradiol", low_causes=("menopause / hypogonadism", "primary ovarian insufficiency", "hypothalamic amenorrhea", "aromatase inhibitor use"),
  high_causes=("ovulatory phase / pregnancy", "estrogen therapy", "estrogen-secreting tumor (rare)", "liver disease"),
  fold_low=(0.8, 0.5, 0.3), fold_high=(1.25, 2.0, 4.0), context=(SEX_ESSENTIAL, MENSTRUAL, EXOGENOUS_HORMONES), followup=("FSH, LH", "repeat in follicular phase if cycling"), specificity=1)

# ----------------------------- Iron / vitamins / minerals ------------------ #
N("ferritin", "iron and nutrition", "ng/mL", aliases=("serum ferritin",), alt_units=(("ug/L", 1.0),), plausible=(1, 100000),
  low_finding="Low ferritin (iron deficiency)", high_finding="Hyperferritinemia",
  low_causes=("iron deficiency (blood loss, poor intake, malabsorption)",), high_causes=("acute-phase reaction / inflammation", "iron overload (hemochromatosis, transfusion)", "liver disease", "alcohol", "hemophagocytic syndromes / malignancy (very high)"),
  fold_high=(1.5, 3.0, 10.0), fold_low=(0.7, 0.4, 0.2), context=(INFLAMMATION, ALCOHOL, TRANSFUSION), followup=("transferrin saturation / TIBC", "CRP", "liver tests"), specificity=1)
N("iron", "iron and nutrition", "ug/dL", aliases=("serum iron",), alt_units=(("umol/L", 5.585),), plausible=(1, 1000),
  low_finding="Low serum iron", high_finding="Elevated serum iron", low_causes=("iron deficiency", "inflammation (functional iron deficiency)"),
  high_causes=("recent iron supplement ingestion (spurious)", "hemolysis", "iron overload / hemochromatosis", "liver cell injury", "recent transfusion"),
  fold_high=(1.25, 1.6, 2.5), fold_low=(0.8, 0.5, 0.3), context=(SUPPLEMENTS, TRANSFUSION, TIME_OF_DAY), followup=("TIBC / transferrin saturation", "ferritin"), specificity=1)
N("vitamin b12", "iron and nutrition", "pg/mL", aliases=("b12", "cobalamin", "vitamin b 12"), alt_units=(("pmol/L", 1.355), ("ng/L", 1.0)), plausible=(20, 10000),
  low_finding="Vitamin B12 deficiency", high_finding="Elevated vitamin B12",
  low_causes=("pernicious anemia / atrophic gastritis", "metformin or PPI use", "dietary insufficiency (vegan)", "ileal disease / malabsorption", "nitrous oxide exposure"),
  high_causes=("supplementation", "liver disease", "myeloproliferative neoplasm"),
  bands_low=((180.0, _S), (150.0, _M), (100.0, _MO), (0.0, _SV)), fold_high=(1.5, 3.0, 6.0), context=(MEDS, DIET, SYMPTOMS), followup=("methylmalonic acid and homocysteine", "intrinsic factor / parietal cell antibodies", "MCV and smear (megaloblastic changes)"), specificity=2)
N("folate", "iron and nutrition", "ng/mL", aliases=("folic acid", "serum folate", "vitamin b9"), alt_units=(("nmol/L", 0.4414),), plausible=(0.3, 100),
  low_finding="Folate deficiency", high_finding="Elevated folate", low_causes=("poor intake", "alcohol use", "malabsorption", "methotrexate / anticonvulsants", "pregnancy"),
  high_causes=("folic-acid supplementation or fortified intake", "B12 deficiency (methylfolate trap)", "recent sample after folate dose"), fold_low=(0.8, 0.5, 0.3), fold_high=(1.5, 2.5, 5.0), high_nonspecific=True,
  context=(SUPPLEMENTS,), followup=("B12 status", "homocysteine"), specificity=1)
N("zinc", "trace elements", "ug/dL", aliases=("serum zinc",), alt_units=(("umol/L", 6.538),), plausible=(5, 500),
  low_finding="Zinc deficiency", high_finding="Elevated zinc", low_causes=("poor intake / malnutrition", "malabsorption (celiac, IBD, bariatric surgery)", "chronic liver disease", "inflammation / hypoalbuminemia (lowers zinc)", "alcohol"),
  high_causes=("supplement excess", "contaminated sample tube"), fold_low=(0.8, 0.5, 0.3), fold_high=(1.25, 2.0, 4.0), context=(DIET, INFLAMMATION, SUPPLEMENTS), followup=("albumin", "CRP (interpretation)", "copper and ceruloplasmin"), specificity=1)
N("copper", "trace elements", "ug/dL", aliases=("serum copper",), alt_units=(("umol/L", 6.355),), plausible=(5, 500),
  low_finding="Hypocupremia (copper deficiency)", high_finding="Elevated copper",
  low_causes=("malabsorption / bariatric surgery", "zinc excess", "Wilson disease (low ceruloplasmin)", "Menkes disease (pediatric)", "malnutrition"),
  high_causes=("inflammation", "estrogen / pregnancy", "Wilson disease (total can be variable)", "biliary cholestasis"), fold_low=(0.8, 0.5, 0.3), fold_high=(1.25, 2.0, 4.0),
  context=(SUPPLEMENTS, DIET), followup=("ceruloplasmin", "zinc", "24-h urinary copper if Wilson suspected"), specificity=1)

# ----------------------------- Coagulation -------------------------------- #
N("inr", "coagulation", "ratio", aliases=("international normalized ratio",), alt_units=(("", 1.0),), plausible=(0.5, 20),
  low_finding="Low INR (below reference; usually not clinically significant)", high_finding="Prolonged INR (coagulopathy / anticoagulant effect)",
  low_causes=("normal variation", "high vitamin K intake", "hypercoagulable state (rare)"),
  high_causes=("warfarin / vitamin K antagonist", "liver synthetic dysfunction", "vitamin K deficiency", "DIC / consumptive coagulopathy", "factor deficiency or inhibitor"),
  bands_high=((1.5, _S), (2.0, _M), (3.0, _MO)), fold_low=(0.9, 0.7, 0.5), low_nonspecific=True, context=(ANTICOAG, LIVER_HISTORY, DIET), followup=("PT/aPTT mixing study", "fibrinogen, D-dimer", "liver tests"), specificity=2)
N("pt", "coagulation", "seconds", aliases=("prothrombin time", "pt seconds"), alt_units=(("s", 1.0), ("sec", 1.0)), plausible=(5, 200),
  low_finding="Shortened PT", high_finding="Prolonged PT (extrinsic/common pathway defect)",
  low_causes=("pre-analytic variation", "high factor VII activity"), high_causes=("vitamin K antagonist", "liver synthetic dysfunction", "vitamin K deficiency", "DIC", "factor VII/X/V deficiency"),
  fold_high=(1.15, 1.5, 2.5), fold_low=(0.9, 0.8, 0.6), low_nonspecific=True, context=(ANTICOAG, LIVER_HISTORY), followup=("INR", "fibrinogen, D-dimer", "mixing study"), specificity=1)
N("aptt", "coagulation", "seconds", aliases=("ptt", "activated partial thromboplastin time"), alt_units=(("s", 1.0), ("sec", 1.0)), plausible=(8, 300),
  low_finding="Shortened aPTT", high_finding="Prolonged aPTT (intrinsic pathway defect or heparin effect)",
  low_causes=("acute-phase reaction (high factor VIII / fibrinogen)", "pre-analytic activation (difficult draw)", "early DIC (rare)"),
  high_causes=("heparin", "hemophilia / factor deficiency", "lupus anticoagulant", "DIC", "liver disease"),
  fold_high=(1.2, 1.6, 2.5), fold_low=(0.9, 0.75, 0.6), low_nonspecific=True, context=(ANTICOAG, Ctx("sample collection quality (traumatic draw)", ("traumatic", "difficult draw", "clotted"), "low")), followup=("repeat on a fresh atraumatic sample", "fibrinogen, D-dimer"), specificity=1)
N("fibrinogen", "coagulation", "mg/dL", aliases=("fibrinogen level",), alt_units=(("g/L", 100.0),), plausible=(10, 1500),
  low_finding="Hypofibrinogenemia", high_finding="Elevated fibrinogen (acute-phase reactant)",
  low_causes=("DIC / consumptive coagulopathy", "severe liver disease", "acute leukemia (esp. promyelocytic) coagulopathy", "thrombolytics / L-asparaginase", "congenital (rare)"),
  high_causes=("acute inflammation / infection", "pregnancy", "malignancy", "smoking"),
  bands_low=((150.0, _S), (120.0, _M), (100.0, _MO), (0.0, _SV)), fold_high=(1.25, 1.6, 2.5), high_nonspecific=True, context=(BLEEDING, ANTICOAG), followup=("PT/INR, aPTT, D-dimer", "peripheral smear (schistocytes)", "repeat to confirm"), specificity=2)

# ----------------------------- Inflammation / cardiac ---------------------- #
N("crp", "inflammation and immune", "mg/L", aliases=("c reactive protein", "c-reactive protein"), alt_units=(("mg/dL", 10.0),), plausible=(0, 700),
  low_finding="", high_finding="Elevated CRP (systemic inflammation)",
  high_causes=("bacterial infection", "autoimmune / inflammatory disease", "tissue injury or surgery", "malignancy", "obesity (low-grade elevation)"),
  bands_high=((10.0, _S), (40.0, _M), (100.0, _MO)), context=(INFECTION, SYMPTOMS), followup=("clinical source evaluation", "repeat CRP in 24-48 h to trend"), specificity=0)
N("esr", "inflammation and immune", "mm/h", aliases=("erythrocyte sedimentation rate", "sed rate"), alt_units=(("mm/hr", 1.0),), plausible=(0, 150),
  low_finding="", high_finding="Elevated ESR (nonspecific inflammation marker)",
  high_causes=("infection", "autoimmune disease (e.g., polymyalgia rheumatica, giant cell arteritis)", "anemia", "malignancy / myeloma", "age, pregnancy"),
  fold_high=(1.5, 3.0, 5.0), high_nonspecific=True, context=(AGE, SEX), followup=("CRP", "clinical correlation"), specificity=0)
N("troponin", "cardiac biomarkers", "ng/mL", aliases=("troponin i", "troponin t", "hs troponin", "hs-troponin", "cardiac troponin", "troponin i"), alt_units=(("ug/L", 1.0), ("ng/L", 0.001)), plausible=(0, 1000),
  low_finding="", high_finding="Myocardial injury (elevated cardiac troponin)",
  high_causes=("acute myocardial infarction", "myocarditis / pericarditis", "pulmonary embolism", "heart failure, tachyarrhythmia, sepsis", "chronic kidney disease", "Takotsubo / strenuous exercise"),
  fold_high=(2.0, 5.0, 10.0), context=(CARDIAC_SYMPTOMS, ECG, RENAL), followup=("12-lead ECG now", "serial troponin at 1-3 h (delta)", "echocardiography", "creatinine / eGFR"), specificity=2)
N("bnp", "cardiac biomarkers", "pg/mL", aliases=("nt probnp", "b-type natriuretic peptide", "brain natriuretic peptide"), alt_units=(("ng/L", 1.0),), plausible=(0, 100000),
  low_finding="", high_finding="Elevated natriuretic peptide (cardiac wall stress / possible heart failure)",
  high_causes=("heart failure", "atrial fibrillation", "pulmonary hypertension / PE", "renal impairment", "age, sepsis"), fold_high=(1.5, 4.0, 10.0), context=(SYMPTOMS, RENAL, AGE), followup=("echocardiography", "creatinine / eGFR"), specificity=1)

# ----------------------------- Blood gas ---------------------------------- #
N("ph", "blood gas", "pH", aliases=("blood ph", "arterial ph", "venous ph"), alt_units=(("", 1.0),), plausible=(6.6, 7.9),
  low_finding="Acidemia", high_finding="Alkalemia",
  low_causes=("metabolic acidosis (lactic, ketoacidosis, renal failure, toxins)", "respiratory acidosis (hypoventilation)", "mixed disorder"),
  high_causes=("metabolic alkalosis (vomiting, diuretics)", "respiratory alkalosis (hyperventilation)"),
  bands_low=((7.32, _S), (7.25, _M), (7.20, _MO), (0.0, _SV)), bands_high=((7.48, _S), (7.55, _M), (7.60, _MO)),
  context=(ARTERIAL, OXYGEN), followup=("full blood gas with lactate and anion gap", "electrolytes incl. chloride"), specificity=2)
N("pco2", "blood gas", "mmHg", aliases=("pco2 arterial", "paco2", "carbon dioxide partial pressure"), alt_units=(("kPa", 7.5),), plausible=(8, 200),
  low_finding="Hypocapnia (respiratory alkalosis component)", high_finding="Hypercapnia (hypoventilation / respiratory acidosis component)",
  low_causes=("hyperventilation (pain, anxiety, hypoxemia, sepsis)", "compensation for metabolic acidosis", "pulmonary embolism"),
  high_causes=("hypoventilation (COPD, sedatives, neuromuscular weakness)", "respiratory failure", "compensation for metabolic alkalosis"),
  bands_low=((30.0, _S), (25.0, _M), (20.0, _MO), (0.0, _SV)), bands_high=((50.0, _S), (60.0, _M), (70.0, _MO)),
  context=(ARTERIAL, OXYGEN, SYMPTOMS), followup=("repeat arterial blood gas", "respiratory assessment"), specificity=2)
N("po2", "blood gas", "mmHg", aliases=("pao2", "oxygen partial pressure"), alt_units=(("kPa", 7.5),), plausible=(10, 700),
  low_finding="Hypoxemia", high_finding="Hyperoxemia", low_causes=("lung disease / V-Q mismatch", "hypoventilation", "shunt", "venous (not arterial) sample"),
  high_causes=("supplemental oxygen", "mechanical ventilation"), bands_low=((70.0, _S), (60.0, _M), (50.0, _MO), (0.0, _SV)), bands_high=((150.0, _S), (300.0, _M), (450.0, _MO)),
  high_nonspecific=True, context=(OXYGEN, ARTERIAL), followup=("SpO2 / A-a gradient interpretation",), specificity=1)
N("bicarbonate", "blood gas", "mmol/L", aliases=("hco3", "hco3-", "serum bicarbonate", "total co2"), alt_units=(("mEq/L", 1.0),), plausible=(2, 60),
  low_finding="Low bicarbonate (metabolic acidosis component)", high_finding="Elevated bicarbonate (metabolic alkalosis component)",
  low_causes=("lactic acidosis", "ketoacidosis", "renal failure / renal tubular acidosis", "diarrhea (bicarbonate loss)", "toxic ingestions", "compensation for respiratory alkalosis"),
  high_causes=("vomiting / diuretics", "compensation for chronic respiratory acidosis", "mineralocorticoid excess"),
  bands_low=((20.0, _S), (15.0, _M), (10.0, _MO), (0.0, _SV)), bands_high=((32.0, _S), (36.0, _M), (40.0, _MO)), context=(SYMPTOMS, MEDS),
  followup=("anion gap (needs chloride)", "lactate and ketones", "blood gas"), specificity=2)

# ----------------------------- Urinalysis --------------------------------- #
N("urine specific gravity", "urinalysis", "ratio", aliases=("urine sg", "specific gravity", "usg"), alt_units=(("", 1.0),), plausible=(1.000, 1.060),
  low_finding="Dilute urine (low specific gravity)", high_finding="Concentrated urine (high specific gravity)",
  low_causes=("high fluid intake", "diabetes insipidus", "renal concentrating defect"), high_causes=("dehydration", "glycosuria / proteinuria", "radiocontrast", "SIADH"),
  fold_high=(1.01, 1.02, 1.03), fold_low=(0.99, 0.98, 0.97), high_nonspecific=True, low_nonspecific=True, context=(HYDRATION,), followup=("urine osmolality",), specificity=0)
N("urine ph", "urinalysis", "pH", aliases=("urine ph", "ph urine"), alt_units=(("", 1.0),), plausible=(4.0, 9.5),
  low_finding="Aciduria (acidic urine)", high_finding="Alkaline urine", low_causes=("metabolic acidosis", "high-protein diet", "dehydration", "diabetic ketoacidosis"),
  high_causes=("urease-producing UTI", "vegetarian diet", "renal tubular acidosis", "old sample"), fold_low=(0.95, 0.85, 0.7), fold_high=(1.1, 1.2, 1.3), low_nonspecific=True, high_nonspecific=True,
  context=(), followup=("repeat on fresh sample", "urine culture if alkaline with symptoms"), specificity=0)
Q("urine protein", "urinalysis", aliases=("protein urine", "urine protein dipstick"),
  state_finding={"positive": "Proteinuria"}, state_causes=("glomerular disease / diabetic kidney disease", "urinary tract infection or fever", "orthostatic or exercise-induced proteinuria", "tubular disease, myeloma (light chains)", "hypertension"),
  context=(SYMPTOMS, HYDRATION), followup=("urine protein/creatinine or albumin/creatinine ratio", "urine microscopy", "creatinine / eGFR"))
Q("urine glucose", "urinalysis", aliases=("glucose urine", "urine glucose dipstick", "glycosuria"),
  state_finding={"positive": "Glycosuria"}, state_causes=("hyperglycemia above renal threshold (diabetes)", "SGLT2-inhibitor therapy", "renal glycosuria / proximal tubule disorders", "pregnancy"),
  context=(DIABETES_MEDS, PREGNANCY), followup=("serum glucose and HbA1c", "ketones if unwell"))
Q("urine ketones", "urinalysis", aliases=("ketones urine", "urine ketone", "ketonuria"),
  state_finding={"positive": "Ketonuria"}, state_causes=("diabetic ketoacidosis / euglycemic ketoacidosis (SGLT2 inhibitors)", "starvation or low-carbohydrate intake", "alcohol ketosis", "vomiting / pregnancy", "fever or prolonged exercise"),
  state_priority="prompt", context=(DIABETES_MEDS, ALCOHOL, SYMPTOMS), followup=("serum beta-hydroxybutyrate", "blood gas / bicarbonate / anion gap", "serum glucose"))
Q("urine blood", "urinalysis", aliases=("blood urine", "urine occult blood", "hematuria", "urine hemoglobin"),
  state_finding={"positive": "Hematuria / heme-positive urine"}, state_causes=("urinary tract infection", "kidney or ureteric stones", "glomerular disease", "urologic tumor", "menstrual contamination", "myoglobinuria / hemoglobinuria (dipstick positive without RBCs)"),
  state_priority="prompt", context=(Ctx("menstruation / catheter / recent exercise", ("menstru", "catheter", "exercise"), "both", True), SYMPTOMS), followup=("urine microscopy (RBC vs heme pigment)", "urine culture", "renal imaging if persistent"))

# ----------------------------- Microbiology / molecular -------------------- #
Q("culture", "microbiology", aliases=("microbial culture", "urine culture", "blood culture", "culture result"), expected="negative",
  state_finding={"positive": "Positive culture (microbial growth)"},
  state_causes=("true infection (bacteremia / UTI / site infection)", "contamination (esp. single skin-flora isolate)", "colonization"),
  state_priority="prompt", context=(SPECIMEN, INFECTION), followup=("organism identification and susceptibility", "Gram stain", "repeat cultures if contamination suspected", "clinical source control"))
Q("antimicrobial susceptibility", "microbiology", expected="susceptible", aliases=("susceptibility", "antibiotic susceptibility", "amr", "sensitivity"),
  state_finding={"resistant": "Antimicrobial resistance", "intermediate": "Reduced antimicrobial susceptibility"},
  state_causes=("acquired resistance (e.g., ESBL, MRSA, carbapenemase)", "prior antibiotic exposure"), state_priority="prompt",
  context=(ORGANISM, INFECTION), followup=("confirm organism/antibiotic pair", "infectious-disease review for therapy choice", "infection-control notification if multidrug-resistant"))
Q("influenza a pcr", "microbiology", expected="not detected", aliases=("influenza a", "flu a pcr", "influenza pcr"),
  state_finding={"detected": "Influenza A infection (PCR detected)"}, state_causes=("acute influenza A infection",), state_priority="prompt",
  context=(INFECTION, TRAVEL), followup=("clinical severity assessment", "antiviral decision within symptom window", "isolation per local policy"))
Q("sars cov 2 pcr", "microbiology", expected="not detected", aliases=("sars-cov-2 pcr", "covid pcr", "covid-19 pcr", "sars cov 2", "covid"),
  state_finding={"detected": "SARS-CoV-2 infection (PCR detected)"}, state_causes=("acute COVID-19", "prolonged RNA shedding after recovery (low viral load)"), state_priority="prompt",
  context=(INFECTION, TRAVEL, Ctx("Ct value / symptom onset date", ("ct value", "onset"), "high")), followup=("clinical severity assessment", "antiviral eligibility per risk factors", "isolation per local policy"))
Q("pregnancy test", "pregnancy and fertility", expected="negative", aliases=("hcg", "beta hcg", "urine pregnancy", "pregnancy test urine", "b-hcg"),
  state_finding={"positive": "Positive hCG (pregnancy or other hCG-producing state)"}, state_causes=("intrauterine or ectopic pregnancy", "gestational trophoblastic disease", "hCG-secreting tumor (incl. germ-cell tumor, also in males)", "recent hCG administration", "heterophile antibody (false positive)"),
  context=(SEX_ESSENTIAL, PREGNANCY), followup=("quantitative serum beta-hCG", "pelvic ultrasound if female of reproductive age", "testicular exam / imaging and AFP/LDH if male"))
Q("stool occult blood", "gastroenterology", aliases=("fobt", "fit", "occult blood stool", "fecal occult blood", "stool blood"),
  state_finding={"positive": "Fecal occult blood positive (possible GI bleeding)"}, state_causes=("colorectal neoplasia / polyps", "peptic ulcer or gastritis", "inflammatory bowel disease", "hemorrhoids / anal fissure", "NSAID/anticoagulant effect", "infectious colitis"),
  state_priority="prompt", context=(BLEEDING, NSAID, GI_SYMPTOMS), followup=("CBC / ferritin for iron-deficiency anemia", "GI endoscopy referral (colonoscopy +/- upper endoscopy)"))
N("stool calprotectin", "gastroenterology", "ug/g", aliases=("fecal calprotectin", "calprotectin"), alt_units=(("mg/kg", 1.0),), plausible=(0, 10000),
  low_finding="", high_finding="Elevated fecal calprotectin (intestinal inflammation)",
  high_causes=("inflammatory bowel disease (Crohn / ulcerative colitis)", "infectious colitis", "NSAID enteropathy", "colorectal neoplasia", "PPI use (mild)"),
  bands_high=((200.0, _S), (500.0, _M), (1000.0, _MO)), context=(GI_SYMPTOMS, NSAID), followup=("stool infection panel (C. difficile, enteric pathogens)", "gastroenterology review / endoscopy"), specificity=1)

# ----------------------------- Tumor markers / drugs ----------------------- #
N("psa", "tumor markers", "ng/mL", aliases=("prostate specific antigen", "total psa"), alt_units=(("ug/L", 1.0),), plausible=(0, 10000),
  low_finding="", high_finding="Elevated PSA", high_causes=("benign prostatic hyperplasia", "prostatitis / urinary tract infection", "recent ejaculation or instrumentation", "prostate cancer"),
  fold_high=(1.25, 2.5, 5.0), context=(SEX_ESSENTIAL, AGE, UROLOGIC), followup=("repeat PSA in 6-8 weeks after excluding infection/instrumentation", "free/total PSA ratio", "urology review / MRI if persistent"), specificity=1)
N("ca 125", "tumor markers", "U/mL", aliases=("ca-125", "ca125", "cancer antigen 125"), alt_units=(("kU/L", 1.0),), plausible=(0, 100000),
  low_finding="", high_finding="Elevated CA-125", high_causes=("benign gynecologic conditions (endometriosis, fibroids, menstruation, pregnancy)", "ovarian / peritoneal malignancy", "ascites, liver cirrhosis, heart failure", "pleural / peritoneal inflammation"),
  fold_high=(1.25, 3.0, 10.0), high_nonspecific=True, context=(SEX_ESSENTIAL, MENSTRUAL, SYMPTOMS), followup=("pelvic ultrasound", "HE4 / risk-of-malignancy index if ovarian concern"), specificity=0)
N("blood ethanol", "toxicology", "mg/dL", aliases=("ethanol", "alcohol level", "serum ethanol", "blood alcohol"), alt_units=(("mmol/L", 4.607), ("g/L", 100.0)), plausible=(0, 1000),
  low_finding="", high_finding="Ethanol detected",
  high_causes=("recent alcohol ingestion", "ethanol-containing products / sanitizer ingestion", "in-vitro fermentation (rare)"), bands_high=((50.0, _S), (150.0, _M), (300.0, _MO)),
  context=(ALCOHOL, SYMPTOMS), followup=("clinical assessment of intoxication / withdrawal risk", "osmolar gap if toxic alcohol ingestion suspected"), specificity=1)
N("digoxin level", "toxicology", "ng/mL", aliases=("digoxin", "serum digoxin"), alt_units=(("ug/L", 1.0), ("nmol/L", 0.781)), plausible=(0, 15),
  low_finding="Undetectable / subtherapeutic digoxin level", high_finding="Elevated digoxin level (possible toxicity)",
  low_causes=("not taking digoxin", "non-adherence", "sample drawn long after the dose or <6 h after the dose (timing)", "dose too low"),
  high_causes=("accumulation with renal impairment", "interacting drugs (amiodarone, verapamil, clarithromycin)", "hypokalemia increases toxicity", "overdose"),
  bands_high=((2.0, _M), (2.5, _MO)), fold_low=(0.8, 0.5, 0.2), low_nonspecific=True, context=(DIGOXIN_USE, LAST_DOSE, RENAL), followup=("potassium / magnesium / creatinine", "ECG if high"), specificity=1)

# ----------------------------- Body fluids -------------------------------- #
N("csf protein", "body fluids", "mg/dL", aliases=("csf total protein", "cerebrospinal fluid protein"), alt_units=(("g/L", 100.0),), plausible=(1, 5000),
  low_finding="Low CSF protein", high_finding="Elevated CSF protein",
  low_causes=("CSF leak / high-volume tap", "idiopathic intracranial hypertension", "rapid CSF turnover"), high_causes=("bacterial/viral/fungal meningitis", "Guillain-Barre / CIDP (albuminocytologic dissociation)", "blood contamination (traumatic tap)", "tumor or obstruction"),
  fold_low=(0.8, 0.5, 0.3), fold_high=(1.5, 3.0, 10.0), low_nonspecific=True, context=(TRAUMATIC_TAP, SAMPLE_PAIR), followup=("CSF cell count/differential, Gram stain, culture", "CSF-serum albumin or glucose pairing"), specificity=1)
N("csf glucose", "body fluids", "mg/dL", aliases=("cerebrospinal fluid glucose",), alt_units=(("mmol/L", 18.0182),), plausible=(1, 600),
  low_finding="Hypoglycorrhachia (low CSF glucose)", high_finding="Elevated CSF glucose",
  low_causes=("bacterial / tuberculous / fungal meningitis", "subarachnoid hemorrhage", "carcinomatous meningitis", "systemic hypoglycemia"),
  high_causes=("systemic hyperglycemia before lumbar puncture", "sample pairing / timing mismatch"), fold_low=(0.8, 0.5, 0.3), fold_high=(1.25, 2.0, 4.0), high_nonspecific=True,
  context=(SAMPLE_PAIR, TRAUMATIC_TAP), followup=("paired serum glucose drawn within 1 h (CSF:serum ratio, normally ~0.6)",), specificity=1)
N("csf cell count", "body fluids", "cells/uL", aliases=("csf wbc", "csf white cells", "cerebrospinal fluid cell count"), alt_units=(("/uL", 1.0), ("cells/mm3", 1.0), ("/mm3", 1.0)), plausible=(0, 100000),
  low_finding="", high_finding="CSF pleocytosis",
  high_causes=("meningitis / encephalitis (bacterial, viral, fungal)", "traumatic tap (blood contamination)", "autoimmune or demyelinating disease", "recent seizure, malignancy"),
  bands_high=((10.0, _S), (100.0, _M), (500.0, _MO)), context=(TRAUMATIC_TAP, SYMPTOMS), followup=("cell differential", "Gram stain / culture / viral PCR", "CSF RBC count (traumatic tap correction)"), specificity=1)
N("pleural fluid protein", "body fluids", "g/dL", aliases=("pleural protein",), alt_units=(("g/L", 0.1),), plausible=(0, 12),
  low_finding="Low pleural fluid protein", high_finding="Pleural fluid protein in exudative range",
  low_causes=("transudate (heart failure, cirrhosis, nephrotic syndrome)",), high_causes=("parapneumonic effusion / empyema", "malignant effusion", "pulmonary embolism", "tuberculosis", "inflammatory disease"),
  fold_high=(1.25, 2.0, 4.0), fold_low=(0.8, 0.5, 0.3), context=(LIGHTS, SYMPTOMS), followup=("pleural LDH, serum protein and LDH for Light's criteria", "pleural pH, glucose, cell count, cytology, culture"), specificity=1)
N("ascitic fluid albumin", "body fluids", "g/dL", aliases=("ascites albumin", "peritoneal fluid albumin"), alt_units=(("g/L", 0.1),), plausible=(0, 6),
  low_finding="Low ascitic fluid albumin", high_finding="Elevated ascitic fluid albumin",
  low_causes=("portal-hypertensive ascites (cirrhosis) when SAAG >= 1.1",), high_causes=("non-portal-hypertensive ascites (peritoneal malignancy, TB) when SAAG < 1.1", "nephrotic syndrome", "pancreatic ascites"),
  fold_high=(1.25, 2.0, 4.0), fold_low=(0.8, 0.5, 0.3), context=(Ctx("same-day serum albumin (for SAAG)", ("serum albumin", "saag"), "both", True), SYMPTOMS), followup=("calculate SAAG = serum albumin - ascitic albumin", "cell count / culture (SBP), cytology"), specificity=1)
N("synovial fluid wbc", "body fluids", "cells/uL", aliases=("synovial wbc", "joint fluid wbc"), alt_units=(("/uL", 1.0), ("cells/mm3", 1.0)), plausible=(0, 500000),
  low_finding="", high_finding="Raised synovial fluid WBC",
  high_causes=("inflammatory arthritis (gout, pseudogout, RA, spondyloarthropathy)", "septic arthritis (especially >50,000/uL)", "reactive arthritis", "osteoarthritis / trauma (usually <2,000/uL)"),
  bands_high=((2000.0, _S), (20000.0, _M), (50000.0, _MO)), context=(FLUID_CRYSTALS, SYMPTOMS), followup=("crystal analysis, Gram stain, culture", "differential (neutrophil %)"), specificity=1)

# ----------------------------- Genetic / immunohematology ------------------- #
Q("hla b27", "immunology and genetics", aliases=("hla-b27", "hlab27"), state_finding={"positive": "HLA-B27 positive (risk marker for axial spondyloarthritis / uveitis)"},
  state_causes=("associated with ankylosing spondylitis / axial spondyloarthritis, acute anterior uveitis, reactive arthritis", "present in ~6-8% of healthy people of European ancestry"),
  context=(SYMPTOMS, Ctx("inflammatory back pain / eye symptoms / family history", ("back pain", "uveitis", "eye", "family history"), "high", True)), followup=("clinical evaluation for inflammatory back pain", "sacroiliac MRI if symptomatic", "rheumatology review if symptomatic"))
Q("apoe genotype", "immunology and genetics", expected="not detected", aliases=("apoe", "apoe4"), state_finding={"detected": "APOE variant reported (genotype not specified)"},
  state_causes=("APOE e4 is a susceptibility factor for late-onset Alzheimer disease and cardiovascular risk (not diagnostic)", "APOE e2/e2 is associated with type III hyperlipoproteinemia"),
  context=(Ctx("specific APOE genotype (e2/e3/e4 allele combination)", ("e2", "e3", "e4", "genotype", "allele"), "high", True), FAMILY_HISTORY), followup=("report the specific genotype", "genetic counseling before result disclosure"))
_add(TestProfile(name="abo blood group", category="immunohematology", kind="informational", aliases=("abo", "blood group", "blood type"),
                 note="ABO blood group is a patient characteristic; there is no normal or abnormal value. Confirm against prior transfusion-service records."))
_add(TestProfile(name="rhd", category="immunohematology", kind="informational", aliases=("rh d", "rh factor", "rh", "rhd type"),
                 note="RhD status is a patient characteristic, not an abnormality. RhD-negative status matters for transfusion and (in pregnancy) anti-D prophylaxis."))
N("hemoglobin electrophoresis hba", "hematology", "%", aliases=("hba", "hemoglobin a", "hb a", "hba percent"), plausible=(0, 100),
  low_finding="Reduced HbA fraction (possible hemoglobin variant / thalassemia pattern)", high_finding="Elevated HbA fraction",
  low_causes=("beta-thalassemia", "hemoglobin variants (HbS, HbC, HbE) displacing HbA", "recent transfusion"), high_causes=("normal adult pattern; values above ~98% are not expected",),
  fold_low=(0.97, 0.9, 0.8), fold_high=(1.02, 1.05, 1.1), high_nonspecific=True, followup=("quantify HbA2 and HbF", "repeat electrophoresis / HPLC"), specificity=1)

# --------------------------------------------------------------------------- #
# Lookup helpers
# --------------------------------------------------------------------------- #
def _norm(name: str) -> str:
    return " ".join(name.strip().casefold().replace("_", " ").replace("-", " ").split())


_INDEX: dict[str, TestProfile] = {}
for _p in _PROFILES.values():
    for _alias in (_p.name, *_p.aliases):
        _INDEX[_norm(_alias)] = _p


def get_profile(name: str) -> TestProfile | None:
    return _INDEX.get(_norm(name))


def all_profiles() -> list[TestProfile]:
    return list(_PROFILES.values())


def to_canonical(profile: TestProfile | None, value: float, unit: str | None) -> tuple[float, bool]:
    """Return (value in canonical unit, unit_verified)."""
    if profile is None or profile.unit is None:
        return value, False
    factor = profile.factor(unit)
    if factor is None:
        return value, False
    return value * factor, True


# --------------------------------------------------------------------------- #
# Categorical state normalisation
# --------------------------------------------------------------------------- #
_STATE_ALIASES = {
    "positive": "positive", "pos": "positive", "reactive": "positive", "+": "positive", "yes": "positive", "growth": "positive", "growth detected": "positive",
    "negative": "negative", "neg": "negative", "non reactive": "negative", "nonreactive": "negative", "no growth": "negative", "none": "negative", "nil": "negative", "-": "negative",
    "detected": "detected", "not detected": "not detected", "undetected": "not detected", "not detect": "not detected",
    "present": "present", "absent": "absent", "none seen": "absent",
    "resistant": "resistant", "r": "resistant", "susceptible": "susceptible", "sensitive": "susceptible", "s": "susceptible",
    "intermediate": "intermediate", "i": "intermediate", "trace": "trace",
}


def normalize_state(value: Any) -> str:
    text = " ".join(str(value).strip().casefold().replace("_", " ").split())
    if text in _STATE_ALIASES:
        return _STATE_ALIASES[text]
    if re.fullmatch(r"[1-4]\+", text):
        return "positive"
    return text
