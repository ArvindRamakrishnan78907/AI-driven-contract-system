import json
from evolution_graph import evolution_app

def evolve():
    with open("openapi_starter.json", "r") as f:
        starter_spec = json.load(f)
        
    print("[*] Starting EvoContract...")
    print("[*] Initial Spec loaded.")
    
    config = {"configurable": {"thread_id": "evo_1"}}
    
    # Run the graph
    inputs = {"current_spec": starter_spec}
    for event in evolution_app.stream(inputs, config=config, stream_mode="values"):
        gen = event.get("generation", 0)
        print(f"\n--- Generation {gen} ---")
        if "debate_history" in event and event["debate_history"]:
            print("Latest Debate:", event["debate_history"][-1])
            
        if "fitness_history" in event and event["fitness_history"]:
            print("Fitness:", event["fitness_history"][-1])
            
    final_state = evolution_app.get_state(config)
    print("\n[*] Evolution Complete.")
    print("Final Fitness History:", final_state.values.get("fitness_history", []))
    print("Total Patches Applied:", len(final_state.values.get("patches", [])))

    with open("final_openapi.json", "w") as f:
        json.dump(final_state.values.get("current_spec", {}), f, indent=2)

if __name__ == "__main__":
    evolve()
