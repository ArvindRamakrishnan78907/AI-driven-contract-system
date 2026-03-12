from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
import json

from agents import mutator_agent, provider_agent, consumer_agent, oracle_agent, apply_patch, MutationProposal
import sandbox

class GraphState(TypedDict):
    current_spec: Dict[str, Any]
    patches: List[Dict[str, Any]]
    debate_history: List[str]
    probe_results: List[Dict[str, Any]]
    fitness_history: List[int]
    generation: int
    cycle_outputs: List[Dict[str, Any]]

def load_spec(state: GraphState):
    """Initial node."""
    return {"generation": 0, "patches": [], "debate_history": [], "probe_results": [], "fitness_history": [], "cycle_outputs": []}

def validate_spec(spec: Dict[str, Any]) -> List[str]:
    """Basic OAS 3.0 validation."""
    errors = []
    if "openapi" not in spec:
        errors.append("Missing 'openapi' version field.")
    if "info" not in spec:
        errors.append("Missing 'info' object.")
    if "paths" not in spec:
        errors.append("Missing 'paths' object.")
    return errors

def mutate_and_debate(state: GraphState):
    """Get a proposal and debate it."""
    spec = state["current_spec"]
    
    proposal = mutator_agent(spec)
    provider_res = provider_agent(spec, proposal)
    consumer_res = consumer_agent(spec, proposal)
    oracle_res = oracle_agent(spec, proposal)
    
    # Try applying the patch in a sandbox first
    tentative_spec = apply_patch(spec, proposal.patch)
    val_errors = validate_spec(tentative_spec)
    
    raw_responses = (
        f"<details>\n<summary>🔍 Raw Agent Responses (JSON)</summary>\n\n"
        f"**Mutator:**\n```json\n{json.dumps(proposal.model_dump(), indent=2)}\n```\n\n"
        f"**Provider:**\n```json\n{json.dumps(provider_res.model_dump(), indent=2)}\n```\n\n"
        f"**Consumer:**\n```json\n{json.dumps(consumer_res.model_dump(), indent=2)}\n```\n\n"
        f"**Oracle:**\n```json\n{json.dumps(oracle_res.model_dump(), indent=2)}\n```\n"
        f"</details>"
    )
    
    debate_summary = (
        f"### 🎯 Proposal: {proposal.patch.op} {proposal.patch.path}\n"
        f"**Value:** `{proposal.patch.value}`\n\n"
        f"**💡 Rationale:** {proposal.rationale}\n\n"
        f"| Agent | Vote | Opinion |\n"
        f"| :--- | :--- | :--- |\n"
        f"| 🏗️ Provider | {'✅' if provider_res.approval_vote else '❌'} | {provider_res.opinion} |\n"
        f"| 👤 Consumer | {'✅' if consumer_res.approval_vote else '❌'} | {consumer_res.opinion} (Score: {consumer_res.usability_score}) |\n"
        f"| ⚖️ Oracle | {'✅' if oracle_res.approval_vote else '❌'} | {oracle_res.opinion} |\n\n"
        f"{raw_responses}\n\n"
    )
    
    if val_errors:
        debate_summary += f"> [!WARNING]\n> **OAS Validation Failed:** {', '.join(val_errors)}\n\n"
        approved = False
    else:
        debate_summary += "> [!NOTE]\n> **OAS Validation Passed** ✅\n\n"
        approved = oracle_res.approval_vote
    
    new_spec = spec
    new_patches = list(state.get("patches", []))
    
    if approved:
        new_spec = tentative_spec
        new_patches.append(proposal.patch.model_dump())
        
    hist = list(state.get("debate_history", []))
    hist.append(debate_summary)
    
    return {
        "current_spec": new_spec, 
        "patches": new_patches, 
        "debate_history": hist,
        "_current_proposal": proposal.model_dump(),
        "_consumer_score": consumer_res.usability_score,
        "_approved": approved
    }

def calculate_doc_coverage(spec: Dict) -> int:
    """Calculate a score based on presence of descriptions and examples."""
    score = 0
    components = spec.get("components", {})
    schemas = components.get("schemas", {})
    for name, schema in schemas.items():
        props = schema.get("properties", {})
        for p_name, p_val in props.items():
            if "description" in p_val:
                score += 2
            if "example" in p_val:
                score += 2
        if "description" in schema:
            score += 5
    return score

def probe_and_score(state: GraphState):
    """Run sandbox and score."""
    spec = state["current_spec"]
    gen = state.get("generation", 0) + 1
    
    sandbox_res = sandbox.run_all_probes(spec)
    
    # Fitness Calculation
    unexpected = sandbox_res["unexpected_2xx"]
    avg_lat = sandbox_res["avg_latency"]
    
    # Penalties
    # -10 per unexpected 2xx (security/integrity risk)
    # -1 per 50ms of latency (performance)
    lat_penalty = int(avg_lat // 50)
    
    # Bonuses
    consumer_score = state.get("_consumer_score", 5)
    doc_bonus = calculate_doc_coverage(spec)
    
    fitness = -(unexpected * 10) - lat_penalty + (consumer_score * 2) + doc_bonus
    
    f_hist = list(state.get("fitness_history", []))
    f_hist.append(fitness)
    
    p_res = list(state.get("probe_results", []))
    p_res.append(sandbox_res)
    
    patches_applied = state.get("patches", [])
    last_patch = patches_applied[-1] if state.get("_approved", False) and patches_applied else "None"
    
    cycle_out = {
        "generation": gen,
        "fitness": fitness,
        "patch_applied": last_patch,
        "debate_summary": state["debate_history"][-1] if state.get("debate_history") else "",
        "spec_snapshot": spec
    }
    
    c_outs = list(state.get("cycle_outputs", []))
    c_outs.append(cycle_out)
    
    return {
        "generation": gen, 
        "fitness_history": f_hist, 
        "probe_results": p_res,
        "cycle_outputs": c_outs
    }

def check_cycle(state: GraphState):
    gen = state.get("generation", 0)
    if gen >= 4:
        return "end"
    return "continue"

def build_graph():
    workflow = StateGraph(GraphState)
    
    workflow.add_node("load", load_spec)
    workflow.add_node("debate", mutate_and_debate)
    workflow.add_node("probe", probe_and_score)
    
    workflow.set_entry_point("load")
    workflow.add_edge("load", "debate")
    workflow.add_edge("debate", "probe")
    
    workflow.add_conditional_edges(
        "probe",
        check_cycle,
        {
            "continue": "debate",
            "end": END
        }
    )
    
    memory = MemorySaver()
    app = workflow.compile(checkpointer=memory)
    return app

evolution_app = build_graph()
