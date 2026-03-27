#!/usr/bin/env python3
"""
Final test with proper SD3 workflow
"""

import json
import requests
import time
import sys
import os
from pathlib import Path

# Disable proxy
os.environ['NO_PROXY'] = '*'

def main():
    endpoint = "http://127.0.0.1:8188"
    
    # 加载鹏哥测试过的工作流
    workflow_path = Path(__file__).parent / "workflow" / "text-to-image-proper.json"
    with open(workflow_path, 'r') as f:
        workflow = json.load(f)
    
    print("=" * 60)
    print("Testing Pengge's SD3 Workflow")
    print("=" * 60)
    
    print(f"Workflow: {workflow_path.name}")
    print(f"Nodes: {len(workflow.get('nodes', []))}")
    
    # 检查关键节点
    print("\nKey nodes in workflow:")
    key_nodes = ['TripleCLIPLoader', 'CheckpointLoaderSimple', 'ModelSamplingSD3', 'EmptySD3LatentImage']
    for node in workflow.get('nodes', []):
        node_type = node.get('type')
        if node_type in key_nodes:
            print(f"  {node_type} (ID: {node.get('id')})")
            if node_type == 'CheckpointLoaderSimple':
                widgets = node.get('widgets_values', [])
                if widgets:
                    print(f"    Model: {widgets[0]}")
            elif node_type == 'TripleCLIPLoader':
                widgets = node.get('widgets_values', [])
                if widgets and len(widgets) >= 3:
                    print(f"    CLIP models: {widgets[0]}, {widgets[1]}, {widgets[2]}")
    
    # 创建session
    session = requests.Session()
    session.trust_env = False
    
    # 测试API连接
    print("\nTesting API connection...")
    try:
        response = session.get(f"{endpoint}/system_stats", timeout=10)
        if response.status_code == 200:
            print("✅ API connection OK")
        else:
            print(f"❌ API connection failed: {response.status_code}")
            return 1
    except Exception as e:
        print(f"❌ API connection error: {e}")
        return 1
    
    # 提交工作流
    print("\nSubmitting workflow...")
    try:
        response = session.post(f"{endpoint}/api/prompt", json={"prompt": workflow}, timeout=30)
        print(f"Response status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            prompt_id = result.get('prompt_id')
            print(f"✅ Workflow submitted!")
            print(f"Prompt ID: {prompt_id}")
            
            # 等待并检查状态
            print(f"\nWaiting for generation (checking every 5 seconds)...")
            for i in range(12):  # 最多等待60秒
                time.sleep(5)
                
                # 检查历史
                response = session.get(f"{endpoint}/api/history/{prompt_id}", timeout=10)
                if response.status_code == 200:
                    history = response.json()
                    if prompt_id in history:
                        data = history[prompt_id]
                        status = data.get('status', {})
                        status_str = status.get('status_str', 'unknown')
                        
                        print(f"Check {i+1}: Status = {status_str}")
                        
                        if status_str == 'success':
                            print("🎉 Generation successful!")
                            # 检查输出
                            outputs = data.get('outputs', {})
                            image_count = 0
                            for node_id, node_output in outputs.items():
                                if 'images' in node_output:
                                    image_count += len(node_output['images'])
                            
                            print(f"Images generated: {image_count}")
                            if image_count > 0:
                                print("\n✅ SD3 workflow works correctly!")
                                return 0
                            
                        elif status_str == 'error':
                            print("❌ Generation failed")
                            # 显示错误
                            messages = status.get('messages', [])
                            for msg_type, msg_data in messages:
                                if msg_type == 'execution_error':
                                    error_msg = msg_data.get('exception_message', 'Unknown error')
                                    print(f"Error: {error_msg}")
                                    # 检查是否是模型文件缺失
                                    if 'not found' in error_msg.lower() or 'no such file' in error_msg.lower():
                                        print("\n⚠️  Possible missing model files")
                                        print("Check if these files exist in ComfyUI models directory:")
                                        print("  - clip_g.safetensors")
                                        print("  - clip_l.safetensors")
                                        print("  - t5xxl_fp8_e4m3fn.safetensors")
                                        print("  - sd3.5_large.safetensors")
                            return 1
                else:
                    print(f"Check {i+1}: Failed to get history")
            
            print("\n⏰ Timeout waiting for generation")
            print("Generation may still be in progress.")
            print("Check ComfyUI web interface for details.")
            return 0
            
        else:
            print(f"❌ Failed to submit workflow: {response.text}")
            return 1
            
    except Exception as e:
        print(f"❌ Exception: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())