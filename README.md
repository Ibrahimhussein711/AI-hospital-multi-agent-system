# AI-hospital-multi-agent-system

Multi-Agent Medical AI System using LangGraph, MedGemma, Qdrant and Groq.

## Run MedGemma with Ollama

1. Install [Ollama](https://ollama.com/download) and start the Ollama app/service.
2. Pull the MedGemma model:

   ```bash
   ollama pull medgemma1.5:latest
   ```

3. On Windows, install the Python dependencies with the Python launcher:

   ```bash
   py -3.13 -m pip install -r requirements.txt
   ```

4. Start the interactive image analysis:

   ```bash
   py -3.13 radiology-agent/main.py
   ```

   Enter the path to an image and the prompt when asked. You can also pass them as `--image` and `--prompt` arguments.

The default model is `medgemma1.5:latest`. Model output is for research and decision support, not a substitute for clinical review.
