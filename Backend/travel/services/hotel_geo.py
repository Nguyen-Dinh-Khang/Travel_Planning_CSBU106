from travel.services.mongo_query import query_with_geo

def get_hotels_geo(center_coords, radius, h_level, acc_type, limit=20):
    """
    acc_type: int hoặc list[int] (hotel_type)
    """

    # --- FILTER ---
    extra_filters = {
        "price_level": {"$lte": h_level}
    }

    if acc_type:
        extra_filters["hotel_type"] = {
            "$in": acc_type if isinstance(acc_type, list) else [acc_type]
        }

    # --- QUERY ---
    docs = query_with_geo(
        collection_name="travel_hotel",
        center_coords=center_coords,
        radius_km=radius,
        extra_filters=extra_filters,
        projection={
            "_id": 0,
            "business_id": 1,
            "name": 1,
            "has_surge_price": 1,
            "hotel_type": 1,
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
            "type": d.get("hotel_type"),  # int
            "off_weekdays": d.get("off_weekdays", []),
            "off_dates": d.get("off_dates", []),
            "active_hours": d.get("active_hours", []),
            "priority": d.get("priority", 0),
        }
        for d in docs
    ]