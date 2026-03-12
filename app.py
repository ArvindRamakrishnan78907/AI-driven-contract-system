import gradio as gr
import json
import yaml
import matplotlib.pyplot as plt
import numpy as np
from evolution_graph import evolution_app
import tempfile
import time
import os

# ─── Premium CSS ──────────────────────────────────────────────────────────────
CSS = """
footer { visibility: hidden }
.hero-banner {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 50%, #a21caf 100%);
    border-radius: 16px;
    padding: 28px 36px;
    margin-bottom: 20px;
}
.glass-card {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 16px !important;
    padding: 22px !important;
    backdrop-filter: blur(12px) !important;
    margin-bottom: 14px;
}
.step-badge { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.step-num {
    background: linear-gradient(135deg, #4f46e5, #7c3aed);
    color: white; width: 30px; height: 30px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; font-size: 0.9rem; flex-shrink: 0;
    box-shadow: 0 0 10px rgba(79,70,229,0.5);
}
.log-display {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.85rem; line-height: 1.7;
    height: 480px; overflow-y: auto; padding: 16px;
    border-radius: 10px; background: #020617 !important;
    border: 1px solid rgba(255,255,255,0.06) !important;
}
.status-bar {
    background: rgba(79,70,229,0.12);
    border: 1px solid rgba(79,70,229,0.25);
    border-radius: 8px; padding: 9px 14px;
    font-size: 0.83rem; color: #a78bfa; margin-top: 8px;
}
"""

# ─── Sample Presets ───────────────────────────────────────────────────────────
SAMPLES = {
    "🛍️ PetStore API": {
        "openapi": "3.0.0",
        "info": {"title": "PetStore API", "version": "1.0.0", "description": "Simple pet management API."},
        "paths": {
            "/pets": {
                "get": {"summary": "List pets", "responses": {"200": {"description": "List of pets"}}},
                "post": {"summary": "Create pet", "responses": {"201": {"description": "Created"}}}
            },
            "/pets/{id}": {
                "get": {
                    "summary": "Get pet",
                    "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                    "responses": {"200": {"description": "Pet details"}, "404": {"description": "Not found"}}
                }
            }
        },
        "components": {"schemas": {"Pet": {"type": "object", "required": ["name"], "properties": {
            "id": {"type": "integer"}, "name": {"type": "string"},
            "status": {"type": "string", "enum": ["available", "pending", "sold"]}
        }}}}
    },
    "🔐 Auth Service": {
        "openapi": "3.0.0",
        "info": {"title": "Auth Service", "version": "2.0.0", "description": "JWT authentication service."},
        "paths": {
            "/auth/login": {
                "post": {
                    "summary": "Login",
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/LoginRequest"}}}},
                    "responses": {"200": {"description": "Token returned"}, "401": {"description": "Unauthorized"}}
                }
            },
            "/auth/refresh": {
                "post": {"summary": "Refresh token", "responses": {"200": {"description": "New token"}}}
            }
        },
        "components": {"schemas": {"LoginRequest": {"type": "object", "required": ["username", "password"], "properties": {
            "username": {"type": "string", "minLength": 3},
            "password": {"type": "string", "minLength": 8, "format": "password"}
        }}}}
    },
    "📦 Inventory Service": {
        "openapi": "3.0.0",
        "info": {"title": "Inventory Service", "version": "1.2.0", "description": "Product inventory management."},
        "paths": {
            "/products": {
                "get": {"summary": "List products", "responses": {"200": {"description": "OK"}}},
                "post": {"summary": "Add product", "responses": {"201": {"description": "Created"}}}
            },
            "/products/{id}/stock": {
                "put": {
                    "summary": "Update stock",
                    "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                    "responses": {"200": {"description": "Updated"}}
                }
            }
        },
        "components": {"schemas": {"Product": {"type": "object", "properties": {
            "id": {"type": "integer"}, "name": {"type": "string"},
            "sku": {"type": "string", "pattern": "^[A-Z]{3}-\\d{4}$"},
            "stock": {"type": "integer", "minimum": 0}
        }}}}
    }
}

def load_preset(choice):
    spec = SAMPLES.get(choice, list(SAMPLES.values())[0])
    return yaml.dump(spec, default_flow_style=False, sort_keys=False), gr.update(value="")

def validate_and_preview(file_obj):
    """Called when user uploads a file. Returns (spec_text, validation_msg)."""
    if file_obj is None:
        return "", gr.update(value="", visible=False)

    path = file_obj if isinstance(file_obj, str) else file_obj.name
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Parse
        ext = os.path.splitext(path)[-1].lower()
        if ext == '.json' or content.strip().startswith('{'):
            parsed = json.loads(content)
            display = yaml.dump(parsed, default_flow_style=False, sort_keys=False)
            fmt = 'JSON'
        else:
            parsed = yaml.safe_load(content)
            display = content  # keep original YAML formatting
            fmt = 'YAML'

        # Validate required OAS fields
        errors = []
        if 'openapi' not in parsed:
            errors.append('Missing `openapi` version field')
        if 'info' not in parsed:
            errors.append('Missing `info` object')
        if 'paths' not in parsed:
            errors.append('Missing `paths` object')

        endpoint_count = len(parsed.get('paths', {}))
        schema_count = len(parsed.get('components', {}).get('schemas', {}))

        if errors:
            status = (
                f"⚠️ **Loaded ({fmt})** — {len(errors)} validation issue(s) found:\n\n"
                + '\n'.join(f'- {e}' for e in errors)
                + '\n\nYou can still run evolution — agents will try to fix these issues.'
            )
        else:
            status = (
                f"✅ **Valid OpenAPI 3.0 spec loaded ({fmt})**\n\n"
                f"- 🛣️ **{endpoint_count}** path(s) found\n"
                f"- 🧩 **{schema_count}** schema(s) found\n"
                f"- Ready for evolution!"
            )

        return display, gr.update(value=status, visible=True)

    except Exception as e:
        return "", gr.update(
            value=f"❌ **Failed to parse file**\n\n```\n{str(e)}\n```\n\nPlease upload a valid .json or .yaml file.",
            visible=True
        )

def draw_fitness_chart(fitness_history):
    if not fitness_history:
        return None
    gens = list(range(len(fitness_history)))
    plt.rcParams.update({
        'figure.facecolor': '#020617', 'axes.facecolor': '#0d1117',
        'text.color': '#94a3b8', 'axes.labelcolor': '#94a3b8',
        'xtick.color': '#64748b', 'ytick.color': '#64748b', 'grid.color': '#1e293b',
    })
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.fill_between(gens, fitness_history, alpha=0.15, color='#7c3aed')
    ax.plot(gens, fitness_history, marker='o', color='#a78bfa', linewidth=2.5,
            markersize=9, markerfacecolor='#7c3aed', markeredgecolor='#c4b5fd', markeredgewidth=1.5)
    for i, val in enumerate(fitness_history):
        ax.annotate(f'{val}', xy=(i, val), xytext=(0, 10),
                    textcoords='offset points', ha='center',
                    fontsize=9, color='#c4b5fd', fontweight='600')
    ax.set_title("📈 API Evolution — Fitness Over Generations",
                 fontsize=13, fontweight='bold', color='#e2e8f0', pad=14)
    ax.set_xlabel("Generation"); ax.set_ylabel("Fitness Score")
    ax.grid(True, linestyle='--', alpha=0.4)
    for spine in ['top', 'right']:
        ax.spines[spine].set_visible(False)
    for spine in ['left', 'bottom']:
        ax.spines[spine].set_color('#1e293b')
    plt.tight_layout()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    plt.savefig(tmp.name, format='png', dpi=110, bbox_inches='tight')
    plt.close()
    return tmp.name

def evolve_ui(text_input, file_input, progress=gr.Progress(track_tqdm=True)):
    os.makedirs("exports", exist_ok=True)
    starter_spec = None
    try:
        if file_input is not None:
            with open(file_input, 'r') as f:
                content = f.read()
            starter_spec = json.loads(content) if str(file_input).endswith('.json') else yaml.safe_load(content)
        elif text_input and text_input.strip():
            txt = text_input.strip()
            starter_spec = json.loads(txt) if txt.startswith('{') else yaml.safe_load(txt)
        else:
            with open("openapi_starter.json", "r") as f:
                starter_spec = json.load(f)
    except Exception as e:
        err = f"### ❌ Error Loading Spec\n\n```\n{str(e)}\n```\n\nPlease check your JSON or YAML syntax."
        yield err, None, None, ""
        return

    config = {"configurable": {"thread_id": f"ui_{int(time.time())}"}}
    inputs = {"current_spec": starter_spec}
    max_gens = 4

    log = (
        "## ⚙️ EvoContract Engine Starting\n\n"
        "> Initialising multi-agent negotiation environment...\n\n"
        "| Agent | Role |\n| :--- | :--- |\n"
        "| 🤖 Mutator | Proposes contract mutations |\n"
        "| 🏗️ Provider | Backend feasibility review |\n"
        "| 👤 Consumer | Developer experience review |\n"
        "| ⚖️ Oracle | OpenAPI standards enforcer |\n\n"
        "---\n*Awaiting first generation...*"
    )
    yield log, None, None, yaml.dump(starter_spec, default_flow_style=False, sort_keys=False)

    current_img = None
    export_path = os.path.abspath(os.path.join("exports", "evolved_openapi_latest.yaml"))

    for event in evolution_app.stream(inputs, config=config, stream_mode="values"):
        gen = event.get("generation", 0)
        cycle_outs = event.get("cycle_outputs", [])
        fit_hist   = event.get("fitness_history", [])
        current_spec = event.get("current_spec", starter_spec)

        progress(gen / max_gens, desc=f"Generation {gen}/{max_gens}")
        spec_text = yaml.dump(current_spec, default_flow_style=False, sort_keys=False)
        with open(export_path, "w") as f:
            f.write(spec_text)

        if cycle_outs and gen > 0:
            latest = cycle_outs[-1]
            fitness = latest['fitness']
            patch_applied = latest['patch_applied'] != "None"
            debate = latest['debate_summary']
            badge = "🟢" if fitness > 0 else ("🟡" if fitness == 0 else "🔴")

            log += (
                f"\n\n---\n\n## 🧬 Generation {gen} &nbsp;&nbsp; {badge} Fitness: `{fitness}`\n\n"
                f"{debate}\n\n"
                f"**Result:** {'✅ Patch applied — contract evolved.' if patch_applied else '❌ Proposal rejected — spec unchanged.'}\n"
            )

            if fit_hist:
                current_img = draw_fitness_chart(fit_hist)

        yield log, current_img, export_path, spec_text

    log += (
        "\n\n---\n\n## 🏆 Evolution Complete!\n\n"
        f"✅ **{max_gens} generations** evaluated and optimized.\n\n"
        "Download the final spec from **Step 5** below."
    )
    yield log, current_img, export_path, spec_text


# ─── Gradio UI ────────────────────────────────────────────────────────────────
with gr.Blocks(
    title="EvoContract Pro",
    css=CSS,
    theme=gr.themes.Base(
        primary_hue=gr.themes.colors.violet,
        neutral_hue=gr.themes.colors.slate,
    )
) as demo:

    gr.HTML("""
    <div class="hero-banner">
      <h2 style="margin:0 0 6px;color:white;font-size:1.8rem;">🧩 EvoContract Optimizer</h2>
      <p style="margin:0;color:rgba(255,255,255,0.75);font-size:1rem;">
        Multi-Agent AI that mutates, debates, and evolves your OpenAPI contracts into self-healing, robust specifications.
      </p>
    </div>""")

    with gr.Row(equal_height=False):
        with gr.Column(scale=1, min_width=340):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">1</div><b style="color:#e2e8f0">Data Ingest</b></div>')
                gr.Markdown("Pick a preset or paste / upload your own OpenAPI spec (JSON or YAML).")
                preset_dd = gr.Dropdown(choices=list(SAMPLES.keys()), value=list(SAMPLES.keys())[0], label="📋 Quick-Start Preset")
                load_btn = gr.Button("Load Preset →", variant="secondary", size="sm")

                with gr.Tabs():
                    with gr.Tab("📋 Quick Preset"):
                        text_input = gr.Code(label="OpenAPI Spec (editable)", language="yaml", lines=16,
                                             value=load_preset(list(SAMPLES.keys())[0])[0])

                    with gr.Tab("📁 Upload File"):
                        file_input = gr.File(
                            label="Drop or click to upload your OpenAPI spec (.json / .yaml / .yml)",
                            file_types=[".json", ".yaml", ".yml"]
                        )
                        upload_status = gr.Markdown(
                            value="",
                            visible=False,
                            label="Upload Status"
                        )
                        gr.Markdown(
                            "*After upload, switch back to the **📋 Quick Preset** tab to see and edit your spec before running evolution.*",
                        )

            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">2</div><b style="color:#e2e8f0">Start Evolution</b></div>')
                gr.Markdown("Click below to launch the 4-generation AI negotiation cycle.")
                start_btn = gr.Button("🚀  START EVOLUTION CYCLE", variant="primary", size="lg")
                gr.HTML('<div class="status-bar">⏱ ~2–5 min &nbsp;|&nbsp; 4 generations &nbsp;|&nbsp; 4 AI agents</div>')

        with gr.Column(scale=2):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">3</div><b style="color:#e2e8f0">Live Review</b></div>')
                with gr.Tabs():
                    with gr.Tab("💬 Agent Debate Log"):
                        log_out = gr.Markdown(value="*Waiting for the evolution to begin...*",
                                              elem_classes="log-display")
                    with gr.Tab("📄 Spec Preview (Live)"):
                        spec_preview = gr.Code(label="Current Spec", language="yaml",
                                               interactive=False, lines=26)

    with gr.Row(equal_height=False):
        with gr.Column(scale=3):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">4</div><b style="color:#e2e8f0">Fitness Analytics</b></div>')
                plot_out = gr.Image(show_label=False, container=False)

        with gr.Column(scale=1, min_width=260):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">5</div><b style="color:#e2e8f0">Export Result</b></div>')
                gr.Markdown("Your optimized YAML is auto-saved in `exports/`. Click below to download.")
                download_btn = gr.File(label="⬇️ Download Optimized YAML", interactive=False)

    load_btn.click(fn=load_preset, inputs=preset_dd, outputs=[text_input, upload_status])
    file_input.change(fn=validate_and_preview, inputs=file_input, outputs=[text_input, upload_status])
    start_btn.click(fn=evolve_ui, inputs=[text_input, file_input],
                    outputs=[log_out, plot_out, download_btn, spec_preview])

if __name__ == "__main__":
    demo.launch(server_name='127.0.0.1', server_port=7882, show_api=False)
