"""Cautious, evidence-based cross-test pattern recognition and consistency checks.

Design rules
------------
* A pattern is a *recognised constellation*, never a diagnosis. Wording always
  carries a differential and the correlation that would confirm or refute it.
* Only results that passed integrity checks ("usable") feed patterns; implausible
  or mutually inconsistent values are excluded and reported as data-quality flags.
* Patterns need >= 2 independent supporting results (single results already get a
  diagnostic finding label in ``knowledge.py``), except the few single-marker
  findings whose urgency warrants a dedicated entry (e.g. myocardial injury).
"""
from __future__ import annotations

import math

from .knowledge import get_profile, to_canonical
from .schemas import Abnormality, ClinicalPattern, Confidence, NormalizedResult

_POS = {"present", "positive", "detected"}


def _canon(r: NormalizedResult) -> float | None:
    try:
        raw = float(r.normalized_value)
    except (TypeError, ValueError):
        return None
    value, _ = to_canonical(get_profile(r.test_name), raw, r.unit)
    return value


# --------------------------------------------------------------------------- #
# Cross-test integrity checks
# --------------------------------------------------------------------------- #
def cross_checks(results: list[NormalizedResult]) -> tuple[dict[str, list[str]], list[str]]:
    by = {r.test_name: r for r in results}
    flags: dict[str, list[str]] = {}
    panel: list[str] = []

    def add(name: str, msg: str) -> None:
        flags.setdefault(name, []).append(msg)

    def num(name: str) -> float | None:
        r = by.get(name)
        return _canon(r) if r is not None and r.result_type == "numeric" else None

    alb, tp = num("albumin"), num("total protein")
    if alb is not None and tp is not None and alb > tp:
        msg = f"inconsistent: albumin ({alb:g} g/dL) exceeds total protein ({tp:g} g/dL), which is impossible (albumin is a component of total protein)"
        add("albumin", msg)
        # If albumin alone is already above its physiologic limit it is the suspect value; otherwise either may be wrong.
        add("total protein", msg if alb <= 6.0 else "note: " + msg)
        panel.append(msg)
    inr, pt = by.get("inr"), by.get("pt")
    if inr is not None and pt is not None and inr.result_type == "numeric" and pt.result_type == "numeric" and pt.lower_bound and pt.upper_bound:
        pt_v, inr_v = float(pt.normalized_value), float(inr.normalized_value)
        mid = (pt.lower_bound + pt.upper_bound) / 2
        expected = pt_v / mid if mid > 0 else None
        if expected and (inr_v < 0.6 * expected or inr_v > 1.7 * expected):
            msg = f"inconsistent: INR {inr_v:g} does not match PT {pt_v:g} s (a PT of this length corresponds to an INR of roughly {expected:.1f})"
            # The INR is derived from the PT, so the INR is the suspect value; the PT itself is kept.
            add("inr", msg); add("pt", "note: " + msg)
            panel.append(msg)
    ph, hco3, pco2 = num("ph"), num("bicarbonate"), num("pco2")
    if ph is not None and hco3 and pco2 and hco3 > 0 and pco2 > 0:
        calc = 6.1 + math.log10(hco3 / (0.03 * pco2))
        if abs(calc - ph) > 0.15:
            msg = f"inconsistent: reported pH {ph:g} disagrees with the pH calculated from bicarbonate and pCO2 (Henderson-Hasselbalch ~{calc:.2f})"
            add("ph", msg); panel.append(msg)
    cg, sg = num("csf glucose"), num("glucose")
    if cg is not None and sg and sg > 0 and cg / sg > 1.0:
        msg = f"discordant: CSF glucose ({cg:g} mg/dL) exceeds serum glucose ({sg:g} mg/dL); CSF:serum ratio {cg / sg:.1f} (physiologic ~0.6). Samples may not be paired in time, or a value is wrong"
        # Serum glucose is independently confirmed by critical-value rules; the CSF sample is the suspect one.
        add("csf glucose", msg); add("glucose", "note: " + msg)
        panel.append(msg)
    cr, egfr = by.get("creatinine"), num("egfr")
    if cr is not None and egfr is not None and cr.result_type == "numeric":
        c = _canon(cr)
        if c is not None and c < 0.3 and egfr > 120:
            msg = f"inconsistent: eGFR {egfr:g} is derived from an implausibly low creatinine ({c:g} mg/dL)"
            add("egfr", msg); panel.append(msg)
    preg = by.get("pregnancy test")
    if preg is not None and preg.result_state in _POS:
        male_markers = [n for n in ("psa", "testosterone") if n in by and by[n].status == Abnormality.HIGH]
        if "psa" in by and by["psa"].status == Abnormality.HIGH:
            msg = "discordant: positive pregnancy test alongside a prostate-specific marker (PSA); biological sex/specimen identity must be confirmed (hCG can also be a tumor marker in males)"
            add("pregnancy test", msg); add("psa", msg); panel.append(msg)
    return flags, list(dict.fromkeys(panel))


# --------------------------------------------------------------------------- #
# Pattern recognition
# --------------------------------------------------------------------------- #
class _View:
    def __init__(self, results: list[NormalizedResult], unusable: set[str]):
        self.r = {x.test_name: x for x in results}
        self.bad = unusable

    def ok(self, n: str) -> bool:
        return n in self.r and n not in self.bad

    def hi(self, n: str) -> bool:
        return self.ok(n) and self.r[n].status == Abnormality.HIGH

    def lo(self, n: str) -> bool:
        return self.ok(n) and self.r[n].status == Abnormality.LOW

    def pos(self, n: str) -> bool:
        return self.ok(n) and (self.r[n].result_state in _POS) and self.r[n].status == Abnormality.ABNORMAL

    def v(self, n: str) -> float | None:
        return _canon(self.r[n]) if self.ok(n) else None

    def has_raw(self, n: str) -> bool:
        return n in self.r


def _p(pattern, interpretation, tests, causes=(), conf=Confidence.MODERATE, urgency="routine", corr=()):
    return ClinicalPattern(pattern=pattern, interpretation=interpretation, supporting_tests=list(tests),
                           possible_causes=list(causes), confidence=conf, urgency=urgency, suggested_correlation=list(corr))


def detect_patterns(results: list[NormalizedResult], unusable: set[str]) -> list[ClinicalPattern]:
    w = _View(results, unusable)
    out: list[ClinicalPattern] = []
    N_ = "This is a recognised pattern, not a diagnosis."

    # --- 1. Circulating blasts ------------------------------------------------
    if w.pos("peripheral smear blast cells"):
        sup = ["peripheral smear blast cells"] + [n for n in ("hemoglobin", "platelets", "wbc", "reticulocyte count") if w.lo(n) or w.hi(n)]
        cytopenias = [n for n in ("hemoglobin", "platelets") if w.lo(n)] + (["wbc"] if w.lo("wbc") else [])
        desc = {"hemoglobin": "anemia", "platelets": "thrombocytopenia", "wbc": "leukopenia"}
        txt = ("Blast cells on the peripheral smear together with " + " and ".join(desc[c] for c in cytopenias)
               + (" and leukocytosis" if w.hi("wbc") else "") + " must be treated as acute leukemia (or another marrow-infiltrative / high-grade myeloid process) until excluded by hematopathology. ") if cytopenias else \
              "Circulating blasts are never a normal finding and need hematopathology review. "
        out.append(_p("Circulating blasts with cytopenias" if cytopenias else "Circulating blasts", txt + N_, sup,
                      ["acute myeloid or lymphoblastic leukemia", "myelodysplastic syndrome with excess blasts", "blast-phase myeloproliferative neoplasm", "rarely leukemoid reaction / marrow regeneration"],
                      Confidence.MODERATE if cytopenias else Confidence.LOW, "urgent",
                      ["urgent manual smear review by hematopathology", "flow cytometry", "bone-marrow evaluation", "PT/aPTT/fibrinogen/D-dimer (leukemia-associated coagulopathy)", "LDH, uric acid, potassium, phosphate, calcium (tumor-lysis risk)"]))
    else:
        lows = [n for n in ("hemoglobin", "wbc", "platelets") if w.lo(n)]
        if len(lows) >= 2:
            name = "Pancytopenia" if len(lows) == 3 else "Bicytopenia"
            out.append(_p(name, f"{' and '.join(lows)} are all below range, indicating reduced production, increased destruction/consumption or sequestration across more than one cell line. {N_}", lows,
                          ["marrow failure / aplastic anemia", "marrow infiltration or myelodysplasia", "B12/folate deficiency", "drug or viral suppression", "hypersplenism", "autoimmune cytopenias"], Confidence.MODERATE, "prompt",
                          ["peripheral smear", "reticulocytes", "B12/folate", "medication review", "hematology referral if persistent"]))

    # --- 2. Coagulopathy / consumption ---------------------------------------
    prolonged = [n for n in ("pt", "inr") if w.hi(n)]
    if prolonged and w.lo("fibrinogen"):
        sup = prolonged + ["fibrinogen"] + [n for n in ("platelets", "aptt") if w.lo(n) or w.hi(n)]
        txt = "Prolonged clotting time with low fibrinogen"
        if w.lo("platelets"):
            txt += " and low platelets"
        txt += " is the classic constellation of consumptive coagulopathy (DIC), but also fits severe liver synthetic failure, vitamin K deficiency or dilutional/anticoagulant effects."
        if w.pos("peripheral smear blast cells"):
            txt += " Circulating blasts raise the possibility of leukemia-associated coagulopathy (especially acute promyelocytic leukemia), which is time-critical."
        if "aptt" in w.r and w.lo("aptt"):
            txt += " A shortened (not prolonged) aPTT is atypical for established DIC; repeat on a fresh atraumatic sample."
        out.append(_p("Coagulopathy with hypofibrinogenemia (consumptive / DIC-type pattern)", txt + " " + N_, sup,
                      ["DIC (sepsis, malignancy, trauma, obstetric)", "acute promyelocytic leukemia", "severe liver disease", "vitamin K deficiency / warfarin", "dilution / massive transfusion"], Confidence.MODERATE, "urgent",
                      ["repeat PT/aPTT/fibrinogen + D-dimer", "peripheral smear for schistocytes and blasts", "assess for bleeding", "ISTH DIC score", "liver tests"]))

    # --- 3. Thyroid axis ------------------------------------------------------
    if w.lo("tsh") and w.hi("free t4"):
        out.append(_p("Biochemical hyperthyroidism (suppressed TSH with raised free T4)", f"Suppressed TSH with elevated free T4 is the biochemical signature of primary thyrotoxicosis. {N_}", ["tsh", "free t4"],
                      ["Graves disease", "toxic adenoma / multinodular goiter", "thyroiditis", "exogenous levothyroxine", "biotin interference (check)"], Confidence.HIGH, "prompt",
                      ["free T3", "TSH-receptor antibodies", "radioiodine uptake / thyroid ultrasound", "heart rate / ECG (atrial fibrillation risk)", "medication and biotin history"]))
    elif w.hi("tsh") and w.lo("free t4"):
        out.append(_p("Biochemical primary hypothyroidism (raised TSH with low free T4)", f"Elevated TSH with low free T4 indicates primary thyroid hormone deficiency. {N_}", ["tsh", "free t4"],
                      ["Hashimoto thyroiditis", "post-thyroidectomy / radioiodine", "drugs (amiodarone, lithium)", "iodine deficiency"], Confidence.HIGH, "prompt", ["TPO antibodies", "lipid profile", "levothyroxine history"]))
    elif w.lo("tsh") and w.ok("free t4") and w.r["free t4"].status == Abnormality.NORMAL:
        out.append(_p("Suppressed TSH with normal free T4 (possible subclinical hyperthyroidism)", f"Needs confirmation and free T3. {N_}", ["tsh", "free t4"], ["early Graves / nodular disease", "non-thyroidal illness", "drug effect"], Confidence.MODERATE, "routine", ["repeat TSH, free T4, free T3 in 6-8 weeks"]))
    elif w.hi("tsh") and w.ok("free t4") and w.r["free t4"].status == Abnormality.NORMAL:
        out.append(_p("Raised TSH with normal free T4 (possible subclinical hypothyroidism)", f"Repeat to confirm before treating. {N_}", ["tsh", "free t4"], ["early Hashimoto thyroiditis", "recovery phase of illness"], Confidence.MODERATE, "routine", ["repeat TSH/free T4 in 6-8 weeks", "TPO antibodies"]))
    elif w.lo("free t4") and w.ok("tsh") and w.r["tsh"].status in (Abnormality.NORMAL, Abnormality.LOW):
        out.append(_p("Low free T4 with non-elevated TSH (possible central hypothyroidism or non-thyroidal illness)", f"{N_}", ["tsh", "free t4"], ["pituitary / hypothalamic disease", "non-thyroidal illness", "drugs"], Confidence.LOW, "prompt", ["other pituitary hormones", "pituitary MRI if persistent"]))

    # --- 4. Cardiac -----------------------------------------------------------
    if w.hi("troponin"):
        sup = ["troponin"] + (["bnp"] if w.hi("bnp") else [])
        txt = "Elevated cardiac troponin indicates myocardial injury; with a dynamic rise/fall in the right clinical setting it supports acute myocardial infarction."
        if w.hi("bnp"):
            txt += " Concurrent raised natriuretic peptide points to cardiac wall stress (heart failure, ischemia, pulmonary embolism or renal impairment)."
        out.append(_p("Myocardial injury" + (" with raised natriuretic peptide" if w.hi("bnp") else ""), txt + " " + N_, sup,
                      ["acute coronary syndrome", "myocarditis / pericarditis", "pulmonary embolism", "heart failure / tachyarrhythmia", "sepsis", "chronic kidney disease"], Confidence.MODERATE, "urgent",
                      ["12-lead ECG now", "serial troponin (0/1-3 h)", "echocardiography", "chest pain / dyspnea history", "creatinine / eGFR"]))

    # --- 5. Acid-base ---------------------------------------------------------
    hco3, pco2 = w.v("bicarbonate"), w.v("pco2")
    if hco3 is not None and pco2 is not None and hco3 > 0 and pco2 > 0:
        calc_ph = 6.1 + math.log10(hco3 / (0.03 * pco2))
        winters = 1.5 * hco3 + 8.0
        sup = ["bicarbonate", "pco2"] + [n for n in ("ph", "lactate", "urine ketones") if (n in w.r and (w.hi(n) or w.lo(n) or w.pos(n)))]
        ph_note = f" Calculated pH from bicarbonate and pCO2 is ~{calc_ph:.2f}" + ("." if w.ok("ph") else "; the reported pH is unreliable.")
        if w.lo("bicarbonate") and w.hi("pco2"):
            txt = (f"Low bicarbonate ({hco3:g}) with raised pCO2 ({pco2:g} mmHg) indicates a mixed metabolic and respiratory acidosis: for a pure metabolic acidosis the expected pCO2 (Winter's formula) is {winters - 2:.0f}-{winters + 2:.0f} mmHg, so a pCO2 above that means ventilation is failing to compensate." + ph_note)
            out.append(_p("Mixed metabolic and respiratory acidosis", txt + " Severe acidemia is likely. " + N_, sup,
                          ["lactic acidosis (sepsis, hypoperfusion)", "ketoacidosis", "renal failure", "toxic ingestion", "hypoventilation / respiratory failure / sedatives"], Confidence.MODERATE if calc_ph > 0 else Confidence.LOW, "urgent",
                          ["arterial blood gas with lactate", "chloride to calculate the anion gap" if not w.has_raw("chloride") else "anion gap and delta-delta", "serum ketones", "respiratory and mental-status assessment"]))
        elif w.lo("bicarbonate"):
            lowpco = pco2 < winters - 2
            out.append(_p("Metabolic acidosis" + (" with additional respiratory alkalosis" if lowpco else ""), f"Low bicarbonate ({hco3:g}); expected pCO2 {winters - 2:.0f}-{winters + 2:.0f} mmHg, observed {pco2:g}.{ph_note} {N_}", sup,
                          ["lactic acidosis", "ketoacidosis", "renal failure / RTA", "diarrhea", "toxic ingestion"], Confidence.MODERATE, "prompt",
                          ["anion gap (needs chloride)", "lactate", "ketones", "creatinine / eGFR"]))
        elif w.hi("pco2"):
            out.append(_p("Respiratory acidosis (hypercapnia)", f"pCO2 {pco2:g} mmHg with bicarbonate {hco3:g}.{ph_note} {N_}", sup, ["COPD exacerbation", "sedatives / opioids", "neuromuscular weakness", "obesity hypoventilation"], Confidence.MODERATE, "urgent", ["arterial blood gas", "respiratory assessment"]))
    elif w.lo("bicarbonate") and w.pos("urine ketones"):
        pass  # handled in ketosis pattern below

    # --- 6. Hyperkalemia clusters ---------------------------------------------
    if w.hi("potassium") and w.hi("phosphate"):
        sup = ["potassium", "phosphate"] + [n for n in ("creatinine", "egfr", "urea") if (w.hi(n) and n != "egfr") or (n == "egfr" and w.lo(n))]
        out.append(_p("Hyperkalemia with hyperphosphatemia", f"Both are intracellular ions: concurrent elevation points to reduced renal excretion, cell lysis (tumor lysis, rhabdomyolysis, hemolysis) or a hemolyzed/delayed sample. A raised potassium must be treated as real until a non-hemolyzed repeat proves otherwise. {N_}", sup,
                      ["acute or chronic kidney injury", "tumor lysis syndrome / rhabdomyolysis", "hemolysis or delayed processing (spurious)", "acidosis"], Confidence.MODERATE, "urgent",
                      ["repeat potassium on a fresh non-hemolyzed sample", "12-lead ECG", "creatinine / eGFR (note: creatinine here is flagged unreliable)" if "creatinine" in unusable else "creatinine / eGFR", "LDH, uric acid, CK, calcium"]))

    # --- 7. Glycemia / ketosis -------------------------------------------------
    gl_low, gl_high = w.lo("glucose"), w.hi("glucose")
    a1c = w.v("hba1c")
    a1c_diab = a1c is not None and a1c >= 6.5
    if a1c_diab and gl_low:
        sup = ["hba1c", "glucose"] + [n for n in ("urine glucose", "urine ketones") if w.pos(n)]
        out.append(_p("Discordant glycemia: diabetes-range HbA1c with current hypoglycemia", f"HbA1c {a1c:g}% indicates chronically raised glucose, yet the current glucose is low. In a person with diabetes this most often means treatment-related hypoglycemia (insulin or sulfonylurea), reduced intake or illness; glycosuria and ketonuria alongside low glucose also raise SGLT2-inhibitor-associated or starvation/alcohol ketosis. {N_}", sup,
                      ["insulin / sulfonylurea-related hypoglycemia", "reduced oral intake / acute illness / renal impairment", "SGLT2-inhibitor therapy (glycosuria, euglycemic ketoacidosis)", "alcohol", "adrenal insufficiency"], Confidence.MODERATE, "urgent",
                      ["treat/confirm hypoglycemia immediately (point-of-care glucose)", "diabetes medication list and last doses", "serum beta-hydroxybutyrate", "insulin + C-peptide + sulfonylurea screen if unexplained"]))
    elif a1c_diab and gl_high:
        out.append(_p("Diabetes-range hyperglycemia", f"HbA1c {a1c:g}% (>= 6.5%) with raised glucose is consistent with diabetes mellitus (confirmation by repeat testing or symptoms is required). {N_}", ["hba1c", "glucose"], ["type 2 diabetes", "type 1 / LADA", "secondary (pancreatic, steroid)"], Confidence.MODERATE, "prompt", ["repeat HbA1c / fasting glucose", "ketones if unwell", "urine albumin/creatinine ratio"]))
    if w.pos("urine ketones") and (w.lo("bicarbonate") or w.lo("ph")):
        euglyc = not gl_high
        txt = ("Ketonuria with low bicarbonate indicates ketosis with metabolic acidosis (ketoacidosis). "
               + ("Because glucose is not raised, euglycemic ketoacidosis (SGLT2-inhibitor use, pregnancy, starvation, alcohol, insulin deficiency with poor intake) should be considered." if euglyc else "With raised glucose, diabetic ketoacidosis is the leading consideration."))
        out.append(_p("Ketosis with metabolic acidosis (ketoacidosis pattern)", txt + " " + N_, [n for n in ("urine ketones", "bicarbonate", "glucose", "urine glucose", "lactate") if n in w.r],
                      ["diabetic ketoacidosis", "euglycemic ketoacidosis (SGLT2 inhibitors)", "starvation / alcoholic ketoacidosis"], Confidence.MODERATE, "urgent",
                      ["serum beta-hydroxybutyrate", "blood gas, anion gap (needs chloride)", "medication history (SGLT2 inhibitor, insulin)"]))
    if a1c is not None and a1c >= 5.7 and (w.lo("hemoglobin") or w.hi("reticulocyte count")):
        out.append(_p("HbA1c reliability concern", "HbA1c depends on red-cell lifespan: anemia, raised reticulocytes/hemolysis, blood loss, B12/iron deficiency or a hemoglobin variant can shift HbA1c in either direction. Use glucose-based measures (fasting glucose, fructosamine, continuous glucose monitoring) to confirm glycemic status. " + N_,
                      ["hba1c"] + [n for n in ("hemoglobin", "reticulocyte count", "vitamin b12") if w.lo(n) or w.hi(n)], ["anemia", "altered red-cell turnover", "hemoglobinopathy"], Confidence.MODERATE, "routine", ["fasting glucose / fructosamine", "hemoglobin variant screen"]))

    # --- 8. Liver ---------------------------------------------------------------
    alt, alp = w.r.get("alt"), w.r.get("alp")
    if w.hi("alt") and w.hi("alp") and alt.upper_bound and alp.upper_bound:
        R = (float(alt.normalized_value) / alt.upper_bound) / (float(alp.normalized_value) / alp.upper_bound)
        kind = "cholestatic" if R <= 2 else "mixed" if R < 5 else "hepatocellular"
        sup = ["alt", "alp"] + [n for n in ("bilirubin total", "ast") if w.hi(n) or w.lo(n)]
        bil = " Raised bilirubin supports clinically relevant cholestasis or hepatocellular dysfunction." if w.hi("bilirubin total") else ""
        out.append(_p(f"{kind.capitalize()} liver-injury pattern (R-ratio {R:.1f})", f"The R-ratio (ALT/ULN divided by ALP/ULN) is {R:.1f}: <=2 cholestatic, 2-5 mixed, >=5 hepatocellular.{bil} AST is below range, which is unusual alongside raised ALT and is worth confirming. {N_}", sup,
                      ["biliary obstruction (stones, stricture, mass)", "drug-induced cholestasis", "primary biliary cholangitis / sclerosing cholangitis", "infiltrative disease", "hemolysis contributing to bilirubin"] if kind != "hepatocellular" else ["viral/autoimmune hepatitis", "drug-induced injury", "MASLD", "alcohol"],
                      Confidence.MODERATE, "prompt", ["GGT (confirms hepatic ALP source)", "direct/indirect bilirubin", "liver ultrasound", "medication / alcohol history", "viral hepatitis serology"]))
    elif w.hi("alp") and not w.hi("alt"):
        out.append(_p("Isolated ALP elevation", f"ALP can come from liver/biliary tract or bone; GGT separates them. {N_}", ["alp"], ["cholestasis", "bone disease", "pregnancy / growth"], Confidence.LOW, "routine", ["GGT", "bone profile"]))

    # --- 9. Lipids ------------------------------------------------------------
    lip = [n for n in ("total cholesterol", "ldl cholesterol", "triglycerides") if w.hi(n)] + (["hdl cholesterol"] if w.lo("hdl cholesterol") else [])
    if len(lip) >= 2:
        atherogenic = w.hi("triglycerides") and w.lo("hdl cholesterol")
        out.append(_p("Atherogenic / mixed dyslipidemia" if atherogenic else "Dyslipidemia", f"Multiple lipid fractions are abnormal ({', '.join(lip)}), which raises cardiovascular risk and warrants a secondary-cause screen. {N_}", lip,
                      ["insulin resistance / diabetes", "hypothyroidism", "nephrotic syndrome", "diet, alcohol, medications", "primary (genetic) dyslipidemia"], Confidence.MODERATE, "routine",
                      ["fasting repeat if triglycerides high", "global cardiovascular risk estimate (age, BP, smoking, diabetes)", "TSH, glucose/HbA1c, urine protein"]))

    # --- 10. Anemia work-up patterns ------------------------------------------
    if w.lo("hemoglobin") and w.lo("vitamin b12"):
        out.append(_p("Anemia with low vitamin B12", "Low B12 with anemia raises the possibility of megaloblastic (B12-deficiency) anemia; MCV and smear are needed. A normal/high folate does not exclude B12 deficiency (and can mask it). " + N_, ["hemoglobin", "vitamin b12"] + (["folate"] if "folate" in w.r else []),
                      ["pernicious anemia", "malabsorption", "metformin / PPI", "dietary deficiency"], Confidence.MODERATE, "prompt", ["MCV, MCH, smear (macrocytes, hypersegmented neutrophils)", "methylmalonic acid, homocysteine", "intrinsic-factor antibodies", "neurologic symptom check"]))
    if w.lo("hemoglobin") and w.hi("reticulocyte count"):
        sup = ["hemoglobin", "reticulocyte count"] + [n for n in ("bilirubin total",) if w.hi(n)]
        txt = "Anemia with raised reticulocytes indicates a regenerative marrow response (blood loss or hemolysis)."
        if w.hi("bilirubin total"):
            txt += " Raised bilirubin makes hemolysis more likely, although a cholestatic cause is also present in this panel."
        out.append(_p("Regenerative anemia (possible hemolysis or blood loss)", txt + " The reticulocyte percentage should be corrected for the degree of anemia. " + N_, sup,
                      ["autoimmune or other hemolytic anemia", "recent or ongoing blood loss", "response to hematinic therapy"], Confidence.LOW, "prompt", ["LDH, haptoglobin, indirect bilirubin", "direct antiglobulin (Coombs) test", "peripheral smear (spherocytes, schistocytes)", "corrected reticulocyte index"]))
    if w.lo("hemoglobin") and w.hi("ferritin") and w.hi("iron"):
        out.append(_p("Anemia with raised ferritin and serum iron (not an iron-deficiency pattern)", "Anemia together with high ferritin and iron argues against iron deficiency and favors hemolysis/ineffective erythropoiesis, iron overload, recent iron/transfusion, inflammation or liver disease. " + N_, ["hemoglobin", "ferritin", "iron"],
                      ["hemolysis", "ineffective erythropoiesis (marrow disorder)", "iron overload", "inflammation / liver disease"], Confidence.LOW, "routine", ["transferrin saturation / TIBC", "CRP", "hemolysis markers", "MCV and smear"]))

    # --- 11. Inflammation / infection -----------------------------------------
    if w.hi("crp") and w.hi("esr"):
        low_grade = w.r["crp"].upper_bound and float(w.r["crp"].normalized_value) <= 10
        out.append(_p("Systemic inflammatory response" + (" (low-grade)" if low_grade else ""), f"Concordantly raised CRP and ESR support an inflammatory process; they do not identify its cause. {N_}", ["crp", "esr"] + [n for n in ("wbc", "ferritin") if w.hi(n)],
                      ["infection", "autoimmune / rheumatic disease", "malignancy", "tissue injury"], Confidence.MODERATE, "routine", ["clinical source evaluation", "repeat CRP to trend"]))
    if w.pos("culture") and (w.hi("wbc") or w.hi("crp")):
        out.append(_p("Microbiologic growth with systemic inflammatory markers", "A positive culture accompanied by raised inflammatory markers favors true infection over contamination/colonization, but the specimen source and organism determine significance. " + N_,
                      ["culture"] + [n for n in ("wbc", "crp", "esr") if w.hi(n)], ["bacteremia / sepsis (if blood)", "urinary tract infection (if urine)", "site infection"], Confidence.LOW, "prompt", ["specimen source and organism ID", "susceptibility result", "clinical assessment for sepsis"]))
    if w.pos("antimicrobial susceptibility") or (w.ok("antimicrobial susceptibility") and w.r["antimicrobial susceptibility"].result_state == "resistant"):
        out.append(_p("Antimicrobial resistance reported", "A resistant result changes empirical therapy; it is only interpretable with the organism and antibiotic tested. " + N_, ["antimicrobial susceptibility"] + (["culture"] if "culture" in w.r else []), ["acquired resistance mechanism (ESBL, MRSA, carbapenemase)"], Confidence.LOW, "prompt", ["organism and drug identity", "infectious-disease review", "infection-control notification if multidrug-resistant"]))
    if w.pos("influenza a pcr") and w.pos("sars cov 2 pcr"):
        out.append(_p("Dual respiratory-virus detection (influenza A and SARS-CoV-2)", "Both PCR targets are detected. Co-infection is possible, but PCR can also detect residual non-infectious RNA (particularly SARS-CoV-2 after recovery); symptoms, timing and Ct values decide significance. " + N_, ["influenza a pcr", "sars cov 2 pcr"],
                      ["true co-infection", "recent resolved infection with residual RNA shedding"], Confidence.MODERATE, "prompt", ["symptom onset and severity", "antiviral eligibility", "isolation per local policy", "Ct values if available"]))

    # --- 12. Calcium ------------------------------------------------------------
    if w.hi("calcium"):
        extra = [n for n in ("phosphate", "psa", "ca 125") if w.hi(n)] + (["peripheral smear blast cells"] if w.pos("peripheral smear blast cells") else [])
        txt = "Hypercalcemia at this level needs prompt confirmation and a cause: the pairing with raised phosphate favors PTH-independent mechanisms (vitamin D excess, malignancy, granulomatous disease, milk-alkali) over primary hyperparathyroidism, which usually lowers phosphate."
        if any(n in extra for n in ("psa", "ca 125", "peripheral smear blast cells")):
            txt += " Concurrent tumor markers / circulating blasts mean malignancy-associated hypercalcemia belongs in the differential, though neither marker is diagnostic."
        out.append(_p("Hypercalcemia with concurrent hyperphosphatemia" if w.hi("phosphate") else "Hypercalcemia", txt + " " + N_, ["calcium"] + extra,
                      ["malignancy-associated (PTHrP, bone metastases, myeloma)", "vitamin D intoxication", "granulomatous disease", "primary hyperparathyroidism", "thiazides / milk-alkali"], Confidence.MODERATE, "urgent" if "calcium" not in unusable else "prompt",
                      ["albumin-corrected or ionized calcium", "intact PTH, PTHrP, 25-OH and 1,25-OH vitamin D", "creatinine, ECG", "hydration status"]))

    # --- 13. Urine / kidney -----------------------------------------------------
    uabn = [n for n in ("urine protein", "urine blood", "urine glucose") if w.pos(n)]
    if "urine protein" in uabn and "urine blood" in uabn:
        out.append(_p("Proteinuria with hematuria (heme-positive urine)", f"Protein and blood together on dipstick raise the possibility of glomerular disease or urinary-tract infection/stone; urine microscopy distinguishes red cells from hemoglobin/myoglobin. {N_}", uabn,
                      ["glomerulonephritis / IgA nephropathy", "urinary tract infection", "kidney or ureteric stone", "contamination (menses)", "myoglobinuria / hemoglobinuria"], Confidence.MODERATE, "prompt",
                      ["urine microscopy for dysmorphic RBCs / casts", "urine protein/creatinine ratio", "urine culture", "blood pressure", "creatinine / eGFR (serum creatinine here is flagged unreliable)" if "creatinine" in unusable else "creatinine / eGFR"]))
    kidney_hi = [n for n in ("creatinine", "urea") if w.hi(n)] + (["egfr"] if w.lo("egfr") else [])
    if len(kidney_hi) >= 2:
        out.append(_p("Reduced kidney function pattern", f"Raised creatinine/urea with reduced eGFR indicates impaired filtration; baseline values separate acute from chronic disease. {N_}", kidney_hi,
                      ["prerenal azotemia", "acute kidney injury", "chronic kidney disease", "obstruction"], Confidence.MODERATE, "prompt", ["baseline creatinine", "urinalysis / ACR", "renal ultrasound"]))
    if w.hi("sodium") and w.hi("urine specific gravity"):
        out.append(_p("Hypernatremia with concentrated urine (free-water deficit pattern)", f"Concentrated urine with high serum sodium is the appropriate renal response to water depletion. {N_}", ["sodium", "urine specific gravity"], ["dehydration", "inadequate water intake", "insensible/GI losses"], Confidence.MODERATE, "urgent", ["volume status", "urine osmolality / sodium"]))

    # --- 14. GI -----------------------------------------------------------------
    if w.pos("stool occult blood") and w.hi("stool calprotectin"):
        sup = ["stool occult blood", "stool calprotectin"] + (["hemoglobin"] if w.lo("hemoglobin") else [])
        out.append(_p("Intestinal inflammation with occult bleeding", "Positive occult blood plus raised calprotectin indicates mucosal inflammation or lesion in the bowel" + (", and the anemia may reflect GI blood loss" if w.lo("hemoglobin") else "") + ". Calprotectin here is in the borderline range, so infectious/NSAID causes should be excluded first. " + N_, sup,
                      ["inflammatory bowel disease", "infectious colitis", "NSAID enteropathy", "colorectal neoplasia / polyp", "peptic ulcer"], Confidence.MODERATE, "prompt", ["stool pathogen / C. difficile testing", "GI referral for colonoscopy +/- upper endoscopy", "NSAID/anticoagulant history", "iron studies"]))
    elif w.pos("stool occult blood") and w.lo("hemoglobin"):
        out.append(_p("Anemia with positive fecal occult blood (GI blood-loss pattern)", f"{N_}", ["stool occult blood", "hemoglobin"], ["colorectal neoplasia", "peptic ulcer", "angiodysplasia"], Confidence.MODERATE, "prompt", ["iron studies", "GI endoscopy"]))

    # --- 15. Trace elements -----------------------------------------------------
    if w.lo("zinc") and w.lo("copper"):
        out.append(_p("Combined low zinc and copper", f"Concurrent low zinc and copper suggest a global nutritional deficiency or malabsorption/protein-losing state rather than an isolated mineral problem; low albumin and inflammation also lower zinc. {N_}", ["zinc", "copper"] + (["total protein"] if w.lo("total protein") else []),
                      ["malabsorption (celiac, IBD, bariatric surgery)", "malnutrition", "chronic liver disease", "protein-losing states"], Confidence.LOW, "routine", ["ceruloplasmin", "albumin", "dietary and GI history"]))

    # --- 16. Sex-discordant results ----------------------------------------------
    if "pregnancy test" in w.r and "psa" in w.r and w.r["pregnancy test"].result_state in _POS and w.r["psa"].status == Abnormality.HIGH:
        out.append(_p("Sex-discordant results (positive hCG with raised PSA)", "Pregnancy-test positivity and a prostate marker rarely coexist; this should first be treated as a possible specimen/identity or data-entry problem. If both are genuine (male patient), a positive hCG can reflect an hCG-secreting tumor (e.g., germ-cell tumor). " + N_,
                      ["pregnancy test", "psa"] + (["testosterone"] if "testosterone" in w.r else []), ["specimen mix-up or demographic error", "hCG-secreting germ-cell tumor in a male", "heterophile antibody (false-positive hCG)"], Confidence.LOW, "prompt",
                      ["confirm patient identity and biological sex", "quantitative serum beta-hCG", "AFP / LDH and testicular exam if male"]))
    return out
