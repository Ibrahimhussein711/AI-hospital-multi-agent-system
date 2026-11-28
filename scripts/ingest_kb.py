#!/usr/bin/env python3
"""
Ingest medical reference documents into the Qdrant knowledge base.

Usage:
    python scripts/ingest_kb.py                     # ingest data/knowledge_base/
    python scripts/ingest_kb.py path/to/docs         # ingest a custom path
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.logging_config import configure_logging, get_logger  # noqa: E402
from app.rag.ingestion import ingest_path  # noqa: E402

logger = get_logger("scripts.ingest_kb")


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)

    target = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "data" / "knowledge_base")
    logger.info("Ingesting knowledge base from: %s", target)
    total = ingest_path(target, settings)
    logger.info("Done. Upserted %s chunk(s).", total)


if __name__ == "__main__":
    main()
