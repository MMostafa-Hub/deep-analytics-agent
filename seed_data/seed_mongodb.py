"""
Populate the retail_analytics MongoDB database with realistic demo data.
Run: python seed_data/seed_mongodb.py
"""

import os
import random
from datetime import datetime, timedelta, timezone

from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.environ.get(
    "MONGODB_URL",
    "mongodb://localhost:27018/retail_analytics",
)

random.seed(99)

AGE_GROUPS   = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
INTERESTS    = ["tech", "fashion", "fitness", "home-decor", "cooking", "gaming",
                "travel", "music", "sports", "photography"]
LTV_SEGMENTS = ["low", "medium", "high", "champion"]
CATEGORIES   = ["Electronics", "Computers", "Phones", "Clothing", "Men's Wear",
                "Women's Wear", "Home & Garden", "Furniture", "Kitchen", "Sports"]

REVIEW_TEXTS_POSITIVE = [
    "Excellent product, exceeded my expectations!",
    "Great value for money, would buy again.",
    "Very happy with this purchase, fast delivery.",
    "Top quality and works perfectly.",
    "Highly recommend, my whole family loves it.",
    "Best purchase I've made this year.",
    "Outstanding quality, will definitely buy again.",
]
REVIEW_TEXTS_NEGATIVE = [
    "Disappointed with the quality, not as described.",
    "Stopped working after two weeks, poor durability.",
    "Packaging was damaged and missing parts.",
    "Does not match the product description at all.",
    "Very slow delivery and poor customer support.",
]
REVIEW_TEXTS_NEUTRAL = [
    "Decent product for the price.",
    "It works but nothing special.",
    "Average quality, could be better.",
    "Meets expectations, nothing more.",
]


def rand_dt(days_ago_max: int = 730) -> datetime:
    delta = timedelta(seconds=random.randint(0, days_ago_max * 86400))
    return datetime.now(timezone.utc) - delta


def run():
    client = MongoClient(MONGODB_URL)
    db = client.get_default_database()

    # -----------------------------------------------------------------------
    # product_reviews — 15 000 documents
    # -----------------------------------------------------------------------
    print("Inserting product_reviews…")
    db.product_reviews.drop()
    reviews = []
    for _ in range(15_000):
        rating = random.choices([1, 2, 3, 4, 5], weights=[5, 10, 15, 35, 35])[0]
        if rating >= 4:
            text = random.choice(REVIEW_TEXTS_POSITIVE)
        elif rating <= 2:
            text = random.choice(REVIEW_TEXTS_NEGATIVE)
        else:
            text = random.choice(REVIEW_TEXTS_NEUTRAL)
        reviews.append({
            "product_id":    random.randint(1, 200),
            "customer_id":   random.randint(1, 1000),
            "rating":        rating,
            "review_text":   text,
            "helpful_votes": random.randint(0, 50),
            "date":          rand_dt(730),
        })
    db.product_reviews.insert_many(reviews)
    db.product_reviews.create_index("product_id")
    db.product_reviews.create_index("customer_id")

    # -----------------------------------------------------------------------
    # customer_profiles — 1 000 documents (one per customer)
    # -----------------------------------------------------------------------
    print("Inserting customer_profiles…")
    db.customer_profiles.drop()
    profiles = []
    for cid in range(1, 1001):
        num_interests = random.randint(1, 4)
        num_cats      = random.randint(1, 3)
        profiles.append({
            "customer_id":           cid,
            "age_group":             random.choice(AGE_GROUPS),
            "interests":             random.sample(INTERESTS, num_interests),
            "preferred_categories":  random.sample(CATEGORIES, num_cats),
            "lifetime_value_segment": random.choices(
                LTV_SEGMENTS, weights=[35, 35, 20, 10]
            )[0],
        })
    db.customer_profiles.insert_many(profiles)
    db.customer_profiles.create_index("customer_id", unique=True)

    # -----------------------------------------------------------------------
    # browsing_sessions — 5 000 documents
    # -----------------------------------------------------------------------
    print("Inserting browsing_sessions…")
    db.browsing_sessions.drop()
    sessions = []
    for sid in range(1, 5001):
        num_views   = random.randint(1, 8)
        viewed      = random.sample(range(1, 201), min(num_views, 200))
        conversion  = random.random() < 0.22  # 22% conversion rate
        sessions.append({
            "session_id":      sid,
            "customer_id":     random.randint(1, 1000),
            "timestamp":       rand_dt(180),
            "products_viewed": viewed,
            "conversion_flag": conversion,
        })
    db.browsing_sessions.insert_many(sessions)
    db.browsing_sessions.create_index("customer_id")
    db.browsing_sessions.create_index("timestamp")

    print("MongoDB seeding complete ✓")
    client.close()


if __name__ == "__main__":
    run()
