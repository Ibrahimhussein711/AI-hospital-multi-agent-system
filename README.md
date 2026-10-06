to test : 

	$env:OLLAMA_BASE_URL = "http://127.0.0.1:11434"

	$env:MEDGEMMA_MODEL = "medgemma1.5:latest"

	$env:OLLAMA_TEMPERATURE="0.15"

	$env:OLLAMA_MAX_RETRIES = "2"

	$env:OLLAMA_TIMEOUT_SECONDS = "600"   // INCREASE IF NEEDED

	python run_lab.py my_labs.json --require-ollama --show-model-status

===========================================================================

NOW THE MODEL GENERATE FULLY CORRECT ANSWERS FOR :

	  "WBC"
          "Hemoglobin"
          "Platelets"
          "Glucose"
          "Creatinine"
          "ALT"
          "AST"

FOR THE REST OF THE TYPES GENERATE CORRECT ANSWERS ALSO BUT WITH OUT HELP OF THE MEDICAL FILTERING LAYER SO IT WILL BE ADDED IN THE COMING VERSIONS.

IMPORTANT Note : The schema changed by force take a look pls
===============================================================================================================================================

Example of an output : 


"abnormal_values": [
    {
      "test_name": "wbc",
      "value": 14.0,
      "reference_range": "4.0 - 11.0",
      "significance": "Leukocytosis can indicate infection, inflammation, stress, or other underlying conditions. It is a non-specific finding.",
      "unit": "10^9/L",
      "status": "high",
      "degree_of_deviation": "mild",
      "severity": "mild",
      "finding": "Leukocytosis",
      "context_required": false,
      "missing_context": [],
      "confidence": "high"
    },
    {
      "test_name": "hemoglobin",
      "value": 7.0,
      "reference_range": "12.0 - 16.0",
      "significance": "Anemia can result from various causes including iron deficiency, chronic disease, blood loss, or hemolysis. It can lead to fatigue and weakness.",
      "unit": "g/dL",
      "status": "low",
      "degree_of_deviation": "marked",
      "severity": "marked",
      "finding": "Anemia",
      "context_required": false,
      "missing_context": [],
      "confidence": "high"
    },
    {
      "test_name": "platelets",
      "value": 450.0,
      "reference_range": "150 - 400",
      "significance": "Thrombocytosis can be reactive (due to inflammation, infection, iron deficiency) or primary (due to myeloproliferative disorders). It can increase the risk of thrombosis.",
      "unit": "10^9/L",
      "status": "high",
      "degree_of_deviation": "mild",
      "severity": "mild",
      "finding": "Thrombocytosis",
      "context_required": false,
      "missing_context": [],
      "confidence": "high"
    },
    {
      "test_name": "glucose",
      "value": 120.0,
      "reference_range": "70 - 99",
      "significance": "The glucose result is high (moderate) relative to the supplied reference range and may be associated with fasting status, stress response, medication effects, or impaired glucose regulation; fasting status is required for appropriate interpretation. Clinical correlation is required; this is not a confirmed diagnosis.",
      "unit": "mg/dL",
      "status": "high",
      "degree_of_deviation": "moderate",
      "severity": "moderate",
      "finding": "Elevated glucose",
      "context_required": true,
      "missing_context": [
        "fasting_status"
      ],
      "confidence": "high"
    },
    {
      "test_name": "creatinine",
      "value": 2.0,
      "reference_range": "0.6 - 1.3",
      "significance": "Elevated creatinine indicates reduced kidney function (renal impairment). This can be acute or chronic.",
      "unit": "mg/dL",
      "status": "high",
      "degree_of_deviation": "moderate",
      "severity": "moderate",
      "finding": "Elevated creatinine",
      "context_required": true,
      "missing_context": [
        "age",
        "sex",
        "eGFR",
        "baseline creatinine",
        "hydration status"
      ],
      "confidence": "high"
    },
    {
      "test_name": "albumin",
      "value": 6.0,
      "reference_range": "3.5 - 5.0",
      "significance": "Elevated albumin can be seen in dehydration, inflammation, or liver disease. Low albumin suggests malnutrition, liver disease, or kidney disease.",
      "unit": "g/dL",
      "status": "high",
      "degree_of_deviation": "undetermined",
      "severity": "undetermined",
      "finding": "albumin high",
      "context_required": false,
      "missing_context": [],
      "confidence": "high"
    },
    {
      "test_name": "sodium",
      "value": 100.0,
      "reference_range": "135 - 145",
      "significance": "Hyponatremia can be caused by various factors including dehydration, heart failure, kidney disease, or medications.",
      "unit": "mmol/L",
      "status": "low",
      "degree_of_deviation": "undetermined",
      "severity": "undetermined",
      "finding": "sodium low",
      "context_required": false,
      "missing_context": [],
      "confidence": "high"
    },
    {
      "test_name": "potassium",
      "value": 6.0,
      "reference_range": "3.5 - 5.1",
      "significance": "Hyperkalemia can result from kidney failure, certain medications (e.g., ACE inhibitors), or adrenal insufficiency.",
      "unit": "mmol/L",
      "status": "high",
      "degree_of_deviation": "undetermined",
      "severity": "undetermined",
      "finding": "potassium high",
      "context_required": false,
      "missing_context": [],
      "confidence": "high"
    }
  ],
  "summary": "Analyzed 10 test(s): 8 abnormal, 2 normal, and 0 unknown. Abnormal findings include wbc (high), hemoglobin (low), platelets (high), glucose (high), creatinine (high), albumin (high), sodium (low), potassium (high). Normal findings: alt, ast. Unknown findings: none. Interpretation source: MedGemma/Ollama. Clinical patterns: 1. Missing context: age, baseline creatinine, eGFR, fasting_status, hydration status, sex. Observed laboratory abnormality/abnormalities require clinical correlation; this is not a diagnosis.",
  "clinical_patterns": [
    {
      "pattern": "Anemia with thrombocytosis and leukocytosis",
      "interpretation": "This combination may reflect a reactive hematologic pattern, but the available laboratory results are insufficient to determine the underlying cause."
    }
  ],
  "clinical_findings": [
    "Leukocytosis",
    "Anemia",
    "Thrombocytosis",
    "Elevated glucose",
    "Elevated creatinine",
    "albumin high",
    "sodium low",
    "potassium high"
  ],
  "missing_context": [
    "age",
    "baseline creatinine",
    "eGFR",
    "fasting_status",
    "hydration status",
    "sex"
  ]
}