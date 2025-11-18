import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
from bson import ObjectId

app = FastAPI(title="Coffee&Sons API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "Coffee&Sons backend is running"}

@app.get("/test")
def test_database():
    """Test endpoint to check if database is available and accessible"""
    response = {
        "backend": "✅ Running",
        "database": "❌ Not Available",
        "database_url": None,
        "database_name": None,
        "connection_status": "Not Connected",
        "collections": []
    }
    
    try:
        from database import db
        if db is not None:
            response["database"] = "✅ Available"
            response["database_url"] = "✅ Configured"
            response["database_name"] = db.name if hasattr(db, 'name') else "✅ Connected"
            response["connection_status"] = "Connected"
            try:
                collections = db.list_collection_names()
                response["collections"] = collections[:10]
                response["database"] = "✅ Connected & Working"
            except Exception as e:
                response["database"] = f"⚠️  Connected but Error: {str(e)[:50]}"
        else:
            response["database"] = "⚠️  Available but not initialized"
    except ImportError:
        response["database"] = "❌ Database module not found (run enable-database first)"
    except Exception as e:
        response["database"] = f"❌ Error: {str(e)[:50]}"
    
    import os
    response["database_url"] = "✅ Set" if os.getenv("DATABASE_URL") else "❌ Not Set"
    response["database_name"] = "✅ Set" if os.getenv("DATABASE_NAME") else "❌ Not Set"
    
    return response

# Public API models for simple interactions
class CreateOrderItem(BaseModel):
    item_id: str
    quantity: int = 1

class CreateOrder(BaseModel):
    customer_name: str
    customer_email: str | None = None
    items: List[CreateOrderItem]
    notes: str | None = None

@app.get("/api/menu")
def get_menu():
    """Return featured menu items for the landing plus categories"""
    try:
        from database import db
    except Exception:
        raise HTTPException(status_code=500, detail="Database not configured")

    items = list(db["menuitem"].find({}))
    # map _id to string
    for it in items:
        it["_id"] = str(it.get("_id"))
    categories = sorted(list({it.get("category", "Other") for it in items}))
    featured = [it for it in items if it.get("featured")]
    return {"items": items, "categories": categories, "featured": featured[:6]}

@app.post("/api/order")
def create_order(payload: CreateOrder):
    try:
        from database import db
    except Exception:
        raise HTTPException(status_code=500, detail="Database not configured")

    # Validate ObjectIds
    for oi in payload.items:
        if not ObjectId.is_valid(oi.item_id):
            raise HTTPException(status_code=400, detail=f"Invalid item_id: {oi.item_id}")

    order_doc = {
        "customer_name": payload.customer_name,
        "customer_email": payload.customer_email,
        "items": [{"item_id": ObjectId(oi.item_id), "quantity": oi.quantity} for oi in payload.items],
        "notes": payload.notes,
    }

    result = db["order"].insert_one(order_doc)
    return {"order_id": str(result.inserted_id), "status": "received"}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
