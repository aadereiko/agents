"""OpenStreetMap search via Nominatim and Overpass APIs. Free, no API key needed."""

from __future__ import annotations

import httpx

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Maps our categories to OSM tags
OSM_TAGS = {
    "restaurant": '["amenity"="restaurant"]',
    "bar": '["amenity"="bar"]',
    "pub": '["amenity"="pub"]',
    "cafe": '["amenity"="cafe"]',
    "park": '["leisure"="park"]',
    "museum": '["tourism"="museum"]',
    "theater": '["amenity"="theatre"]',
    "nightclub": '["amenity"="nightclub"]',
    "cinema": '["amenity"="cinema"]',
    "gallery": '["tourism"="gallery"]',
    "stadium": '["leisure"="stadium"]',
    "amusement_park": '["leisure"="amusement_park"]',
}

HEADERS = {"User-Agent": "WhereToGoAgent/1.0"}


async def geocode_city(city: str) -> tuple[float, float] | None:
    """Get (lat, lon) for a city name using Nominatim."""
    params = {"q": city, "format": "json", "limit": 1}
    async with httpx.AsyncClient() as client:
        resp = await client.get(NOMINATIM_URL, params=params, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        results = resp.json()
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])


async def search_places(
    query: str,
    city: str,
    place_type: str | None = None,
    max_results: int = 5,
    language: str | None = None,
) -> list[dict]:
    """Search for places using Nominatim text search."""
    full_query = f"{query} in {city}" if city.lower() not in query.lower() else query
    params = {
        "q": full_query,
        "format": "json",
        "limit": max_results,
        "addressdetails": 1,
    }
    if language:
        params["accept-language"] = language
    headers = {**HEADERS}
    if language:
        headers["Accept-Language"] = language
    async with httpx.AsyncClient() as client:
        resp = await client.get(NOMINATIM_URL, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        results = resp.json()

    places = []
    for r in results:
        places.append({
            "osm_id": r.get("osm_id", ""),
            "name": r.get("display_name", "").split(",")[0],
            "full_address": r.get("display_name", ""),
            "lat": r.get("lat"),
            "lon": r.get("lon"),
            "type": r.get("type", ""),
            "category": r.get("class", ""),
        })
    return places


async def search_by_type(
    city: str,
    osm_tag: str,
    max_results: int = 5,
    radius_km: int = 5,
) -> list[dict]:
    """Search for places by OSM type within a city using Overpass API."""
    coords = await geocode_city(city)
    if not coords:
        return []

    lat, lon = coords
    radius_m = radius_km * 1000
    query = f"""
    [out:json][timeout:10];
    (
      node{osm_tag}(around:{radius_m},{lat},{lon});
      way{osm_tag}(around:{radius_m},{lat},{lon});
    );
    out center {max_results};
    """

    async with httpx.AsyncClient() as client:
        resp = await client.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

    places = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        places.append({
            "osm_id": el.get("id", ""),
            "name": name,
            "full_address": _build_address(tags),
            "lat": lat,
            "lon": lon,
            "type": tags.get("amenity") or tags.get("leisure") or tags.get("tourism", ""),
            "cuisine": tags.get("cuisine", ""),
            "website": tags.get("website", ""),
            "opening_hours": tags.get("opening_hours", ""),
            "phone": tags.get("phone", ""),
        })
    return places


def _build_address(tags: dict) -> str:
    parts = []
    for key in ("addr:street", "addr:housenumber", "addr:city", "addr:postcode"):
        val = tags.get(key)
        if val:
            parts.append(val)
    return ", ".join(parts) if parts else ""
