import threading
import time
import requests
import uvicorn
from pydantic import BaseModel, Field
from typing import List, Dict, Any
import json
import os
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

import random

def safe_invoke(chain, inputs):
    retries = 5
    delay = 15
    for i in range(retries):
        try:
            # Add a delay between any calls to avoid immediate queue full
            time.sleep(random.uniform(5, 10))
            return chain.invoke(inputs)
        except Exception as e:
            print(f"LLM Call Error: {e}. Retrying in {delay} seconds... (Attempt {i+1}/{retries})")
            time.sleep(delay)
            delay *= 2
    return "MOCK_FALLBACK"

# Use Pollinations AI OpenAI-compatible endpoint with openai model
llm = ChatOpenAI(
    model="openai", 
    base_url="https://text.pollinations.ai/openai", 
    api_key="pollinations"
)

class ServerThread(threading.Thread):
    def __init__(self, app, port, shutdown_event):
        threading.Thread.__init__(self)
        self.port = port
        self.shutdown_event = shutdown_event
        # Quiet logging
        config = uvicorn.Config(app, host="127.0.0.1", port=self.port, log_config=None)
        self.server = uvicorn.Server(config)

    def run(self):
        self.server.run()

    def stop(self):
        self.server.should_exit = True
        self.shutdown_event.set()

class ProbeResult(BaseModel):
    payload: Dict[str, Any]
    status_code: int
    latency_ms: float
    error: str = ""

FIXED_PROBES = [
    # Valid
    {"id": 1, "name": "ValidItem", "price": 10.0, "tags": ["sale"]},
    {"id": 2, "name": "NoTags", "price": 5.0},
    # Invalid
    {"id": 3, "name": "NegativePrice", "price": -5.0}, # App logic 400
    {"id": 4, "name": "MissingPrice", "tags": []}, # 422
    {"id": "str_id", "name": "BadId", "price": 1.0}, # 422
    {"id": 5, "price": 1.0}, # Missingname 422
    {}, # Empty 422
    {"id": 6, "name": "X", "price": 0, "tags": [1, 2]} # Bad tags 422
]

class LLMProbes(BaseModel):
    probes: List[Dict[str, Any]] = Field(description="List of 4 edge-case JSON payloads")

def extract_json(text: str) -> Dict:
    import json
    import re
    try:
        data = json.loads(text)
        if isinstance(data, list) and len(data) > 0:
            return data[0] if isinstance(data[0], dict) else data
        return data if isinstance(data, dict) else {}
    except:
        pass
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, list) and len(data) > 0:
                return data[0] if isinstance(data[0], dict) else data
            return data if isinstance(data, dict) else {}
        except:
            pass
    return {}

def generate_llm_probes(current_spec: Dict) -> List[Dict]:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an adversarial testing agent. Generate exactly 4 EDGE CASE JSON payloads to test the provided OpenAPI schema. Return ONLY a JSON object with a 'probes' key containing a list of 4 objects."),
        ("user", "Spec:\n{spec}")
    ])
    chain = prompt | llm
    try:
        res = safe_invoke(chain, {"spec": json.dumps(current_spec)})
        if res == "MOCK_FALLBACK":
            print("Using Mock Probes Fallback")
            return [
                {"id": 101, "name": "MockExtra", "price": 20.0},
                {"id": 102, "name": "Adversarial", "price": -1.0}
            ]
        data = extract_json(res.content)
        obj = LLMProbes.model_validate(data)
        return obj.probes
    except Exception as e:
        print(f"Error generating LLM probes: {e}")
        return []

import jsonschema

def get_item_schema(spec: Dict) -> Dict:
    """Extract Item schema from OpenAPI spec for validation."""
    try:
        # Simplistic extraction for this demo
        # OAS 3.0 path: /components/schemas/Item
        components = spec.get("components", {})
        schemas = components.get("schemas", {})
        item_schema = schemas.get("Item", {})
        
        # We need to resolve local $ref if any, but since this is a flat spec, skip for now
        # Add components to definitions for jsonschema if needed
        full_schema = copy.deepcopy(item_schema)
        if schemas:
            full_schema["definitions"] = schemas
            
        return full_schema
    except:
        return {}

def run_all_probes(current_spec: Dict) -> Dict:
    import toy_fastapi
    import copy
    
    schema = get_item_schema(current_spec)
    
    shutdown_event = threading.Event()
    server_thread = ServerThread(toy_fastapi.app, 8000, shutdown_event)
    server_thread.start()
    
    # Wait for server to be ready
    time.sleep(1)
    
    results = []
    unexpected_2xx = 0
    total_latency = 0.0
    
    try:
        llm_probes = generate_llm_probes(current_spec)
        all_probes = FIXED_PROBES + llm_probes
        
        for payload in all_probes:
            start = time.time()
            try:
                resp = requests.post("http://127.0.0.1:8000/items", json=payload, timeout=2)
                latency = (time.time() - start) * 1000
                total_latency += latency
                
                results.append(ProbeResult(
                    payload=payload, 
                    status_code=resp.status_code, 
                    latency_ms=latency
                ))
                
                # Check for unexpected 2xx
                if resp.status_code in (200, 201):
                    is_valid = True
                    if schema:
                        try:
                            # Note: jsonschema might need some adjustments for OAS specific types (like 'int' vs 'integer')
                            # but usually 'integer' is standard in both.
                            jsonschema.validate(instance=payload, schema=schema)
                        except jsonschema.ValidationError:
                            is_valid = False
                    
                    # Also include our hardcoded sanity checks (domain specific)
                    if not is_valid or payload.get("price", 0) < 0:
                        unexpected_2xx += 1

            except Exception as e:
                results.append(ProbeResult(payload=payload, status_code=0, latency_ms=0, error=str(e)))
                
    finally:
        server_thread.stop()
        server_thread.join(timeout=2)
        
    avg_latency = total_latency / len(results) if results else 0
    
    return {
        "results": [r.model_dump() for r in results],
        "unexpected_2xx": unexpected_2xx,
        "avg_latency": avg_latency
    }
