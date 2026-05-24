from travel.mongo import get_db
from pymongo import ReturnDocument

def get_next_id(name: str):
    db = get_db()

    counter = db.counters.find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER
    )

    return counter["seq"]