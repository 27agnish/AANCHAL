"""Geospatial calculation and coordinate validation helpers."""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0


def validate_coordinates(latitude: float, longitude: float) -> tuple[float, float]:
    """Validate finite WGS84 latitude/longitude bounds."""
    if not math.isfinite(latitude) or not (-90.0 <= latitude <= 90.0):
        raise ValueError("Latitude must be a finite number between -90 and 90 degrees.")
    if not math.isfinite(longitude) or not (-180.0 <= longitude <= 180.0):
        raise ValueError("Longitude must be a finite number between -180 and 180 degrees.")
    return float(latitude), float(longitude)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points."""
    validate_coordinates(lat1, lon1)
    validate_coordinates(lat2, lon2)

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 2)
