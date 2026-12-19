"""Preserves and enhances the JalNexus verified water-source matching logic."""

from jalnexus.db import safe_float, safe_int


def usable_litres(source: dict) -> int:
    available = max(0, safe_int(source.get("available_litres", 0)))
    capacity = max(0, safe_int(source.get("max_supply_litres", 0)))
    return min(available, capacity)


def match_water_sources(sources: list[dict], demand_litres: int) -> dict:
    """
    Filter strictly to quality-verified demo sources with positive usable supply,
    sort ascending by manually entered distance (KM), and allocate up to
    min(available_litres, max_supply_litres) per source.
    """
    demand = max(0, safe_int(demand_litres))
    suitable = []
    excluded = []

    for src in sources:
        usable = usable_litres(src)
        verified = bool(src.get("quality_verified", False))
        if not verified:
            excluded.append(
                {
                    "Source": src.get("name", ""),
                    "Location": src.get("location", ""),
                    "Manual Distance (KM)": safe_float(src.get("distance_km", 0)),
                    "Reason Excluded": "Not marked quality verified (safety filter)",
                }
            )
        elif usable <= 0:
            excluded.append(
                {
                    "Source": src.get("name", ""),
                    "Location": src.get("location", ""),
                    "Manual Distance (KM)": safe_float(src.get("distance_km", 0)),
                    "Reason Excluded": "Zero available stock or supply capacity",
                }
            )
        else:
            suitable.append(src)

    suitable.sort(key=lambda s: safe_float(s.get("distance_km", 0)))

    remaining = demand
    recommendations = []

    for src in suitable:
        usable = usable_litres(src)
        allocated = min(usable, remaining)
        if allocated > 0:
            recommendations.append(
                {
                    "source_id": src.get("id"),
                    "Source": src.get("name", ""),
                    "Location": src.get("location", ""),
                    "Manual Distance (KM)": safe_float(src.get("distance_km", 0)),
                    "Available (L)": safe_int(src.get("available_litres", 0)),
                    "Max Supply (L)": safe_int(src.get("max_supply_litres", 0)),
                    "Usable (L)": usable,
                    "Suggested Litres": allocated,
                }
            )
            remaining -= allocated
        if remaining <= 0:
            break

    total_suggested = demand - remaining
    coverage_pct = round((total_suggested / demand) * 100.0, 1) if demand > 0 else 0.0
    total_usable_pool = sum(usable_litres(s) for s in suitable)

    return {
        "demand": demand,
        "suggested_total": total_suggested,
        "shortfall": remaining,
        "coverage_pct": coverage_pct,
        "total_usable_pool": total_usable_pool,
        "recommendations": recommendations,
        "excluded": excluded,
    }
