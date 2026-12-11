from datetime import timedelta
from types import SimpleNamespace as Object

from backend.config import WEIGHTS
from backend.database import now
from backend.intelligence.matching import dietary_match, haversine, recommendation

def test_haversine_mysuru_bengaluru():
    assert haversine(12.305,76.655,12.305,76.655) == 0
    assert 125 < haversine(12.305,76.655,12.972,77.595) < 135
    assert dietary_match("Vegetarian","Vegan")
    assert not dietary_match("Vegan","Vegetarian")

def test_recommendation_filters_incompatible_and_expired_food():
    org=Object(service_km=20,capacity=100,diets=["Vegetarian"],categories=[])
    area=Object(lat=12.3,lng=76.65,city="Mysuru")
    current=now()
    donation=Object(status="AVAILABLE",servings=50,food_type="Vegan",category="Cooked meals",
                    expires_at=current+timedelta(hours=3),pickup_start=current-timedelta(minutes=1),
                    pickup_end=current+timedelta(hours=2))
    context=(org,area,[],True,WEIGHTS)
    score=recommendation(donation,area,context)
    assert score and score["distance_km"]==0 and score["score"]>80
    donation.food_type="Non-vegetarian"
    assert recommendation(donation,area,context) is None
    donation.food_type="Vegan"
    donation.expires_at=current
    assert recommendation(donation,area,context) is None
