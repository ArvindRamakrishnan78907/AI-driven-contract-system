from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional

from fastapi import FastAPI, HTTPException

# Run manually or via sandbox.py
app = FastAPI(title="Toy API")

class Item(BaseModel):
    id: int
    name: str
    price: float
    tags: Optional[list[str]] = None

@app.post("/items")
def create_item(item: Item):
    if item.price < 0:
        raise HTTPException(status_code=400, detail="Price must be positive")
    return {"status": "success", "item": item.model_dump()}

# To generate openapi.json:
# uvicorn toy_fastapi:app --port 8000 &
# curl http://127.0.0.1:8000/openapi.json > openapi_starter.json
