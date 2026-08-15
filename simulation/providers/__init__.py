"""
Providers package.

Exposes the OrbitalDataProvider interface plus the two concrete
implementations built for this prototype (CelesTrakProvider,
MockProvider). Additional providers (SpaceTrackProvider,
LocalFileProvider, ...) can be added here later without touching
any other part of OrbitGuard.
"""

from .base import OrbitalDataProvider, GPData
from .celestrak import CelesTrakProvider, CelesTrakError
from .mock import MockProvider

__all__ = [
    "OrbitalDataProvider",
    "GPData",
    "CelesTrakProvider",
    "CelesTrakError",
    "MockProvider",
]
