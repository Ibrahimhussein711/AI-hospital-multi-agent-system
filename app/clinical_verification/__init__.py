"""Clinical Verification Engine Package.

Provides deterministic discordance detection, pathway-conditional missing data evaluation,
clinical age boundary checks, and integrated pathway evaluation.
"""

from app.clinical_verification.age_boundary_checker import (
    AgeBoundaryCheckResult,
    check_age_boundary,
)
from app.clinical_verification.discordance_detector import (
    DiscordanceItem,
    DiscordanceAnalysisResult,
    analyze_clinical_discordance,
)
from app.clinical_verification.missing_data_engine import (
    MissingDataItem,
    MissingDataAnalysisResult,
    evaluate_missing_pathway_data,
)
from app.clinical_verification.evaluator import (
    run_clinical_pathway_evaluation,
)

__all__ = [
    "AgeBoundaryCheckResult",
    "check_age_boundary",
    "DiscordanceItem",
    "DiscordanceAnalysisResult",
    "analyze_clinical_discordance",
    "MissingDataItem",
    "MissingDataAnalysisResult",
    "evaluate_missing_pathway_data",
    "run_clinical_pathway_evaluation",
]
