from __future__ import annotations

from pydantic import BaseModel, Field


# --- User-facing request/response models ---


class UserPreferences(BaseModel):
    budget: str | None = Field(None, description="low, medium, or high")
    group_size: int | None = Field(None, description="Number of people")
    time_of_day: str | None = Field(None, description="morning, afternoon, evening, or night")
    interests: list[str] | None = Field(None, description="e.g. outdoor, food, nightlife, culture")
    dietary_restrictions: list[str] | None = Field(None, description="e.g. vegetarian, vegan, gluten-free")
    accessibility_needs: str | None = None


class RecommendRequest(BaseModel):
    city: str
    preferences: UserPreferences | None = None
    additional_context: str | None = Field(None, description="Free text, e.g. 'it's my birthday'")


class PlaceRecommendation(BaseModel):
    name: str
    address: str
    category: str = Field(description="restaurant, bar, park, event, activity")
    rating: float | None = None
    price_level: str | None = None
    why_recommended: str
    details_url: str | None = None


class RecommendResponse(BaseModel):
    city: str
    recommendations: list[PlaceRecommendation]
    summary: str


class ChatRequest(BaseModel):
    city: str
    preferences: UserPreferences | None = None
    messages: list[dict]


class ChatResponse(BaseModel):
    reply: str
    recommendations: list[PlaceRecommendation] | None = None


# --- Tool parameter models ---


class SearchPlacesParams(BaseModel):
    query: str = Field(description="Search query, e.g. 'italian restaurants' or 'rooftop bars'")
    city: str = Field(description="City to search in")
    place_type: str | None = Field(None, description="Place type filter, e.g. restaurant, bar, park, cafe")
    max_results: int = Field(5, description="Max results to return (1-10)")


class SearchByTypeParams(BaseModel):
    city: str = Field(description="City to search in")
    place_type: str = Field(
        description="Category: restaurant, bar, pub, cafe, park, museum, theater, nightclub, cinema, gallery, stadium, amusement_park"
    )
    max_results: int = Field(5, description="Max results to return (1-10)")


class SearchPlacesLocalParams(BaseModel):
    query: str = Field(
        description="Search query in the LOCAL LANGUAGE of the city. "
        "E.g. 'restauracja wegetariańska' for Warsaw, 'ラーメン屋' for Tokyo, 'biergarten' for Munich."
    )
    city: str = Field(description="City to search in (can be in local language too)")
    language: str = Field(description="ISO language code, e.g. 'pl', 'ja', 'de', 'fr', 'es', 'it'")
    max_results: int = Field(5, description="Max results to return (1-10)")


class SearchEventsParams(BaseModel):
    query: str = Field(description="Event/activity query, e.g. 'live music venue'")
    city: str = Field(description="City to search in")
    event_type: str | None = Field(None, description="music, sports, arts, food_festival, outdoor")
