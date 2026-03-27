#!/usr/bin/env python3
"""
OpenClaw ComfyUI Skill - Command-line interface for ComfyUI generation.

Features:
- ComfyUI status check and auto-start
- Workflow template loading and parameter substitution
- Text-to-image, image-to-image, text-to-video generation
- Automatic result downloading
- Support for custom parameters and input images
"""

import argparse
import json
import os
import sys
import time
import socket
import subprocess
from pathlib import Path
from urllib import request, error

# Default ComfyUI endpoint
DEFAULT_ENDPOINT = "http://127.0.0.1:8188"
# Default workflow directory
WORKFLOW_DIR = Path(__file__).parent.parent / "workflow"
# Default output directory
DEFAULT_OUTPUT_DIR = Path.home() / "platform" / "projects" / "output"

class ComfyUIClient:
    """ComfyUI API client."""

    def __init__(self, endpoint=DEFAULT_ENDPOINT, verbose=False):
        self.endpoint = endpoint.rstrip('/')
        self.api_url = f"{self.endpoint}/api"
        self.verbose = verbose

    def check_status(self, timeout=5):
        """Check if ComfyUI server is running."""
        import urllib.request
        import socket
        
        try:
            # Create a custom opener that doesn't use proxy
            proxy_handler = urllib.request.ProxyHandler({})
            opener = urllib.request.build_opener(proxy_handler)
            urllib.request.install_opener(opener)
            
            # Try to connect to the server
            req = urllib.request.Request(f"{self.endpoint}/system_stats", method='GET')
            response = urllib.request.urlopen(req, timeout=timeout)
            return response.getcode() == 200
        except (urllib.error.URLError, socket.timeout, ConnectionError):
            return False
        except Exception as e:
            # For debugging
            if self.verbose:
                print(f"Debug - check_status exception: {e}", file=sys.stderr)
            return False

    def start_comfyui(self):
        """Start ComfyUI server using start.sh script."""
        # Try multiple possible locations for start.sh
        possible_paths = [
            # 1. In the skill's script directory (backup copy)
            Path(__file__).parent / "start.sh",
            # 2. In the ComfyUI installation directory (primary)
            Path.home() / "tools" / "ComfyUI" / "start.sh",
            # 3. Just start.sh in ComfyUI directory
            Path.home() / "tools" / "ComfyUI" / "start.sh",
        ]
        
        start_script = None
        for path in possible_paths:
            if path.exists():
                start_script = path
                break
        
        if not start_script:
            print(f"Error: start.sh not found in any of these locations:", file=sys.stderr)
            for path in possible_paths:
                print(f"  - {path}", file=sys.stderr)
            return False

        try:
            # Start in background from ComfyUI installation directory
            comfyui_dir = start_script.parent
            print(f"Starting ComfyUI server from {comfyui_dir}...", file=sys.stderr)
            
            process = subprocess.Popen(
                [str(start_script)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=comfyui_dir
            )
            print(f"ComfyUI server starting (PID: {process.pid})...", file=sys.stderr)
            
            # Wait for server to start (longer wait for ComfyUI)
            for i in range(30):  # Wait up to 30 seconds
                time.sleep(1)
                if self.check_status(timeout=2):
                    print(f"ComfyUI server started successfully after {i+1} seconds.", file=sys.stderr)
                    return True
                if i % 5 == 0:
                    print(f"Waiting for ComfyUI to start... ({i+1}s)", file=sys.stderr)
            
            print("ComfyUI server may have started but not responding.", file=sys.stderr)
            return False
        except Exception as e:
            print(f"Error starting ComfyUI: {e}", file=sys.stderr)
            return False

    def get_system_stats(self):
        """Get ComfyUI system statistics."""
        try:
            req = request.Request(f"{self.endpoint}/system_stats", method='GET')
            response = request.urlopen(req, timeout=10)
            return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            print(f"Error getting system stats: {e}", file=sys.stderr)
            return None

    def list_models(self, model_type=None):
        """List available models."""
        try:
            req = request.Request(f"{self.endpoint}/object_info", method='GET')
            response = request.urlopen(req, timeout=10)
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

    def list_workflows(self):
        """List available workflow templates."""
        if not WORKFLOW_DIR.exists():
            return []

        workflows = []
        for file in WORKFLOW_DIR.glob("*.json"):
            workflows.append(file.stem)

        return sorted(workflows)

    def queue_prompt(self, workflow):
        """Queue a prompt to ComfyUI."""
        try:
            # Check if workflow is in old format (has 'nodes' key)
            # or new format (dict with numeric string keys)
            if 'nodes' in workflow:
                # Old format, send as-is
                prompt_data = workflow
            else:
                # New format, need to reconstruct
                prompt_data = {}
                for key, value in workflow.items():
                    if key.isdigit():
                        prompt_data[key] = value
            
            data = json.dumps({"prompt": prompt_data}).encode('utf-8')
            
            # Create a custom opener that doesn't use proxy
            proxy_handler = request.ProxyHandler({})
            opener = request.build_opener(proxy_handler)
            request.install_opener(opener)
            
            req = request.Request(
                f"{self.api_url}/prompt",
                data=data,
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            response = request.urlopen(req, timeout=30)
            result = json.loads(response.read().decode('utf-8'))
            return result.get('prompt_id'), result.get('number')
        except Exception as e:
            print(f"Error queueing prompt: {e}", file=sys.stderr)
            return None, None

    def get_history(self, prompt_id):
        """Get generation history for a prompt ID."""
        try:
            req = request.Request(f"{self.api_url}/history/{prompt_id}", method='GET')
            response = request.urlopen(req, timeout=30)
            return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            print(f"Error getting history: {e}", file=sys.stderr)
            return None

    def get_image(self, filename, subfolder, folder_type):
        """Download generated image."""
        try:
            url = f"{self.endpoint}/view?filename={filename}&subfolder={subfolder}&type={folder_type}"
            req = request.Request(url, method='GET')
            response = request.urlopen(req, timeout=60)
            return response.read()
        except Exception as e:
            print(f"Error downloading image: {e}", file=sys.stderr)
            return None

def load_workflow_template(workflow_name):
    """Load workflow template from file or path."""
    # Check if it's an absolute or relative path
    workflow_path = Path(workflow_name)
    if workflow_path.exists():
        # It's a direct file path
        pass
    else:
        # Try in workflow directory
        workflow_path = WORKFLOW_DIR / f"{workflow_name}.json"
        if not workflow_path.exists():
            # Try without .json extension
            workflow_path = WORKFLOW_DIR / workflow_name
            if not workflow_path.exists():
                return None

    try:
        with open(workflow_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
            # If data has 'nodes' key, it's old format
            # If it doesn't have 'nodes' but has numeric string keys, it's new format
            # We need to convert new format to old format for our processing
            if 'nodes' not in data:
                # This is new format, convert to old format
                nodes = []
                for node_id, node_data in data.items():
                    if node_id.isdigit():  # Only process node entries
                        node_data['id'] = int(node_id)
                        node_data['type'] = node_data.get('class_type', 'Unknown')
                        nodes.append(node_data)
                
                # Create old format structure
                old_format = {
                    'nodes': nodes,
                    'links': [],  # We don't have link info in new format
                    'groups': [],
                    'config': {},
                    'extra': {},
                    'version': 0.4
                }
                return old_format
            else:
                # Already old format
                return data
                
    except Exception as e:
        print(f"Error loading workflow {workflow_name}: {e}", file=sys.stderr)
        return None

def find_node_by_title(workflow, title_pattern):
    """Find node in workflow by title pattern."""
    for node_data in workflow.get('nodes', []):
        if 'title' in node_data and title_pattern.lower() in node_data['title'].lower():
            return node_data.get('id'), node_data
    return None, None

def find_node_by_type(workflow, node_type):
    """Find node in workflow by type."""
    for node_data in workflow.get('nodes', []):
        if node_data.get('type') == node_type:
            return node_data.get('id'), node_data
    return None, None

def replace_prompt_in_workflow(workflow, prompt, negative_prompt=None):
    """Replace prompt in workflow nodes."""
    # Handle different workflow formats
    nodes = workflow.get('nodes', [])
    
    # If nodes is a dict (new format), convert to list
    if isinstance(nodes, dict):
        nodes_list = []
        for node_id, node_data in nodes.items():
            node_data['_id'] = node_id  # Keep original ID
            nodes_list.append(node_data)
        nodes = nodes_list
    
    # Look for CLIPTextEncode nodes
    for node_data in nodes:
        if node_data.get('type') == 'CLIPTextEncode' or node_data.get('class_type') == 'CLIPTextEncode':
            # Check if it's positive or negative prompt based on title or position
            title = node_data.get('title', '').lower()
            inputs = node_data.get('inputs', {})
            
            if 'negative' in title or (negative_prompt and inputs.get('text') == ''):
                if negative_prompt:
                    inputs['text'] = negative_prompt
            else:
                inputs['text'] = prompt

    # Also look for nodes with 'prompt' in their inputs
    for node_data in nodes:
        inputs = node_data.get('inputs', {})
        if 'prompt' in inputs:
            inputs['prompt'] = prompt
        if negative_prompt and 'negative_prompt' in inputs:
            inputs['negative_prompt'] = negative_prompt

def replace_image_input(workflow, image_path):
    """Replace image input in workflow."""
    # Handle different workflow formats
    nodes = workflow.get('nodes', [])
    
    # If nodes is a dict (new format), convert to list
    if isinstance(nodes, dict):
        nodes_list = []
        for node_id, node_data in nodes.items():
            node_data['_id'] = node_id
            nodes_list.append(node_data)
        nodes = nodes_list
    
    # Look for LoadImage nodes
    for node_data in nodes:
        if node_data.get('type') == 'LoadImage' or node_data.get('class_type') == 'LoadImage':
            node_data['inputs']['image'] = image_path
            return True

    # Look for nodes with 'image' input
    for node_data in nodes:
        inputs = node_data.get('inputs', {})
        if 'image' in inputs:
            inputs['image'] = image_path
            return True

    return False

def replace_parameter(workflow, key, value):
    """Replace a specific parameter in workflow."""
    # Convert value to appropriate type
    try:
        if value.lower() in ('true', 'false'):
            value = value.lower() == 'true'
        elif '.' in value:
            value = float(value)
        else:
            value = int(value)
    except (ValueError, AttributeError):
        pass  # Keep as string

    # Handle different workflow formats
    nodes = workflow.get('nodes', [])
    
    # If nodes is a dict (new format), convert to list
    if isinstance(nodes, dict):
        nodes_list = []
        for node_id, node_data in nodes.items():
            node_data['_id'] = node_id
            nodes_list.append(node_data)
        nodes = nodes_list
    
    # Search through all nodes for this parameter
    replaced = False
    for node_data in nodes:
        inputs = node_data.get('inputs', {})
        if key in inputs:
            inputs[key] = value
            replaced = True

    return replaced

def is_video_task(workflow):
    """Check if workflow is for video generation."""
    # Handle different workflow formats
    nodes = workflow.get('nodes', [])
    
    # If nodes is a dict (new format), convert to list
    if isinstance(nodes, dict):
        nodes_list = []
        for node_id, node_data in nodes.items():
            node_data['_id'] = node_id
            nodes_list.append(node_data)
        nodes = nodes_list
    
    # Look for video-related nodes
    video_nodes = ['VideoCombine', 'LoadVideo', 'SaveVideo', 'VHS_VideoCombine']
    for node_data in nodes:
        node_type = node_data.get('type') or node_data.get('class_type')
        if node_type in video_nodes:
            return True

    # Check workflow name
    workflow_str = json.dumps(workflow).lower()
    video_keywords = ['video', 'vidio', 'motion', 'temporal']
    for keyword in video_keywords:
        if keyword in workflow_str:
            return True

    return False

def ensure_server_running(client, auto_start=False):
    """Ensure ComfyUI server is running."""
    if client.check_status():
        print("ComfyUI server is running.", file=sys.stderr)
        return True

    print("ComfyUI server is not running.", file=sys.stderr)

    if auto_start:
        print("Attempting to start ComfyUI server...", file=sys.stderr)
        if client.start_comfyui():
            # Wait for server to be ready
            for i in range(30):  # Wait up to 30 seconds
                time.sleep(1)
                if client.check_status():
                    print("ComfyUI server started successfully.", file=sys.stderr)
                    return True
                if i % 5 == 0:
                    print(f"Waiting for server to start... ({i+1}s)", file=sys.stderr)

        print("Failed to start ComfyUI server.", file=sys.stderr)

    return False

def main():
    parser = argparse.ArgumentParser(
        description="OpenClaw ComfyUI Skill - Command-line interface for ComfyUI generation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  python3 comfyui.py --workflow text-to-image --prompt "a cute puppy" -o output.png
  python3 comfyui.py --workflow image-to-image --prompt "anime style" --image input.jpg -o output.png
  python3 comfyui.py --workflow text-to-video --prompt "a cat running" -o output.mp4
  python3 comfyui.py --list --type checkpoint
  python3 comfyui.py --info
  python3 comfyui.py --list --workflows
"""
    )

    # Execution parameters
    parser.add_argument("--workflow", "-w", help="Workflow template name (without .json extension)")
    parser.add_argument("--prompt", "-p", help="Positive prompt text")
    parser.add_argument("--negative", "-n", help="Negative prompt text")
    parser.add_argument("--param", action="append", help="Custom parameter as key=value (repeatable)")
    parser.add_argument("--image", "-i", help="Input image path for image-to-image")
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

    # Initialize client
    client = ComfyUIClient(args.endpoint, args.verbose)

    # Handle tool commands
    if args.check:
        if client.check_status():
            print("ComfyUI server is running.")
            sys.exit(0)
        else:
            print("ComfyUI server is not running.")
            sys.exit(1)

    if args.info:
        if not ensure_server_running(client, not args.no_auto_start):
            sys.exit(1)

        stats = client.get_system_stats()
        if stats:
            print(json.dumps(stats, indent=2, ensure_ascii=False))
        else:
            print("Failed to get server information.")
        sys.exit(0)

    if args.list:
        if not ensure_server_running(client, not args.no_auto_start):
            sys.exit(1)

        if args.type == 'workflows':
            workflows = client.list_workflows()
            print("Available workflow templates:")
            for wf in workflows:
                print(f"  - {wf}")
        else:
            models = client.list_models(args.type)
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
    if not ensure_server_running(client, not args.no_auto_start):
        sys.exit(1)

    # Load workflow template
    workflow_data = load_workflow_template(args.workflow)
    if not workflow_data:
        print(f"Error: Workflow '{args.workflow}' not found in {WORKFLOW_DIR}", file=sys.stderr)
        sys.exit(1)

    # Apply parameter substitutions
    if args.prompt:
        replace_prompt_in_workflow(workflow_data, args.prompt, args.negative)

    if args.image:
        if not replace_image_input(workflow_data, args.image):
            print(f"Warning: Could not find image input node in workflow. Image parameter may be ignored.",
                  file=sys.stderr)

    if args.param:
        for param in args.param:
            if '=' not in param:
                print(f"Error: Invalid --param format '{param}', expected key=value", file=sys.stderr)
                sys.exit(1)
            key, value = param.split('=', 1)
            if not replace_parameter(workflow_data, key, value):
                print(f"Warning: Parameter '{key}' not found in workflow.", file=sys.stderr)

    # Check task type
    is_video = is_video_task(workflow_data)

    # For video tasks, print notification
    if is_video:
        print("开始生成啦，视频一般需要几分钟，请稍等～ 🎬", file=sys.stderr)
        # Flush to ensure message is seen
        sys.stderr.flush()

    # Queue the prompt
    prompt_id, prompt_number = client.queue_prompt(workflow_data)
    if not prompt_id:
        print("Error: Failed to queue prompt.", file=sys.stderr)
        sys.exit(1)

    print(f"Prompt queued with ID: {prompt_id}", file=sys.stderr)

    # Poll for completion
    print("Waiting for generation to complete...", end="", flush=True, file=sys.stderr)

    max_wait_time = 600  # 10 minutes for images, extend for videos
    if is_video:
        max_wait_time = 1200  # 20 minutes for videos

    start_time = time.time()
    while time.time() - start_time < max_wait_time:
        history = client.get_history(prompt_id)
        if history and prompt_id in history:
            prompt_data = history[prompt_id]
            if prompt_data.get('status', {}).get('completed', False):
                print(" done", file=sys.stderr)
                break

        print(".", end="", flush=True, file=sys.stderr)
        time.sleep(2)
    else:
        print(f"\nError: Generation timed out after {max_wait_time} seconds.", file=sys.stderr)
        sys.exit(1)

    # Get results
    history = client.get_history(prompt_id)
    if not history or prompt_id not in history:
        print("Error: Failed to get generation results.", file=sys.stderr)
        sys.exit(1)

    prompt_data = history[prompt_id]
    outputs = prompt_data.get('outputs', {})

    # Find output images/files
    output_files = []
    for node_id, node_output in outputs.items():
        if 'images' in node_output:
            for image_info in node_output['images']:
                output_files.append(image_info)

    if not output_files:
        # Try to find any files in outputs
        for node_id, node_output in outputs.items():
            for key, value in node_output.items():
                if isinstance(value, dict) and 'filename' in value:
                    output_files.append(value)

    if not output_files:
        print("Error: No output files generated.", file=sys.stderr)
        sys.exit(1)

    # Download the first output file
    output_info = output_files[0]
    filename = output_info.get('filename')
    subfolder = output_info.get('subfolder', '')
    folder_type = output_info.get('type', 'output')

    image_data = client.get_image(filename, subfolder, folder_type)
    if not image_data:
        print("Error: Failed to download generated file.", file=sys.stderr)
        sys.exit(1)

    # Save to output path
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'wb') as f:
        f.write(image_data)

    # Print output path for the skill
    print(f"OUTPUT_FILE:{output_path.resolve()}")

    # Print duration info (for compatibility with existing skill)
    print("DURATION:0s")

if __name__ == "__main__":
    main()
