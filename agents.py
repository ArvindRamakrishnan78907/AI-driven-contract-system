import copy
import json
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, field_validator
import os
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

# Use Pollinations AI OpenAI-compatible endpoint with openai model
llm = ChatOpenAI(
    model="openai", 
    base_url="https://text.pollinations.ai/openai", 
    api_key="pollinations"
)

class Patch(BaseModel):
    op: str = Field(description="Operation: 'add', 'remove', or 'replace'")
    path: str = Field(description="JSON pointer path (e.g., '/components/schemas/Item/required/0')")
    value: Any = Field(description="Value to add or replace", default=None)

class MutationProposal(BaseModel):
    rationale: str = Field(description="Why this mutation is proposed")
    patch: Patch

    @field_validator("patch", mode="before")
    @classmethod
    def unwrap_patch_list(cls, v):
        if isinstance(v, list) and len(v) > 0:
            return v[0]
        return v

class AgentDecision(BaseModel):
    opinion: str = Field(description="Agent's thoughts on the payload or proposal")
    approval_vote: bool = Field(description="True if approved, False if rejected")
    usability_score: int = Field(description="Rating from 0 to 10 on ease of use. Only Consumer scores >0", default=0)

import time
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

def extract_json(text: str) -> Dict:
    """Robustly extract JSON from a string that might contain markdown or other filler."""
    import re
    # Remove markdown code blocks if present
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*', '', text)
    text = text.strip()
    
    try:
        data = json.loads(text)
        if isinstance(data, list) and len(data) > 0:
            return data[0] if isinstance(data[0], dict) else data
        return data if isinstance(data, dict) else {}
    except:
        pass
    
    # Try finding first { and last }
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

def mutator_agent(current_spec: Dict) -> MutationProposal:
    # Detect industry domain from the spec title to guide mutations
    title = current_spec.get("info", {}).get("title", "")
    domain_hint = ""
    if any(k in title.lower() for k in ["patient", "health", "hospital", "fhir"]):
        domain_hint = "This is a HEALTHCARE API. Prioritise HIPAA compliance, PHI protection, audit logging fields, and HL7 FHIR alignment."
    elif any(k in title.lower() for k in ["bank", "transfer", "account", "payment"]):
        domain_hint = "This is a BANKING/FINTECH API. Prioritise PCI-DSS compliance, ISO 20022, idempotency keys, transaction limits, and IFSC/SWIFT validation."
    elif any(k in title.lower() for k in ["order", "cart", "product", "ecommerce", "shop"]):
        domain_hint = "This is an E-COMMERCE API. Prioritise inventory race conditions, payment idempotency, SKU validation, and return/refund policies."
    elif any(k in title.lower() for k in ["shipment", "fleet", "logistics", "tracking", "delivery"]):
        domain_hint = "This is a LOGISTICS API. Prioritise AWB/tracking ID formats, weight/dimension validation, GPS coordinate formats, and SLA-driven service levels."
    elif any(k in title.lower() for k in ["sensor", "iot", "device", "telemetry"]):
        domain_hint = "This is an IoT API. Prioritise rate limiting, device provisioning security, timestamp precision, SI unit validation, and data quality flags."
    elif any(k in title.lower() for k in ["employee", "hr", "payroll", "leave", "hrms"]):
        domain_hint = "This is an HR API. Prioritise GDPR data minimisation, PAN/Aadhaar masking, audit trails, Indian labour law compliance, and role-based access."
    elif any(k in title.lower() for k in ["citizen", "government", "grievance", "certificate"]):
        domain_hint = "This is a GOVERNMENT API. Prioritise Aadhaar standards, MeitY guidelines, grievance SLA fields, document authenticity, and accessibility."
    elif any(k in title.lower() for k in ["telecom", "subscriber", "msisdn", "plan"]):
        domain_hint = "This is a TELECOM API. Prioritise E.164 phone number format, TM Forum Open API alignment, billing cycle accuracy, and roaming flags."
    elif any(k in title.lower() for k in ["insurance", "policy", "claim", "premium"]):
        domain_hint = "This is an INSURANCE API. Prioritise IRDAI compliance, claim deduplication, nominee validation, sum-insured limits, and document proof requirements."
    elif any(k in title.lower() for k in ["saas", "workspace", "tenant", "billing", "webhook"]):
        domain_hint = "This is a SaaS API. Prioritise multi-tenancy isolation, webhook signature verification, audit log completeness, RBAC clarity, and idempotency."

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         f"You are the Mutator agent — an expert API architect evolving OpenAPI 3.0 specifications.\n\n"
         f"{'DOMAIN CONTEXT: ' + domain_hint if domain_hint else ''}\n\n"
         "Propose EXACTLY ONE high-value structural change that improves the spec. Choose from:\n"
         "- Add strict validation (minLength/maxLength, minimum/maximum, pattern regex, format)\n"
         "- Add missing 4xx/5xx error responses (401, 403, 404, 409, 422, 429)\n"
         "- Add descriptive 'description' and 'example' fields to parameters or schemas\n"
         "- Add 'required' fields to enforce data integrity\n"
         "- Add or refine security scheme (OAuth2, apiKey, bearer JWT)\n"
         "- Add pagination parameters (page, pageSize, cursor)\n"
         "- Add rate-limiting or idempotency-key headers\n"
         "- Refine enum values for more specific domain alignment\n\n"
         "Return ONLY a JSON object with 'rationale' (string) and 'patch' (JSON Patch object with 'op', 'path', 'value')."),
        ("user", "Current Spec:\n{spec}\n\nProvide the mutation as a valid JSON patch.")
    ])
    chain = prompt | llm
    res = safe_invoke(chain, {"spec": json.dumps(current_spec, indent=2)})

    
    if res == "MOCK_FALLBACK":
        print("Using Mock Mutator Fallback")
        return MutationProposal(
            rationale="Automated evolution increment", 
            patch=Patch(op="add", path="/components/schemas/Item/properties/version", value="1.0.1")
        )
        
    data = extract_json(res.content)
    try:
        return MutationProposal.model_validate(data)
    except Exception as e:
        print(f"MutationProposal validation error: {e}. Raw: {res.content}")
        return MutationProposal(rationale="Recovery mutation", patch=Patch(op="add", path="/info/x-evolution", value="failed_parse"))

def provider_agent(current_spec: Dict, proposal: MutationProposal) -> AgentDecision:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are the Provider agent, representing the backend development team. "
                   "Evaluate the proposed mutation for implementation feasibility and backward compatibility. "
                   "Does it break existing database schemas? Is it too complex to implement? "
                   "Return ONLY a JSON object with 'opinion' (string) and 'approval_vote' (boolean)."),
        ("user", "Current Spec:\n{spec}\n\nProposed Mutation:\n{proposal}\n\nEvaluate.")
    ])
    chain = prompt | llm
    res = safe_invoke(chain, {"spec": json.dumps(current_spec, indent=2), "proposal": json.dumps(proposal.model_dump(), indent=2)})
    
    if res == "MOCK_FALLBACK":
        return AgentDecision(opinion="Mock: Looks safe.", approval_vote=True)
        
    data = extract_json(res.content)
    try:
        return AgentDecision.model_validate(data)
    except Exception as e:
        return AgentDecision(opinion="Parsing failed", approval_vote=False)

def consumer_agent(current_spec: Dict, proposal: MutationProposal) -> AgentDecision:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are the Consumer agent, representing frontend developers and API users. "
                   "Evaluate the proposed mutation for Developer Experience (DX) and usability. "
                   "Does it make the API easier to understand? Does it add helpful documentation or examples? "
                   "Provide a 'usability_score' from 0-10. "
                   "Return ONLY a JSON object with 'opinion', 'approval_vote', and 'usability_score'."),
        ("user", "Current Spec:\n{spec}\n\nProposed Mutation:\n{proposal}\n\nEvaluate.")
    ])
    chain = prompt | llm
    res = safe_invoke(chain, {"spec": json.dumps(current_spec, indent=2), "proposal": json.dumps(proposal.model_dump(), indent=2)})
    
    if res == "MOCK_FALLBACK":
        return AgentDecision(opinion="Mock: DX improved.", approval_vote=True, usability_score=8)
        
    data = extract_json(res.content)
    try:
        return AgentDecision.model_validate(data)
    except Exception as e:
        return AgentDecision(opinion="Parsing failed", approval_vote=True, usability_score=5)

def oracle_agent(current_spec: Dict, proposal: MutationProposal) -> AgentDecision:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are the Oracle agent, an expert in OpenAPI standards. "
                   "Evaluate if the proposed change adheres to OAS 3.0 standards and ensures overall architectural consistency. "
                   "Your word is final on technical validity. "
                   "Return ONLY a JSON object with 'opinion', 'approval_vote', and 'usability_score' (0 if N/A)."),
        ("user", "Current Spec:\n{spec}\n\nProposed Mutation:\n{proposal}\n\nEvaluate.")
    ])
    chain = prompt | llm
    res = safe_invoke(chain, {"spec": json.dumps(current_spec, indent=2), "proposal": json.dumps(proposal.model_dump(), indent=2)})
    
    if res == "MOCK_FALLBACK":
        return AgentDecision(opinion="Mock: Valid OAS.", approval_vote=True)
        
    data = extract_json(res.content)
    try:
        return AgentDecision.model_validate(data)
    except Exception as e:
        return AgentDecision(opinion="Parsing failed", approval_vote=False)

def apply_patch(spec: Dict, patch: Patch) -> Dict:
    """Minimal JSON Patch implemention for prototype constraints"""
    new_spec = copy.deepcopy(spec)
    parts = [p for p in patch.path.split('/') if p]
    target = new_spec
    
    try:
        # Navigate to the parent object/list
        for p in parts[:-1]:
            if isinstance(target, list):
                target = target[int(p)]
            else:
                target = target.setdefault(p, {})
                
        last = int(parts[-1]) if isinstance(target, list) else parts[-1]
        
        if patch.op == 'add':
            if isinstance(target, list):
                target.insert(last, patch.value)
            else:
                target[last] = patch.value
        elif patch.op == 'replace':
            target[last] = patch.value
        elif patch.op == 'remove':
            if isinstance(target, list):
                target.pop(last)
            else:
                del target[last]
    except Exception as e:
        print(f"[!] Patch application failed: {e}")
        return spec # return original if err
    return new_spec
