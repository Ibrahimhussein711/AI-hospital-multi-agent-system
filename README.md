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
===============================================================================================================================================


