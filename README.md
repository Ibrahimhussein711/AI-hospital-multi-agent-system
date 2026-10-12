## Run the Radiology Agent

The project runs MedGemma locally through [Ollama](https://ollama.com/download). Run the commands below from the repository root in PowerShell.

### Requirements

- Windows 10 or later
- Python 3.13 and the Python launcher (`py`)
- Ollama for Windows

### 1. Install and start Ollama

Install Ollama, then open the Ollama app so its local service is running. You can check that the command is available with:

```powershell
ollama --version
```

### 2. Configure the project

Create the local settings file from the example. The application reads its
settings from `.env` in the repository root. The example also configures the
accepted image MIME types and a 25 MB upload limit.

```powershell
Copy-Item .env.example .env -Force
```

Create a virtual environment and install the Python packages:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Download the MedGemma model

Run the setup script in PowerShell:

```powershell
.\scripts\model-setup.ps1
```

The script checks Ollama, downloads `medgemma1.5:latest`, lists the installed models, and opens an interactive Ollama session to verify the model. Type `/bye` to leave that session before continuing. You only need to download the model once; on later runs, start Ollama and skip this step.

### 4. Analyze an image

For an interactive run, enter the image path and question when prompted:

```powershell
.\.venv\Scripts\python.exe .\radiology-agent\main.py
```

Or provide both as command-line arguments (the repository includes `images.jfif` as an example image):

```powershell
.\.venv\Scripts\python.exe .\radiology-agent\main.py --image .\images.jfif --prompt "Describe the visible findings in this image."
```

Replace the example image path with the path to your own PNG or JPEG image.
The result is returned as JSON with findings, impression, modality, and a
confidence score. The model defaults to `medgemma1.5:latest`; if you use another
model, set its exact Ollama name in `.env` and pull it with `ollama pull <model-name>`.

The `radiology-agent` module also exposes a `RadiologyAgent` that validates an
image and passes its actual bytes to Ollama. DICOM is not accepted until a DICOM
decoder/conversion step is configured. The edge-preprocessing utility remains
available separately:

```powershell
.\.venv\Scripts\python.exe .\radiology-agent\preprocessor.py .\images.jfif --out .\edges.png
```

### Troubleshooting

- **Could not connect to Ollama:** make sure the Ollama app/service is running and `OLLAMA_HOST` in `.env` is `http://localhost:11434`.
- **Model is unavailable:** run `ollama ls` to check the installed model name, then pull the configured model with `ollama pull medgemma1.5:latest`.
- **Image file not found:** pass an existing image path. Paths with spaces should be quoted.

Model output is for research and decision support only. It is not a diagnosis or a substitute for review by a qualified clinician.
