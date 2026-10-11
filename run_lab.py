"""Runner: python run_lab.py [optional_json_file] [--require-ollama]"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from lab_agent import LaboratoryAnalysisAgent

DEFAULT_CASE = {"tests": {"WBC": 14.2, "Hemoglobin": 13.5, "Platelets": 450}, "reference_ranges": {"wbc": "4.0 - 11.0", "hemoglobin": "12.0 - 16.0", "platelets": "150 - 400"}}

def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze laboratory results")
    parser.add_argument("input", nargs="?", help="JSON file containing tests and optional reference_ranges")
    parser.add_argument("--ollama", dest="use_ollama", action="store_true", help="Use local Ollama/MedGemma for every analysis (default)")
    parser.add_argument("--no-ollama", dest="use_ollama", action="store_false", help="Disable Ollama and use deterministic fallback; mainly for offline tests")
    parser.add_argument("--require-ollama", action="store_true", help="Fail if Ollama is not successfully used; implies --ollama")
    parser.add_argument("--show-model-status", action="store_true", help="Print model execution status to stderr")
    parser.add_argument("--output", "-o", help="Write the validated JSON result to this file")
    parser.set_defaults(use_ollama=True)
    args = parser.parse_args()
    case = DEFAULT_CASE if not args.input else json.loads(Path(args.input).read_text(encoding="utf-8"))
    agent = LaboratoryAnalysisAgent(use_ollama=args.use_ollama or args.require_ollama)
    result = agent.analyze({"tests": case["tests"]}, reference_ranges=case.get("reference_ranges", {}), units=case.get("units", {}))
    status = agent.last_model_status.model_dump_json()
    if args.show_model_status:
        print(f"MODEL_STATUS={status}", file=sys.stderr)
    if args.require_ollama and not agent.last_model_status.model_succeeded:
        print(f"Ollama was required but not successfully used: {status}", file=sys.stderr)
        raise SystemExit(2)
    output_json = result.model_dump_json(indent=2)
    if args.output:
        Path(args.output).write_text(output_json + "\n", encoding="utf-8")
    print(output_json)

if __name__ == "__main__":
    main()
