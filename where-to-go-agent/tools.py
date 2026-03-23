from __future__ import annotations

import json
from collections.abc import Callable

import osm_places
import config
from models import SearchEventsParams, SearchPlacesLocalParams, SearchPlacesParams, SearchByTypeParams


def _clean_schema(schema: dict) -> dict:
    schema.pop("title", None)
    schema.pop("$defs", None)
    for prop in schema.get("properties", {}).values():
        prop.pop("title", None)
    return schema


def get_tools() -> list[dict]:
    
    tools = [
        {
            "name": "search_places",
            "description": (
                "Search for places by text query in a city using OpenStreetMap. "
                "Returns a list of matching venues with names, addresses, and coordinates."
            ),
            "input_schema": _clean_schema(SearchPlacesParams.model_json_schema()),
        },
        {
            "name": "search_by_type",
            "description": (
                "Search for places by category (restaurant, bar, park, cafe, museum, "
                "theater, nightclub, cinema, gallery, stadium, amusement_park) within a city. "
                "Returns venues with name, address, website, opening hours, and cuisine info."
            ),
            "input_schema": _clean_schema(SearchByTypeParams.model_json_schema()),
        },
    ]
    

    if config.cfg.prefer_local_language:
        tools.append({
            "name": "search_places_local",
            "description": (
                "Search for places using a query in the LOCAL LANGUAGE of the city's country. "
                "This yields much better results than English for non-English-speaking cities. "
                "For example, use 'restauracja wegetariańska' instead of 'vegetarian restaurant' "
                "when searching in Warsaw. You MUST provide the query in the local language."
            ),
            "input_schema": _clean_schema(SearchPlacesLocalParams.model_json_schema()),
        })

    if config.cfg.include_events:
        tools.append({
            "name": "search_events",
            "description": (
                "Search for event venues, entertainment, and activities in a city. "
                "Good for live music venues, theaters, sports arenas, and cultural spots."
            ),
            "input_schema": _clean_schema(SearchEventsParams.model_json_schema()),
        })

    return tools


async def _execute_search_places(
    query: str,
    city: str,
    place_type: str | None = None,
    max_results: int = 5,
) -> str:
    results = await osm_places.search_places(
        query=query,
        city=city,
        place_type=place_type,
        max_results=max_results,
    )
    if not results:
        return json.dumps({"message": f"No places found for '{query}' in {city}."})
    return json.dumps(results)


async def _execute_search_by_type(
    city: str,
    place_type: str,
    max_results: int = 5,
) -> str:
    
    osm_tag = osm_places.OSM_TAGS.get(place_type)
    if not osm_tag:
        available = ", ".join(osm_places.OSM_TAGS.keys())
        return json.dumps({"error": f"Unknown type '{place_type}'. Available: {available}"})

    results = await osm_places.search_by_type(
        city=city,
        osm_tag=osm_tag,
        max_results=max_results,
        radius_km=config.cfg.search_radius_km,
    )
    if not results:
        return json.dumps({"message": f"No {place_type}s found in {city}."})
    return json.dumps(results)


async def _execute_search_places_local(
    query: str,
    city: str,
    language: str,
    max_results: int = 5,
) -> str:
    results = await osm_places.search_places(
        query=query,
        city=city,
        max_results=max_results,
        language=language,
    )
    if not results:
        return json.dumps({"message": f"No places found for '{query}' in {city} (language: {language})."})
    return json.dumps(results)


async def _execute_search_events(
    query: str,
    city: str,
    event_type: str | None = None,
) -> str:
    type_queries = {
        "music": "live music venue concert hall",
        "sports": "stadium arena sports",
        "arts": "theater gallery museum",
        "food_festival": "food market food hall",
        "outdoor": "park adventure outdoor activities",
    }
    extra = type_queries.get(event_type, "") if event_type else ""
    full_query = f"{query} {extra}".strip()

    results = await osm_places.search_places(
        query=full_query,
        city=city,
        max_results=5,
    )
    if not results:
        return json.dumps({"message": f"No events or activities found for '{query}' in {city}."})
    return json.dumps(results)


def get_tool_executors() -> dict[str, Callable]:
    
    executors = {
        "search_places": _execute_search_places,
        "search_by_type": _execute_search_by_type,
    }
    
    if config.cfg.prefer_local_language:
        executors["search_places_local"] = _execute_search_places_local
    if config.cfg.include_events:
        executors["search_events"] = _execute_search_events
    return executors
