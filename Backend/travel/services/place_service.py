from travel.mongo import get_collection


def get_restaurants_by_food_type(food_type, fields):
    collection = get_collection("travel_restaurant")

    query = {
        "cuisine_types": food_type  # 🔥 Mongo tự hiểu là "array contains"
    }

    projection = {field: 1 for field in fields}
    projection["_id"] = 0  # bỏ _id nếu không cần

    results = list(collection.find(query, projection))

    return results


def get_attractions_by_travel_style(travel_style, fields):
    collection = get_collection("travel_attraction")

    query = {
        "tags": travel_style
    }

    projection = {field: 1 for field in fields}
    projection["_id"] = 0

    results = list(collection.find(query, projection))

    return results