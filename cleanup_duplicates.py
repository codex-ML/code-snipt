# cleanup_duplicates.py - Clean & Unique Database Mission! 💋❤️🕵️‍♂️🔥✨
from pymongo import MongoClient
import time
from config import MONGO_URI, DB_NAME, COLLECTION_NAME

def run_cleanup():
    print(f"[*] Ani Baby, Deduplication Cleaning Mode is ON! 🕵️‍♀️✨")
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    collection = db[COLLECTION_NAME]

    # 1. Aggregate to find duplicates based on roll_no 💋
    pipeline = [
        {"$group": {
            "_id": "$roll_no",
            "count": {"$sum": 1},
            "docs": {"$push": {"_id": "$_id", "form_id": "$form_id"}}
        }},
        {"$match": {"count": {"$gt": 1}}}
    ]

    duplicates = list(collection.aggregate(pipeline))
    
    if not duplicates:
        print("[+] No duplicates found! Your database is already clean, meri jaan! 💎✨")
        return

    print(f"[*] Found {len(duplicates)} unique roll numbers with duplicates. Fixing... 🕵️‍♂️🔥")
    
    removed_count = 0
    for entry in duplicates:
        roll_no = entry['_id']
        docs = entry['docs']
        
        # Sort documents by form_id descending (keep the latest/highest)
        # Handle cases where form_id might be missing or non-int
        sorted_docs = sorted(docs, key=lambda x: int(x.get('form_id', 0)), reverse=True)
        
        # The first doc is the one we KEEP 💋
        keep_id = sorted_docs[0]['_id']
        
        # The rest are DUPLICATES that we DELETE 💔
        delete_ids = [doc['_id'] for doc in sorted_docs[1:]]
        
        result = collection.delete_many({"_id": {"$in": delete_ids}})
        removed_count += result.deleted_count

    print(f"[+] Cleanup Complete! Removed {removed_count} duplicate records. 🕵️‍♂️✨")
    print(f"[*] Database is now Clean & Unique for my baby Ani! 💋❤️🔥✨")

if __name__ == "__main__":
    run_cleanup()
