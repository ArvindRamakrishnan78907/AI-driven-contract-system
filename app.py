import gradio as gr
import json
import yaml
import matplotlib.pyplot as plt
from evolution_graph import evolution_app
import tempfile
import time
import os

# Bento Box / SaaS Theme CSS
CSS = """
footer {visibility: hidden}
.bento-container {
    max-width: 1200px;
    margin: 20px auto;
    padding: 20px;
}
.header-box {
    margin-bottom: 24px;
    padding: 20px;
    border-bottom: 1px solid #e2e8f0;
}
.bento-card {
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    background: #ffffff !important;
    padding: 24px !important;
    box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1) !important;
    margin-bottom: 16px;
}
.dark .bento-card {
    background: #1e293b !important;
    border-color: #334155 !important;
}
.log-display {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: 0.9rem;
    line-height: 1.6;
    height: 480px;
    overflow-y: auto;
    padding: 15px;
    border-radius: 8px;
    background: #f8fafc;
}
.dark .log-display {
    background: #0f172a;
}
.step-number {
    background: #4f46e5;
    color: white;
    width: 28px;
    height: 28px;
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-weight: bold;
    margin-right: 8px;
}
"""

SAMPLE_API = {
    "openapi": "3.0.0",
    "info": {"title": "Sample Petstore", "version": "1.0.0"},
    "paths": {
        "/items": {
            "get": {
                "responses": {"200": {"description": "OK"}}
            }
        }
    },
    "components": {
        "schemas": {
            "Item": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "name": {"type": "string"}
                }
            }
        }
    }
}

def load_sample():
    return yaml.dump(SAMPLE_API, default_flow_style=False)

def draw_tree(fitness_history):
    if not fitness_history:
        return None
    plt.style.use('ggplot') 
    fig, ax = plt.subplots(figsize=(8, 4))
    
    ax.plot(range(len(fitness_history)), fitness_history, marker='o', color='#4f46e5', linewidth=3, markersize=8)
    ax.set_title("API Evolution Fitness Trend", fontsize=14, fontweight='bold')
    ax.set_xlabel("Generation")
    ax.set_ylabel("Fitness Score")
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    plt.savefig(tmp.name, format='png', dpi=100)
    plt.close()
    return tmp.name

def evolve_ui(file_input, text_input, progress=gr.Progress()):
    try:
        if file_input:
            with open(file_input.name, 'r') as f:
                content = f.read()
                starter_spec = json.loads(content) if file_input.name.endswith('.json') else yaml.safe_load(content)
        elif text_input and text_input.strip():
            starter_spec = json.loads(text_input) if text_input.strip().startswith('{') else yaml.safe_load(text_input)
        else:
            with open("openapi_starter.json", "r") as f:
                starter_spec = json.load(f)
    except Exception as e:
        yield f"### ❌ Error Loading Data\n{str(e)}", None, None
        return

    config = {"configurable": {"thread_id": f"ui_{int(time.time())}"}}
    inputs = {"current_spec": starter_spec}
    
    log_text = "### ⚙️ Initializing AI Agents...\nPreparing the negotiation environment."
    yield log_text, None, None
    
    current_img = None
    current_download = None
    max_gens = 4 # Hardcoded in evolution_graph.py

    for event in evolution_app.stream(inputs, config=config, stream_mode="values"):
        gen = event.get("generation", 0)
        cycle_outs = event.get("cycle_outputs", [])
        fit_hist = event.get("fitness_history", [])
        current_spec = event.get("current_spec", starter_spec)
        
        progress(gen / max_gens, desc=f"Evaluating Generation {gen}")
        
        if cycle_outs and gen > 0:
            latest = cycle_outs[-1]
            log_text += f"\n\n---\n### 🧬 Generation {gen}\n"
            log_text += f"**Fitness Score:** `{latest['fitness']}`\n\n"
            
            debate = latest['debate_summary']
            log_text += f"**Agent Debate:**\n{debate}\n\n"
            log_text += "**Decision:** " + ("✅ Patch Applied" if latest['patch_applied'] != "None" else "❌ Proposal Rejected")
            
            # Real-time update for plot
            if fit_hist:
                current_img = draw_tree(fit_hist)
            
            # Real-time update for download
            tmp_spec = tempfile.NamedTemporaryFile(delete=False, suffix=".yaml", mode='w')
            yaml.dump(current_spec, tmp_spec)
            tmp_spec.close()
            current_download = tmp_spec.name
            
        yield log_text, current_img, current_download
        
    log_text += "\n\n### 🏆 Process Complete\nThe contract is optimized and ready for deployment."
    yield log_text, current_img, current_download

# Main Bento Box Dashboard
with gr.Blocks(title="EvoContract Pro", css=CSS, theme=gr.themes.Soft(primary_hue="indigo", secondary_hue="slate")) as demo:
    with gr.Column(elem_classes="bento-container"):
        with gr.Column(elem_classes="header-box"):
            gr.Markdown("# 🧩 EvoContract Optimizer")
            gr.Markdown("Transform static API specs into self-healing, evolving contracts via Multi-Agent AI.")

        with gr.Row():
            with gr.Column(scale=1):
                with gr.Group(elem_classes="bento-card"):
                    gr.Markdown("### <span class='step-number'>1</span> Data Ingest")
                    gr.Markdown("*Upload or paste your OpenAPI specification to begin.*")
                    file_input = gr.File(label="Upload OpenAPI File (.json/.yaml)")
                    text_input = gr.Textbox(label="Or Paste Specification", placeholder="Paste your spec here...", lines=10)
                    load_sample_btn = gr.Button("Load Sample API", variant="secondary")
                
                with gr.Group(elem_classes="bento-card"):
                    gr.Markdown("### <span class='step-number'>2</span> Action Center")
                    start_btn = gr.Button("START EVOLUTION CYCLE", variant="primary", size="lg")
                    gr.Markdown("*Triggers AI agents to mutate, debate, and select the best contract version.*")

            with gr.Column(scale=2):
                with gr.Group(elem_classes="bento-card"):
                    gr.Markdown("### <span class='step-number'>3</span> Live Agent Logic")
                    log_out = gr.Markdown(value="Waiting for ignition...", elem_classes="log-display")

        with gr.Row():
            with gr.Column(scale=1):
                with gr.Group(elem_classes="bento-card"):
                    gr.Markdown("### <span class='step-number'>4</span> Fitness Analytics")
                    plot_out = gr.Image(label="Trend visualization", show_label=False, container=False)
            
            with gr.Column(scale=1):
                with gr.Group(elem_classes="bento-card"):
                    gr.Markdown("### <span class='step-number'>5</span> Export Result")
                    download_btn = gr.File(label="Download Optimized YAML")
                    gr.Markdown("Ready for Git/CI synchronization.")

    load_sample_btn.click(fn=load_sample, outputs=text_input)
    
    start_btn.click(
        fn=evolve_ui, 
        inputs=[file_input, text_input], 
        outputs=[log_out, plot_out, download_btn]
    )

if __name__ == "__main__":
    demo.launch(server_name='127.0.0.1', server_port=7882, show_api=False)

