import gradio_client.utils
import os
import re

path = gradio_client.utils.__file__
print(f"Targeting: {path}")

with open(path, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
skip_next = 0
for i, line in enumerate(lines):
    # Remove previous hack lines to avoid duplication
    if "if isinstance(schema, bool): return" in line:
        continue
    
    new_lines.append(line)
    
    # Inject clean hacks
    if "def get_type(schema:" in line:
        new_lines.append("    if isinstance(schema, bool): return {}\n")
    if "def _json_schema_to_python_type(schema: Any, defs) -> str:" in line:
        new_lines.append("    if isinstance(schema, bool): return \"Any\"\n")
    if "def json_schema_to_python_type(schema: Any) -> str:" in line:
        new_lines.append("    if isinstance(schema, bool): return \"Any\"\n")

with open(path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Successfully applied clean patch v2.")
