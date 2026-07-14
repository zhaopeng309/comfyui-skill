#!/usr/bin/env python3
"""
OpenClaw ComfyUI Skill - Workflow Assembler.

Parses .json.temp workflow templates and substitutes variables based on exact Node IDs.
Supports LTX 2.3 (text-to-video / image-to-video) and SD3/Flux (text-to-image) templates.
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


def cast_value(val: Any) -> Any:
    """Cast a string value to its most appropriate Python type."""
    if not isinstance(val, str):
        return val

    val_lower = val.lower()
    if val_lower == "true":
        return True
    if val_lower == "false":
        return False

    try:
        if "." in val:
            return float(val)
        return int(val)
    except ValueError:
        return val


def ui_to_api(workflow: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert ComfyUI workflow from UI format (with nodes and links) to standard API format.
    """
    try:
        # 1. Fetch object_info from 127.0.0.1:8189, falling back to 127.0.0.1:8188
        proxy_handler = urllib.request.ProxyHandler({})
        opener = urllib.request.build_opener(proxy_handler)
        
        object_info = None
        for port in ["8189", "8188"]:
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/object_info", method="GET")
                with opener.open(req, timeout=5) as response:
                    object_info = json.loads(response.read().decode("utf-8"))
                    break
            except Exception:
                continue
                
        if not object_info:
            raise RuntimeError("Failed to fetch object_info from ComfyUI server ports 8189 and 8188")
            
        # 2. Map UI links: link_id -> [str(origin_node_id), origin_output_slot]
        links_list = workflow.get("links", [])
        links_map = {}
        for link in links_list:
            if not link or len(link) < 3:
                continue
            link_id = link[0]
            origin_node_id = link[1]
            origin_output_slot = link[2]
            links_map[link_id] = [str(origin_node_id), origin_output_slot]
            
        # 3. Process nodes
        api_workflow = {}
        nodes_list = workflow.get("nodes", [])
        for node in nodes_list:
            node_id = str(node.get("id"))
            class_type = node.get("type")
            if not class_type:
                raise ValueError(f"Node with id {node_id} is missing 'type'")
                
            if class_type not in object_info:
                # Skip frontend-only nodes (like Note, MarkdownNote) that do not run on the backend
                continue
                
            class_info = object_info[class_type]
            inputs_def = class_info.get("input", {})
            
            # Combine required and optional expected inputs
            required_inputs = list(inputs_def.get("required", {}).keys())
            optional_inputs = list(inputs_def.get("optional", {}).keys())
            expected_inputs = required_inputs + optional_inputs
            
            # Find connected inputs for this node
            connected_inputs = {}
            for inp in node.get("inputs", []):
                inp_name = inp.get("name")
                link_id = inp.get("link")
                if inp_name and link_id is not None and link_id in links_map:
                    connected_inputs[inp_name] = links_map[link_id]
                    
            # Map inputs according to expected_inputs
            api_inputs = {}
            widgets_values = node.get("widgets_values", [])
            
            # Helper to check if input has a widget in widgets_values
            def is_widget_input(name):
                for group in ("required", "optional"):
                    if name in inputs_def.get(group, {}):
                        inp_def = inputs_def[group][name]
                        if isinstance(inp_def, list) and len(inp_def) > 0:
                            t = inp_def[0]
                            if isinstance(t, list): # COMBO
                                return True
                            if isinstance(t, str) and t.upper() in ("INT", "FLOAT", "STRING", "BOOLEAN"):
                                return True
                return False

            if isinstance(widgets_values, dict):
                # If widgets_values is a dictionary mapping input names directly to values
                for input_name in expected_inputs:
                    if input_name in connected_inputs:
                        api_inputs[input_name] = connected_inputs[input_name]
                    elif input_name in widgets_values:
                        api_inputs[input_name] = widgets_values[input_name]
            else:
                # If widgets_values is a list
                widget_idx = 0
                for input_name in expected_inputs:
                    has_widget = is_widget_input(input_name)
                    if input_name in connected_inputs:
                        api_inputs[input_name] = connected_inputs[input_name]
                        if has_widget:
                            widget_idx += 1
                            # Check if we should skip seed control widget even when connected
                            if (input_name == "seed" or "seed" in input_name.lower()) and widget_idx < len(widgets_values):
                                next_val = widgets_values[widget_idx]
                                if isinstance(next_val, str) and next_val in ("randomize", "fixed", "increment", "decrement"):
                                    widget_idx += 1
                    else:
                        if widget_idx < len(widgets_values):
                            api_inputs[input_name] = widgets_values[widget_idx]
                            widget_idx += 1
                            # Check if we should skip seed control widget
                            if (input_name == "seed" or "seed" in input_name.lower()) and widget_idx < len(widgets_values):
                                next_val = widgets_values[widget_idx]
                                if isinstance(next_val, str) and next_val in ("randomize", "fixed", "increment", "decrement"):
                                    widget_idx += 1
                        
            # Add to API workflow
            api_workflow[node_id] = {
                "inputs": api_inputs,
                "class_type": class_type
            }
            
        return api_workflow
        
    except Exception as e:
        print(f"Warning: ui_to_api conversion failed: {e}. Falling back to original UI format.", file=sys.stderr)
        return workflow


def substitute_nodes(workflow: Dict[str, Any], variables: Dict[str, Any]) -> Dict[str, Any]:
    """
    Substitute variables in the workflow JSON based on specific Node IDs and rules.

    Rules defined:
    - LTX 2.3 (Text-to-Video / Image-to-Video):
      - Positive prompt: Node 5013 (CR Text, widgets_values[0])
      - Negative prompt: Node 2612 (CLIPTextEncode, widgets_values[0])
      - Width: Node 5018 (PrimitiveInt or INTConstant, widgets_values[0])
      - Height: Node 5020 (PrimitiveInt or INTConstant, widgets_values[0])
      - Frame count: Node 5022 (PrimitiveInt or INTConstant, widgets_values[0])
      - Input image path (if image-to-video): Node 2004 (LoadImage, widgets_values[0])
      - Bypass I2V: Node 4987 (PrimitiveBoolean, widgets_values[0] = 'true' for T2V, and 'false' for I2V)
    - SD3/Flux (Text-to-Image):
      - Positive prompt: Node 6 (CLIPTextEncode, widgets_values[0])
      - Width/Height: Node 135 (EmptySD3LatentImage, widgets_values[0] and widgets_values[1] respectively)
    """
    # 1. First, check if this is UI format (contains 'nodes' list) or API format (dict of node ID keys)
    nodes_list = workflow.get("nodes", [])
    is_ui_format = isinstance(nodes_list, list) and len(nodes_list) > 0

    # Helper function to update widget value by index
    def update_ui_node_widget(node_id: int, widget_idx: int, val: Any) -> bool:
        for node in nodes_list:
            if node.get("id") == node_id:
                if "widgets_values" not in node:
                    node["widgets_values"] = []
                # Extend list if needed
                while len(node["widgets_values"]) <= widget_idx:
                    node["widgets_values"].append(None)
                
                # Maintain original type if possible (e.g. string true/false vs bool True/False)
                original_val = node["widgets_values"][widget_idx]
                if isinstance(original_val, bool) and not isinstance(val, bool):
                    if str(val).lower() in ("true", "yes", "1"):
                        val = True
                    elif str(val).lower() in ("false", "no", "0"):
                        val = False
                elif isinstance(original_val, str) and isinstance(val, bool):
                    val = "true" if val else "false"

                node["widgets_values"][widget_idx] = val
                return True
        return False

    def update_api_node_input(node_id: str, input_key: str, val: Any) -> bool:
        if node_id in workflow:
            node = workflow[node_id]
            if "inputs" not in node:
                node["inputs"] = {}
            node["inputs"][input_key] = val
            return True
        return False

    # Extract inputs
    prompt = variables.get("prompt") or variables.get("positive_prompt")
    negative_prompt = variables.get("negative") or variables.get("negative_prompt")
    width = variables.get("width")
    height = variables.get("height")
    frame_count = variables.get("frame_count") or variables.get("frames")
    image_path = variables.get("image") or variables.get("image_path")
    
    # Determine if it's Text-to-Video (T2V) or Image-to-Video (I2V)
    # Default bypass_i2v is True (T2V) unless an image is provided
    bypass_i2v = variables.get("bypass_i2v")
    if bypass_i2v is None:
        if image_path:
            bypass_i2v = False  # Image-to-Video (do not bypass I2V conditioning)
        else:
            bypass_i2v = True   # Text-to-Video (bypass I2V conditioning)
    else:
        # Cast to bool
        if isinstance(bypass_i2v, str):
            bypass_i2v = bypass_i2v.lower() in ("true", "yes", "1")
        else:
            bypass_i2v = bool(bypass_i2v)

    # Convert numeric values
    if width is not None:
        width = int(width)
    if height is not None:
        height = int(height)
    if frame_count is not None:
        frame_count = int(frame_count)

    # 2. Perform replacements based on format
    if is_ui_format:
        # LTX 2.3 (Text-to-Video / Image-to-Video) Node substitutions
        if prompt is not None:
            update_ui_node_widget(5013, 0, prompt)  # Node 5013 (CR Text)
        if negative_prompt is not None:
            update_ui_node_widget(2612, 0, negative_prompt)  # Node 2612 (CLIPTextEncode)
        if width is not None:
            update_ui_node_widget(5018, 0, width)  # Node 5018 (PrimitiveInt / INTConstant)
        if height is not None:
            update_ui_node_widget(5020, 0, height)  # Node 5020 (PrimitiveInt / INTConstant)
        if frame_count is not None:
            update_ui_node_widget(5022, 0, frame_count)  # Node 5022 (PrimitiveInt / INTConstant)
        if image_path is not None:
            update_ui_node_widget(2004, 0, image_path)  # Node 2004 (LoadImage)
        
        # Bypass I2V: Node 4987 (PrimitiveBoolean, 'true' for T2V, and 'false' for I2V)
        update_ui_node_widget(4987, 0, bypass_i2v)

        # Scale to length: Node 5040 (LayerUtility: ImageScaleByAspectRatio V2, widgets_values[7])
        if width is not None and height is not None:
            update_ui_node_widget(5040, 7, max(width, height))

        # SD3 / Flux (Text-to-Image) Node substitutions
        if prompt is not None:
            update_ui_node_widget(6, 0, prompt)  # Node 6 (CLIPTextEncode)
        if width is not None:
            update_ui_node_widget(135, 0, width)  # Node 135 (EmptySD3LatentImage, widgets_values[0])
        if height is not None:
            update_ui_node_widget(135, 1, height)  # Node 135 (EmptySD3LatentImage, widgets_values[1])

    else:
        # API Format (dict of node ID keys)
        # LTX 2.3 API node mappings
        if prompt is not None:
            update_api_node_input("5013", "text", prompt)
        if negative_prompt is not None:
            update_api_node_input("2612", "text", negative_prompt)
        if width is not None:
            update_api_node_input("5018", "value", width) or update_api_node_input("5018", "int", width)
        if height is not None:
            update_api_node_input("5020", "value", height) or update_api_node_input("5020", "int", height)
        if frame_count is not None:
            update_api_node_input("5022", "value", frame_count) or update_api_node_input("5022", "int", frame_count)
        if image_path is not None:
            update_api_node_input("2004", "image", image_path)
        
        # Bypass I2V
        update_api_node_input("4987", "value", bypass_i2v) or update_api_node_input("4987", "boolean", bypass_i2v)

        # Scale to length
        if width is not None and height is not None:
            update_api_node_input("5040", "scale_to_length", max(width, height))

        # SD3 / Flux API node mappings
        if prompt is not None:
            update_api_node_input("6", "text", prompt)
        if width is not None:
            update_api_node_input("135", "width", width)
        if height is not None:
            update_api_node_input("135", "height", height)

    # 3. Handle arbitrary manual parameter substitution (key=value)
    # Useful for custom params like steps, seed, cfg, etc.
    custom_params = variables.get("custom_params", {})
    for key, value in custom_params.items():
        casted_val = cast_value(value)
        if is_ui_format:
            # Search through all nodes' inputs and widgets_values in UI format
            for node in nodes_list:
                inputs = node.get("inputs", {})
                if isinstance(inputs, dict) and key in inputs:
                    inputs[key] = casted_val
                
                # Also try matching property or widget name if possible
                # But since widgets_values is an ordered list, general key-based replacement in UI format 
                # usually requires searching titles or inputs. Let's do a best-effort text search replacement
                # if there is a match in widgets_values, or if we can find a node with that widget.
        else:
            # API format: search through all node dict inputs
            for node_id, node in workflow.items():
                if isinstance(node, dict) and "inputs" in node:
                    if key in node["inputs"]:
                        node["inputs"][key] = casted_val

    # 4. Global string-placeholder backup replacement (e.g., {{WIDTH}}, {{PROMPT}})
    # This provides a secondary fallback mechanism for backward compatibility.
    def replace_placeholders(obj: Any) -> Any:
        if isinstance(obj, str):
            for k, v in variables.items():
                if k != "custom_params" and v is not None:
                    placeholder = f"{{{{{k.upper()}}}}}"
                    if placeholder in obj:
                        obj = obj.replace(placeholder, str(v))
            return obj
        elif isinstance(obj, list):
            return [replace_placeholders(item) for item in obj]
        elif isinstance(obj, dict):
            return {key: replace_placeholders(val) for key, val in obj.items()}
        return obj

    workflow = replace_placeholders(workflow)

    if is_ui_format:
        workflow = ui_to_api(workflow)

    return workflow


def assemble_workflow_file(
    template_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    **kwargs: Any
) -> Dict[str, Any]:
    """
    Read a template workflow file, apply substitutions, and optionally save it to an output path.
    """
    template_path = Path(template_path)
    if not template_path.exists():
        raise FileNotFoundError(f"Template file not found: {template_path}")

    with open(template_path, "r", encoding="utf-8") as f:
        workflow = json.load(f)

    processed_workflow = substitute_nodes(workflow, kwargs)

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(processed_workflow, f, indent=2, ensure_ascii=False)

    return processed_workflow


def main() -> None:
    """CLI entry point for testing and standalone usage."""
    parser = argparse.ArgumentParser(
        description="OpenClaw ComfyUI Skill - Workflow Assembler CLI Utility"
    )
    parser.add_argument("-i", "--input", required=True, help="Input workflow template (.json.temp)")
    parser.add_argument("-o", "--output", help="Output assembled workflow (.json)")
    parser.add_argument("--prompt", help="Positive prompt text")
    parser.add_argument("--negative", help="Negative prompt text")
    parser.add_argument("--width", type=int, help="Generation width")
    parser.add_argument("--height", type=int, help="Generation height")
    parser.add_argument("--frame-count", type=int, help="Frame count (for LTX 2.3)")
    parser.add_argument("--image", help="Input image path (for image-to-video)")
    parser.add_argument("--bypass-i2v", help="Bypass I2V (true/false)")
    parser.add_argument("-p", "--param", action="append", help="Custom parameter key=value (repeatable)")

    args = parser.parse_args()

    # Parse custom parameters
    custom_params = {}
    if args.param:
        for item in args.param:
            if "=" in item:
                k, v = item.split("=", 1)
                custom_params[k] = v

    variables = {
        "prompt": args.prompt,
        "negative": args.negative,
        "width": args.width,
        "height": args.height,
        "frame_count": args.frame_count,
        "image": args.image,
        "bypass_i2v": args.bypass_i2v,
        "custom_params": custom_params,
    }

    try:
        assemble_workflow_file(args.input, args.output, **variables)
        if args.output:
            print(f"✅ Successfully assembled workflow and wrote to: {args.output}")
        else:
            print("✅ Successfully assembled workflow (no output path specified).")
    except Exception as e:
        print(f"❌ Error during workflow assembly: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
