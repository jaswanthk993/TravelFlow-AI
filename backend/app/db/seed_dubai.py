"""Synthetic Dubai travel dataset seed utilities.

All records generated here are explicitly flagged with `is_synthetic=True` and
labelled with synthetic data sources. Never treat these as live booking or flight feeds.
"""

from decimal import Decimal
from typing import Dict

from sqlalchemy.orm import Session

from app.models import Activity, Destination, Place


DUBAI_DESTINATION_ID = "dest-dubai-synthetic"


def seed_synthetic_dubai_catalog(db: Session) -> Dict[str, int]:
    """Idempotently seed synthetic Dubai destination, places, and activities."""
    existing_dest = db.get(Destination, DUBAI_DESTINATION_ID)
    if existing_dest is None:
        existing_dest = Destination(
            id=DUBAI_DESTINATION_ID,
            name="Dubai",
            country="United Arab Emirates",
            city="Dubai",
            timezone="Asia/Dubai",
            currency="AED",
            latitude=25.2048,
            longitude=55.2708,
            description=(
                "Synthetic demonstration destination for TravelFlow AI featuring technology, "
                "sightseeing, culinary, and shopping highlights."
            ),
            is_synthetic=True,
        )
        db.add(existing_dest)
        db.flush()

    places_spec = [
        {
            "id": "place-dxb-airport",
            "name": "Dubai International Airport (DXB) - Synthetic Terminal 3",
            "category": "airport",
            "address": "Airport Rd, Garhoud, Dubai",
            "latitude": 25.2532,
            "longitude": 55.3657,
            "average_visit_minutes": 60,
            "estimated_cost_inr": Decimal("0.00"),
            "rating": 4.7,
            "tags": ["airport", "arrival", "departure", "synthetic"],
            "opening_hours": {"mon-sun": "00:00-23:59"},
        },
        {
            "id": "place-dubai-hotel-downtown",
            "name": "Rove Downtown Hub (Synthetic Stay)",
            "category": "hotel",
            "address": "Al Mustaqbal St, Downtown Dubai",
            "latitude": 25.2008,
            "longitude": 55.2797,
            "average_visit_minutes": 45,
            "estimated_cost_inr": Decimal("5200.00"),
            "rating": 4.6,
            "tags": ["hotel", "central", "metro_near", "synthetic"],
            "opening_hours": {"mon-sun": "00:00-23:59"},
        },
        {
            "id": "place-museum-of-future",
            "name": "Museum of the Future",
            "category": "technology",
            "address": "Sheikh Zayed Rd, Trade Centre 2, Dubai",
            "latitude": 25.2192,
            "longitude": 55.2819,
            "average_visit_minutes": 150,
            "estimated_cost_inr": Decimal("3350.00"),
            "rating": 4.8,
            "tags": ["technology", "ai", "innovation", "indoor", "sightseeing"],
            "opening_hours": {"mon-sun": "09:30-21:00"},
        },
        {
            "id": "place-burj-khalifa",
            "name": "Burj Khalifa At The Top",
            "category": "sightseeing",
            "address": "1 Sheikh Mohammed bin Rashid Blvd, Downtown Dubai",
            "latitude": 25.1972,
            "longitude": 55.2744,
            "average_visit_minutes": 120,
            "estimated_cost_inr": Decimal("3900.00"),
            "rating": 4.9,
            "tags": ["sightseeing", "landmark", "observation", "indoor"],
            "opening_hours": {"mon-sun": "08:30-23:00"},
        },
        {
            "id": "place-dubai-mall",
            "name": "The Dubai Mall & Fountain Promenade",
            "category": "shopping",
            "address": "Financial Centre Rd, Downtown Dubai",
            "latitude": 25.1988,
            "longitude": 55.2796,
            "average_visit_minutes": 180,
            "estimated_cost_inr": Decimal("2500.00"),
            "rating": 4.8,
            "tags": ["shopping", "tech_retail", "indoor", "fountain"],
            "opening_hours": {"mon-sun": "10:00-23:59"},
        },
        {
            "id": "place-aya-universe",
            "name": "AYA Universe Digital Art Park",
            "category": "technology",
            "address": "Wafi City, Oud Metha, Dubai",
            "latitude": 25.2292,
            "longitude": 55.3186,
            "average_visit_minutes": 120,
            "estimated_cost_inr": Decimal("2950.00"),
            "rating": 4.7,
            "tags": ["technology", "immersive", "digital_art", "indoor"],
            "opening_hours": {"mon-sun": "10:00-22:00"},
        },
        {
            "id": "place-al-fahidi",
            "name": "Al Fahidi Historical Neighbourhood & Creek",
            "category": "sightseeing",
            "address": "Al Fahidi, Bur Dubai",
            "latitude": 25.2637,
            "longitude": 55.2972,
            "average_visit_minutes": 120,
            "estimated_cost_inr": Decimal("650.00"),
            "rating": 4.6,
            "tags": ["sightseeing", "heritage", "outdoor", "culture"],
            "opening_hours": {"mon-sun": "07:00-21:00"},
        },
        {
            "id": "place-global-village-food",
            "name": "Al Seef & Deira Spice/Food Walk",
            "category": "food",
            "address": "Al Seef St, Dubai Creek",
            "latitude": 25.2584,
            "longitude": 55.3080,
            "average_visit_minutes": 120,
            "estimated_cost_inr": Decimal("1800.00"),
            "rating": 4.7,
            "tags": ["food", "street_food", "emirati", "outdoor"],
            "opening_hours": {"mon-sun": "11:00-23:30"},
        },
        {
            "id": "place-time-out-market",
            "name": "Time Out Market Dubai",
            "category": "food",
            "address": "Souk Al Bahar, Downtown Dubai",
            "latitude": 25.1950,
            "longitude": 55.2762,
            "average_visit_minutes": 90,
            "estimated_cost_inr": Decimal("2100.00"),
            "rating": 4.7,
            "tags": ["food", "culinary", "indoor"],
            "opening_hours": {"mon-sun": "12:00-23:59"},
        },
        {
            "id": "place-mall-of-emirates",
            "name": "Mall of the Emirates & Tech Souq",
            "category": "shopping",
            "address": "Sheikh Zayed Rd, Al Barsha, Dubai",
            "latitude": 25.1181,
            "longitude": 55.2006,
            "average_visit_minutes": 150,
            "estimated_cost_inr": Decimal("2200.00"),
            "rating": 4.7,
            "tags": ["shopping", "electronics", "indoor"],
            "opening_hours": {"mon-sun": "10:00-23:59"},
        },
        {
            "id": "place-dubai-frame",
            "name": "Dubai Frame",
            "category": "sightseeing",
            "address": "Zabeel Park, Jogging Track, Dubai",
            "latitude": 25.2355,
            "longitude": 55.3003,
            "average_visit_minutes": 90,
            "estimated_cost_inr": Decimal("1150.00"),
            "rating": 4.6,
            "tags": ["sightseeing", "skyline", "indoor"],
            "opening_hours": {"mon-sun": "09:00-21:00"},
        },
        {
            "id": "place-palm-view",
            "name": "The View at The Palm & Marina Walk",
            "category": "sightseeing",
            "address": "Palm Jumeirah, Dubai",
            "latitude": 25.1135,
            "longitude": 55.1389,
            "average_visit_minutes": 150,
            "estimated_cost_inr": Decimal("2300.00"),
            "rating": 4.7,
            "tags": ["sightseeing", "waterfront", "outdoor"],
            "opening_hours": {"mon-sun": "09:00-22:00"},
        },
    ]

    places_added = 0
    for spec in places_spec:
        if db.get(Place, spec["id"]) is None:
            db.add(
                Place(
                    id=spec["id"],
                    destination_id=DUBAI_DESTINATION_ID,
                    name=spec["name"],
                    category=spec["category"],
                    address=spec["address"],
                    latitude=spec["latitude"],
                    longitude=spec["longitude"],
                    opening_hours_json=spec["opening_hours"],
                    average_visit_minutes=spec["average_visit_minutes"],
                    estimated_cost_inr=spec["estimated_cost_inr"],
                    rating=spec["rating"],
                    tags_json=spec["tags"],
                    is_synthetic=True,
                    data_source="synthetic_dubai_dataset",
                )
            )
            places_added += 1

    db.flush()

    activities_spec = [
        {
            "id": "act-motf-journey",
            "place_id": "place-museum-of-future",
            "title": "Future Tech & AI Exhibition at Museum of the Future",
            "category": "technology",
            "description": "Explore orbital space habitats, bioengineering, and AI labs (synthetic schedule data).",
            "duration_minutes": 150,
            "estimated_cost_inr": Decimal("3350.00"),
            "open_time": "09:30",
            "close_time": "21:00",
            "best_time_slot": "morning",
            "indoor": True,
            "booking_required": True,
        },
        {
            "id": "act-burj-top",
            "place_id": "place-burj-khalifa",
            "title": "Burj Khalifa Level 124/125 Observation Deck",
            "category": "sightseeing",
            "description": "Panoramic Dubai skyline views from the observation deck (synthetic pricing).",
            "duration_minutes": 120,
            "estimated_cost_inr": Decimal("3900.00"),
            "open_time": "08:30",
            "close_time": "23:00",
            "best_time_slot": "afternoon",
            "indoor": True,
            "booking_required": True,
        },
        {
            "id": "act-dubai-mall-fountain",
            "place_id": "place-dubai-mall",
            "title": "Dubai Mall Tech Flagships & Evening Fountain Show",
            "category": "shopping",
            "description": "Browse flagship electronics and retail followed by the waterfront fountain show.",
            "duration_minutes": 180,
            "estimated_cost_inr": Decimal("2500.00"),
            "open_time": "10:00",
            "close_time": "23:30",
            "best_time_slot": "evening",
            "indoor": True,
            "booking_required": False,
        },
        {
            "id": "act-aya-immersive",
            "place_id": "place-aya-universe",
            "title": "AYA Universe Interactive Digital Experience",
            "category": "technology",
            "description": "Twelve interactive light, sound, and projection-mapped technology chambers.",
            "duration_minutes": 120,
            "estimated_cost_inr": Decimal("2950.00"),
            "open_time": "10:00",
            "close_time": "22:00",
            "best_time_slot": "afternoon",
            "indoor": True,
            "booking_required": True,
        },
        {
            "id": "act-al-fahidi-heritage",
            "place_id": "place-al-fahidi",
            "title": "Al Fahidi Heritage Walk & Traditional Abra Crossing",
            "category": "sightseeing",
            "description": "Guided stroll through historic wind-tower lanes and AED 1 creek abra ride.",
            "duration_minutes": 120,
            "estimated_cost_inr": Decimal("650.00"),
            "open_time": "08:00",
            "close_time": "20:00",
            "best_time_slot": "morning",
            "indoor": False,
            "booking_required": False,
        },
        {
            "id": "act-creek-food-tour",
            "place_id": "place-global-village-food",
            "title": "Dubai Creek Spice Souk & Emirati Food Tasting",
            "category": "food",
            "description": "Taste shawarma, luqaimat, saffron karak, and Middle Eastern street specialties.",
            "duration_minutes": 120,
            "estimated_cost_inr": Decimal("1800.00"),
            "open_time": "11:00",
            "close_time": "23:00",
            "best_time_slot": "evening",
            "indoor": False,
            "booking_required": False,
        },
        {
            "id": "act-timeout-dinner",
            "place_id": "place-time-out-market",
            "title": "Curated Local Chef Tasting at Time Out Market",
            "category": "food",
            "description": "Multi-stall dining with views of the Downtown Dubai promenade.",
            "duration_minutes": 90,
            "estimated_cost_inr": Decimal("2100.00"),
            "open_time": "12:00",
            "close_time": "23:30",
            "best_time_slot": "evening",
            "indoor": True,
            "booking_required": False,
        },
        {
            "id": "act-moe-shopping",
            "place_id": "place-mall-of-emirates",
            "title": "Mall of the Emirates Gadget & Souvenir Shopping",
            "category": "shopping",
            "description": "Explore electronics boutiques and curated gift shops in Al Barsha.",
            "duration_minutes": 150,
            "estimated_cost_inr": Decimal("2200.00"),
            "open_time": "10:00",
            "close_time": "23:00",
            "best_time_slot": "afternoon",
            "indoor": True,
            "booking_required": False,
        },
        {
            "id": "act-dubai-frame",
            "place_id": "place-dubai-frame",
            "title": "Dubai Frame Sky Deck & Future Dubai Gallery",
            "category": "sightseeing",
            "description": "See old and modern Dubai side-by-side plus the interactive Future Gallery.",
            "duration_minutes": 90,
            "estimated_cost_inr": Decimal("1150.00"),
            "open_time": "09:00",
            "close_time": "21:00",
            "best_time_slot": "morning",
            "indoor": True,
            "booking_required": True,
        },
        {
            "id": "act-palm-marina",
            "place_id": "place-palm-view",
            "title": "The View at The Palm & Marina Waterfront Stroll",
            "category": "sightseeing",
            "description": "Observation deck over Palm Jumeirah followed by a relaxed Marina walk.",
            "duration_minutes": 150,
            "estimated_cost_inr": Decimal("2300.00"),
            "open_time": "09:00",
            "close_time": "22:00",
            "best_time_slot": "afternoon",
            "indoor": False,
            "booking_required": True,
        },
    ]

    activities_added = 0
    for spec in activities_spec:
        if db.get(Activity, spec["id"]) is None:
            db.add(
                Activity(
                    id=spec["id"],
                    destination_id=DUBAI_DESTINATION_ID,
                    place_id=spec["place_id"],
                    title=spec["title"],
                    category=spec["category"],
                    description=spec["description"],
                    duration_minutes=spec["duration_minutes"],
                    estimated_cost_inr=spec["estimated_cost_inr"],
                    open_time=spec["open_time"],
                    close_time=spec["close_time"],
                    best_time_slot=spec["best_time_slot"],
                    indoor=spec["indoor"],
                    booking_required=spec["booking_required"],
                    is_synthetic=True,
                    evidence_source="synthetic_dubai_catalog",
                )
            )
            activities_added += 1

    db.commit()
    return {"places_added": places_added, "activities_added": activities_added}
