from travel.services.mongo_query import query_with_geo

def get_attractions_geo(center_coords, radius, a_level, travel_styles, limit):
    """
    travel_styles: list hoặc 1 giá trị (tags)
    """

    # --- FILTER ---
    extra_filters = {
        "price_level": {"$lte": a_level}
    }

    if travel_styles:
        extra_filters["tags"] = {
            "$in": travel_styles if isinstance(travel_styles, list) else [travel_styles]
        }

    # --- QUERY ---
    docs = query_with_geo(
        collection_name="travel_attraction",
        center_coords=center_coords,
        radius_km=radius,
        extra_filters=extra_filters,
        projection={
            "_id": 0,
            "business_id": 1,
            "name": 1,
            "has_surge_price": 1,
            "tags": 1,
            "off_weekdays": 1,
            "off_dates": 1,
            "active_hours": 1,
            "priority": 1,
            "rating_bucket": 1,
        },
        sort_fields=[
            ("rating_bucket", -1),
            ("priority", -1),
        ],
        limit=limit
    )

    # --- FORMAT ---
    return [
        {
            "id": d.get("business_id"),
            "name": d.get("name"),
            "has_surge_price": d.get("has_surge_price", False),
            "type": d.get("tags", []),
            "off_weekdays": d.get("off_weekdays", []),
            "off_dates": d.get("off_dates", []),
            "active_hours": d.get("active_hours", []),
            "priority": d.get("priority", 0),
        }
        for d in docs
    ]