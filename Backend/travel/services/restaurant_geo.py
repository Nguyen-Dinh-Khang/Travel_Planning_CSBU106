from travel.services.mongo_query import query_with_geo

def get_restaurants_geo(center_coords, radius, f_level, food_types, limit):
    docs = query_with_geo(
        collection_name="travel_restaurant",
        center_coords=center_coords,
        radius_km=radius,
        extra_filters={
            "price_level": {"$lte": f_level},
            **(
                {"cuisine_types": {"$in": food_types}}
                if food_types else {}
            )
        },
        projection={
            "_id": 0,
            "business_id": 1,
            "name": 1,
            "has_surge_price": 1,
            "cuisine_types": 1,
            "off_weekdays": 1,
            "off_dates": 1,
            "active_hours": 1,
            "priority": 1,
        },
        sort_fields=[
            ("priority", -1),
            ("rating_bucket", -1),
        ],
        limit=limit
    )

    return [
        {
            "id": d.get("business_id"),
            "name": d.get("name"),
            "has_surge_price": d.get("has_surge_price", False),
            "type": d.get("cuisine_types", []),
            "off_weekdays": d.get("off_weekdays", []),
            "off_dates": d.get("off_dates", []),
            "active_hours": d.get("active_hours", []),
            "priority": d.get("priority", 0),
        }
        for d in docs
    ]