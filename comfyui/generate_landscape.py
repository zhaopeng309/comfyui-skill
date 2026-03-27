#!/usr/bin/env python3
"""
Generate landscape image using custom workflow
"""

import json
import requests
import time
import sys
import os
from pathlib import Path

# Disable proxy
os.environ['NO_PROXY'] = '*'
os.environ['no_proxy'] = '*'

def generate_with_workflow(workflow_path, output_filename="landscape"):
    """Generate image using workflow file."""
    endpoint = "http://127.0.0.1:8188"
    
    # Load custom workflow
    with open(workflow_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)
    
    print("Using custom workflow...")
    print(f"Workflow nodes: {len(workflow.get('nodes', []))}")
    
    # Create session without proxy
    session = requests.Session()
    session.trust_env = False
    
    # Queue prompt
    try:
        print("Queueing prompt...")
        response = session.post(f"{endpoint}/api/prompt", json={"prompt": workflow}, timeout=30)
        
        if response.status_code != 200:
            print(f"Error: {response.status_code} - {response.text}")
            return None
        
        result = response.json()
        prompt_id = result.get('prompt_id')
        print(f"Prompt queued with ID: {prompt_id}")
        return prompt_id
        
    except Exception as e:
        print(f"Exception: {e}")
        return None

def wait_for_result(prompt_id, timeout=180):
    """Wait for generation and return image data."""
    endpoint = "http://127.0.0.1:8188"
    session = requests.Session()
    session.trust_env = False
    
    print(f"\nWaiting for generation (max {timeout}s)...")
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            # Check history
            response = session.get(f"{endpoint}/api/history/{prompt_id}", timeout=10)
            if response.status_code == 200:
                history = response.json()
                if prompt_id in history:
                    prompt_data = history[prompt_id]
                    status = prompt_data.get('status', {})
                    
                    if status.get('completed', False):
                        print("Generation completed!")
                        
                        # Check for errors
                        if status.get('status_str') == 'error':
                            print("Generation failed with error")
                            # Print error details
                            messages = status.get('messages', [])
                            for msg_type, msg_data in messages:
                                if msg_type == 'execution_error':
                                    print(f"Error: {msg_data.get('exception_message', 'Unknown error')}")
                            return None
                        
                        # Get output images
                        outputs = prompt_data.get('outputs', {})
                        for node_id, node_output in outputs.items():
                            if 'images' in node_output:
                                for image_info in node_output['images']:
                                    filename = image_info['filename']
                                    subfolder = image_info.get('subfolder', '')
                                    folder_type = image_info.get('type', 'output')
                                    
                                    print(f"Found image: {filename}")
                                    
                                    # Download image
                                    url = f"{endpoint}/view?filename={filename}&subfolder={subfolder}&type={folder_type}"
                                    img_response = session.get(url, timeout=60)
                                    if img_response.status_code == 200:
                                        return img_response.content
                        
                        print("No images in output")
                        return None
            
            print(".", end="", flush=True)
            time.sleep(3)
            
        except Exception as e:
            print(f"Error checking status: {e}")
            time.sleep(3)
    
    print("\nTimeout")
    return None

def save_image(image_data, filename):
    """Save image to file."""
    output_dir = Path.home() / "platform" / "projects" / "output" / "image"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = output_dir / filename
    
    with open(output_path, 'wb') as f:
        f.write(image_data)
    
    return output_path

def main():
    print("=" * 60)
    print("Generating Landscape Painting")
    print("=" * 60)
    
    # Use custom workflow
    workflow_path = Path(__file__).parent / "workflow" / "landscape_painting.json"
    
    if not workflow_path.exists():
        print(f"Error: Workflow not found at {workflow_path}")
        return 1
    
    print(f"Using workflow: {workflow_path.name}")
    
    # Generate
    prompt_id = generate_with_workflow(workflow_path)
    if not prompt_id:
        print("Failed to queue prompt")
        return 1
    
    # Wait for result
    image_data = wait_for_result(prompt_id, timeout=120)
    
    if image_data:
        # Save image
        timestamp = int(time.time())
        filename = f"landscape_painting_{timestamp}.png"
        output_path = save_image(image_data, filename)
        
        print("\n" + "=" * 60)
        print("✅ SUCCESS!")
        print(f"📁 Image saved: {output_path}")
        print(f"📊 Size: {len(image_data) / 1024:.1f} KB")
        print("=" * 60)
        
        # In the actual skill, we would now send the image via message tool
        print("\nNote: In the ComfyUI skill, I would now send this image via the message tool.")
        
        return 0
    else:
        print("\n" + "=" * 60)
        print("❌ FAILED")
        print("Generation failed or timed out")
        print("=" * 60)
        
        # Check queue status
        print("\nChecking queue status...")
        try:
            session = requests.Session()
            session.trust_env = False
            response = session.get("http://127.0.0.1:8188/api/queue", timeout=10)
            if response.status_code == 200:
                queue_data = response.json()
                print(f"Running: {len(queue_data.get('queue_running', []))}")
                print(f"Pending: {len(queue_data.get('queue_pending', []))}")
        except:
            pass
        
        return 1

if __name__ == "__main__":
    sys.exit(main())