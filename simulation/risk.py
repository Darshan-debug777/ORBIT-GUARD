"""
--------------------------------------------------------------------
PROTOTYPE PROXIMITY-RISK CLASSIFICATION
--------------------------------------------------------------------
LABEL (required to be explicit about this):
    This is a "Prototype proximity-risk classification" ONLY.
    It is NOT an official aerospace collision probability model
    (real systems use probability-of-collision statistics based on
    covariance/uncertainty data, not just raw distance). This module
    simply buckets a closest-approach distance into SAFE / WARNING /
    HIGH bands, for demonstration purposes.

WHY CONFIGURABLE THRESHOLDS:
    "Thresholds must be configurable. Do not scatter magic numbers
    throughout the code." All distance cutoffs live in one place
    (RiskThresholds below) so they can be tuned without touching
    any other file.

INPUT:  closest_approach_km (float), optional custom RiskThresholds
OUTPUT: one of "SAFE", "WARNING", "HIGH"
--------------------------------------------------------------------
"""

from dataclasses import dataclass


@dataclass
class RiskThresholds:
    """
    Distance bands, in kilometers, for the prototype classifier.

    Meaning:
        distance >  warning_km            -> SAFE
        high_km < distance <= warning_km  -> WARNING
        distance <= high_km               -> HIGH

    Defaults chosen as reasonable, clearly-labeled prototype values
    for demonstration only - NOT derived from any real operational
    conjunction-assessment standard.
    """
    warning_km: float = 25.0
    high_km: float = 5.0

    def __post_init__(self):
        if self.high_km >= self.warning_km:
            raise ValueError(
                "RiskThresholds misconfigured: high_km must be smaller than warning_km."
            )


DEFAULT_THRESHOLDS = RiskThresholds()


def classify_risk(closest_approach_km: float, thresholds: RiskThresholds = DEFAULT_THRESHOLDS) -> str:
    """
    Input:
        closest_approach_km: distance from calculate_closest_approach()
        thresholds:          a RiskThresholds instance (defaults provided)

    Output:
        "SAFE", "WARNING", or "HIGH"
    """
    if closest_approach_km < 0:
        raise ValueError("closest_approach_km cannot be negative.")

    if closest_approach_km <= thresholds.high_km:
        return "HIGH"
    if closest_approach_km <= thresholds.warning_km:
        return "WARNING"
    return "SAFE"
