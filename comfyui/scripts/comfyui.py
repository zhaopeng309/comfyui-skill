#!/usr/bin/env python3
"""
OpenClaw ComfyUI Skill - Command-line interface for ComfyUI generation.

Under the hood, this CLI utilizes:
- workflow_assembler.py to compile templates
- comfyui_mcp_server.py to run status checks, submit, and poll tasks.
"""

import argparse
import json
import os
import sys
import time
import asyncio
from pathlib import Path
from urllib import request

# Add current directory to path to allow importing local modules
sys.path.append(str(Path(__file__).parent))

from workflow_assembler import assemble_workflow_file, substitute_nodes
from comfyui_mcp_server import (
    check_comfyui_status,
    get_comfyui_stats,
    submit_comfyui_task,
    poll_comfyui_task,
    get_task_error,
    download_and_save_result,
    get_active_port
)

# Default ComfyUI endpoint
DEFAULT_ENDPOINT = "http://127.0.0.1:8188"
# Directories
WORKFLOW_DIR = Path(__file__).parent.parent / "workflow"
TEMPLATES_DIR = Path(__file__).parent.parent / "templates" / "workflow"
DEFAULT_OUTPUT_DIR = Path.home() / "platform" / "projects" / "output"

def find_workflow_file(workflow_name):
    """Find the workflow file, either a template or a final JSON."""
    paths_to_try = [
        # 1. Template with suffix under TEMPLATES_DIR
        TEMPLATES_DIR / f"{workflow_name}.json.temp",
        # 2. Template without suffix under TEMPLATES_DIR
        TEMPLATES_DIR / workflow_name,
        # 3. Direct path
        Path(workflow_name),
        # 4. JSON workflow with suffix under WORKFLOW_DIR
        WORKFLOW_DIR / f"{workflow_name}.json",
        # 5. JSON workflow without suffix under WORKFLOW_DIR
        WORKFLOW_DIR / workflow_name,
    ]
    for path in paths_to_try:
        if path.is_file():
            return path
    return None

def is_video_task(workflow):
    """Check if workflow is for video generation."""
    nodes = workflow.get('nodes', [])
    if isinstance(nodes, dict):
        nodes_list = []
        for node_id, node_data in nodes.items():
            node_data['_id'] = node_id
            nodes_list.append(node_data)
        nodes = nodes_list
    
    video_nodes = ['VideoCombine', 'LoadVideo', 'SaveVideo', 'VHS_VideoCombine']
    for node_data in nodes:
        node_type = node_data.get('type') or node_data.get('class_type')
        if node_type in video_nodes:
            return True

    workflow_str = json.dumps(workflow).lower()
    video_keywords = ['video', 'vidio', 'motion', 'temporal']
    for keyword in video_keywords:
        if keyword in workflow_str:
            return True

    return False

def ensure_server_running_mcp(no_auto_start=False):
    """Ensure ComfyUI server is running, starting it if necessary."""
    active_port = get_active_port()
    if active_port > 0:
        return True

    if no_auto_start:
        print("ComfyUI server is not running, and auto-start is disabled.", file=sys.stderr)
        return False

    print("ComfyUI server is not running. Starting server via MCP...", file=sys.stderr)
    res = asyncio.run(check_comfyui_status())
    if res.get("status") in ("started", "running"):
        return True

    print(f"Failed to start ComfyUI server: {res.get('message')}", file=sys.stderr)
    return False

def list_models_mcp(model_type=None):
    """List available models using the active port."""
    active_port = get_active_port()
    if not active_port:
        print("Error: ComfyUI server is offline.", file=sys.stderr)
        return []
    
    proxy_handler = request.ProxyHandler({})
    opener = request.build_opener(proxy_handler)
    request.install_opener(opener)

    try:
        req = request.Request(f"http://127.0.0.1:{active_port}/object_info", method='GET')
        response = request.urlopen(req, timeout=15)
        data = json.loads(response.read().decode('utf-8'))

        models = []
        for node_type, node_info in data.items():
            if 'CheckpointLoader' in node_type or 'LoraLoader' in node_type:
                if 'input' in node_info and 'required' in node_info['input']:
                    for param_name, param_info in node_info['input']['required'].items():
                        if 'CheckpointLoader' in node_type and param_name == 'ckpt_name':
                            models.append(f"checkpoint:{param_info[0]}")
                        elif 'LoraLoader' in node_type and param_name == 'lora_name':
                            models.append(f"lora:{param_info[0]}")

        if model_type:
            filtered = [m for m in models if m.startswith(f"{model_type}:")]
            return filtered
        return models
    except Exception as e:
        print(f"Error listing models: {e}", file=sys.stderr)
        return []

def list_workflows_mcp():
    """List available workflows and templates."""
    workflows = set()
    if WORKFLOW_DIR.exists():
        for file in WORKFLOW_DIR.glob("*.json"):
            workflows.add(file.stem)
    if TEMPLATES_DIR.exists():
        for file in TEMPLATES_DIR.glob("*.json.temp"):
            workflows.add(file.name[:-10])  # strip .json.temp suffix
    return sorted(list(workflows))

def main():
    parser = argparse.ArgumentParser(
        description="OpenClaw ComfyUI Skill - Command-line interface for ComfyUI generation (MCP powered)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  python3 comfyui.py --workflow text-to-image --prompt "a cute puppy" -o output.png
  python3 comfyui.py --workflow image-to-video --prompt "anime style" --image input.jpg -o output.mp4
  python3 comfyui.py --list --type checkpoint
  python3 comfyui.py --info
  python3 comfyui.py --list --workflows
"""
    )

    # Execution parameters
    parser.add_argument("--workflow", "-w", help="Workflow template or file name")
    parser.add_argument("--prompt", "-p", help="Positive prompt text")
    parser.add_argument("--negative", "-n", help="Negative prompt text")
    parser.add_argument("--param", action="append", help="Custom parameter as key=value (repeatable)")
    parser.add_argument("--image", "-i", help="Input image path")
    parser.add_argument("--video", help="Input video path (not implemented)")
    parser.add_argument("--endpoint", "-e", default=DEFAULT_ENDPOINT,
                       help=f"ComfyUI server address (default: {DEFAULT_ENDPOINT})")
    parser.add_argument("--output", "-o", help="Output file path (required for generation)")

    # Tool commands
    parser.add_argument("--list", action="store_true", help="List available resources")
    parser.add_argument("--info", action="store_true", help="Get ComfyUI server information")
    parser.add_argument("--type", help="Filter type for --list (checkpoint, lora, workflows)")
    parser.add_argument("--check", action="store_true", help="Check ComfyUI server status")

    # Advanced options
    parser.add_argument("--no-auto-start", action="store_true",
                       help="Don't auto-start ComfyUI server if not running")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    # Handle tool commands
    if args.check:
        active_port = get_active_port()
        if active_port > 0:
            print(f"ComfyUI server is running on port {active_port}.")
            sys.exit(0)
        else:
            print("ComfyUI server is not running.")
            sys.exit(1)

    if args.info:
        if not ensure_server_running_mcp(args.no_auto_start):
            sys.exit(1)

        stats_res = asyncio.run(get_comfyui_stats())
        if stats_res.get("status") == "success":
            print(json.dumps(stats_res.get("stats"), indent=2, ensure_ascii=False))
        else:
            print(f"Failed to get server information: {stats_res.get('message')}")
        sys.exit(0)

    if args.list:
        if not ensure_server_running_mcp(args.no_auto_start):
            sys.exit(1)

        if args.type == 'workflows':
            workflows = list_workflows_mcp()
            print("Available workflows and templates:")
            for wf in workflows:
                print(f"  - {wf}")
        else:
            models = list_models_mcp(args.type)
            if args.type:
                print(f"Available {args.type} models:")
            else:
                print("Available models:")
            for model in models:
                print(f"  - {model}")
        sys.exit(0)

    # Generation mode requires workflow and output
    if not args.workflow:
        print("Error: --workflow is required for generation mode.", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    if not args.output:
        print("Error: --output is required for generation mode.", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    # Ensure server is running
    if not ensure_server_running_mcp(args.no_auto_start):
        sys.exit(1)

    # Find workflow file
    workflow_file = find_workflow_file(args.workflow)
    if not workflow_file:
        print(f"Error: Workflow file or template '{args.workflow}' not found.", file=sys.stderr)
        sys.exit(1)

    # Prepare compilation variables
    custom_params = {}
    width = None
    height = None
    frame_count = None
    if args.param:
        for param in args.param:
            if '=' not in param:
                print(f"Error: Invalid --param format '{param}', expected key=value", file=sys.stderr)
                sys.exit(1)
            k, v = param.split('=', 1)
            if k == "width":
                width = v
            elif k == "height":
                height = v
            elif k in ("frame_count", "frames"):
                frame_count = v
            else:
                custom_params[k] = v

    variables = {
        "prompt": args.prompt,
        "negative": args.negative,
        "width": width,
        "height": height,
        "frame_count": frame_count,
        "image": args.image,
        "custom_params": custom_params,
    }

    is_template = workflow_file.suffix == ".temp" or workflow_file.name.endswith(".json.temp")

    # Load and compile/substitute
    if is_template:
        if args.verbose:
            print(f"Compiling template workflow via workflow_assembler: {workflow_file}", file=sys.stderr)
        workflow_data = assemble_workflow_file(workflow_file, **variables)
    else:
        if args.verbose:
            print(f"Loading final JSON workflow: {workflow_file}", file=sys.stderr)
        with open(workflow_file, "r", encoding="utf-8") as f:
            workflow_data = json.load(f)
        # Apply standard node substitutions for final JSON workflows to remain consistent
        workflow_data = substitute_nodes(workflow_data, variables)

    # Check task type
    is_video = is_video_task(workflow_data)

    # For video tasks, print notification
    if is_video:
        print("开始生成啦，视频一般需要几分钟，请稍等～ 🎬", file=sys.stderr)
        sys.stderr.flush()

    # Queue the prompt using submit_comfyui_task
    submit_res = asyncio.run(submit_comfyui_task(workflow_data))
    if submit_res.get("status") != "success":
        print(f"Error: Failed to submit task via MCP: {submit_res.get('message')}", file=sys.stderr)
        sys.exit(1)

    prompt_id = submit_res.get("prompt_id")
    print(f"Prompt queued with ID: {prompt_id}", file=sys.stderr)

    # Poll for completion
    print("Waiting for generation to complete...", end="", flush=True, file=sys.stderr)

    max_wait_time = 600  # 10 minutes for images
    if is_video:
        max_wait_time = 1200  # 20 minutes for videos

    start_time = time.time()
    completed_status = None
    while time.time() - start_time < max_wait_time:
        poll_res = asyncio.run(poll_comfyui_task(prompt_id))
        status = poll_res.get("status")
        
        if status in ("completed", "failed"):
            completed_status = poll_res
            break
        elif status == "offline":
            print("\nError: ComfyUI server went offline.", file=sys.stderr)
            sys.exit(1)

        print(".", end="", flush=True, file=sys.stderr)
        time.sleep(2)
    else:
        print(f"\nError: Generation timed out after {max_wait_time} seconds.", file=sys.stderr)
        sys.exit(1)

    print(" done", file=sys.stderr)

    # Handle execution errors/failures
    if completed_status.get("status") == "failed" or completed_status.get("has_error"):
        print("\nError: Generation task failed.", file=sys.stderr)
        error_res = asyncio.run(get_task_error(prompt_id))
        if error_res.get("error_found"):
            print(f"Failure Details: {error_res.get('summary')}", file=sys.stderr)
            for err in error_res.get("errors", []):
                print(f"  - Node {err.get('node_id')} ({err.get('node_type')}): {err.get('exception_message')}", file=sys.stderr)
        else:
            print(f"Message: {error_res.get('message')}", file=sys.stderr)
        sys.exit(1)

    # Download and save the outputs
    output_path = Path(args.output)
    output_dir = output_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    prefix = f"mcp_{prompt_id}"
    dl_res = asyncio.run(download_and_save_result(prompt_id, str(output_dir), prefix))

    if dl_res.get("status") == "success" and dl_res.get("saved_files"):
        downloaded_file = Path(dl_res["saved_files"][0])
        if downloaded_file.exists():
            if output_path.exists():
                output_path.unlink()
            downloaded_file.rename(output_path)
        print(f"OUTPUT_FILE:{output_path.resolve()}")
        print("DURATION:0s")
    else:
        print(f"Error: Failed to download generated file via MCP: {dl_res.get('message')}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
