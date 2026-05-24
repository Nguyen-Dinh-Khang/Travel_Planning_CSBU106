def query_with_geo(
    collection_name,
    center_coords,
    radius_km,
    extra_filters,
    projection,
    sort_fields,
    limit
):
    from travel.mongo import get_collection

    col = get_collection(collection_name)

    query = {
        "location": {
            "$geoWithin": {
                "$centerSphere": [center_coords, radius_km / 6378.1]
            }
        }
    }

    query.update(extra_filters)

    docs = list(
        col.find(query, projection)
        .sort(sort_fields)
        .limit(limit)
    )

    return docs