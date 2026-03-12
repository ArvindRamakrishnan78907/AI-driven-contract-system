import json
import yaml
import tempfile
import networkx as nx
from evolution_graph import evolution_app

def run_evolution():
    with open("openapi_starter.json", "r") as f:
        starter_spec = json.load(f)
        
    config = {"configurable": {"thread_id": "cli_1"}}
    inputs = {"current_spec": starter_spec}
    
    print("# Evolution Log\n")
    
    for event in evolution_app.stream(inputs, config=config, stream_mode="values"):
        gen = event.get("generation", 0)
        
        cycle_outs = event.get("cycle_outputs", [])
        if cycle_outs and gen > 0:
            latest = cycle_outs[-1]
            print(f"\n## Generation {gen}")
            print(f"**Fitness:** {latest['fitness']}")
            print(f"**Debate Summary:**\n{latest['debate_summary']}\n")
            
            # YAML diff conceptual (just show the patch and old vs new)
            print(f"**Applied Patch:** {latest['patch_applied']}\n")
            
    final_state = evolution_app.get_state(config)
    
    fit_hist = final_state.values.get("fitness_history", [])
    print(f"\nFitness History: {fit_hist}")

    final_spec = final_state.values.get("current_spec", {})
    
    # Save YAML
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".yaml", mode='w')
    yaml.dump(final_spec, tmp)
    tmp.close()
    
    print(f"\nFinal Specification dumped to: {tmp.name}")

if __name__ == "__main__":
    run_evolution()
