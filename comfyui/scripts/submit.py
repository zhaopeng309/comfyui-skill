#!/usr/bin/env python3
"""
ComfyUI 工作流提交脚本
专为 API 格式工作流设计，确保提交成功
"""

import json
import sys
import os
import urllib.request
import urllib.error

def load_workflow(filepath):
    """加载工作流文件"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            workflow = json.load(f)
            
        # 验证工作流格式
        if not isinstance(workflow, dict):
            print("❌ 工作流格式错误：应为字典对象")
            return None
            
        # 检查是否是 API 格式（有数字键或节点信息）
        has_api_format = False
        for key in workflow.keys():
            if key.isdigit() or 'class_type' in workflow.get(key, {}):
                has_api_format = True
                break
        
        if not has_api_format:
            print("⚠️  工作流可能不是 API 格式，但会尝试提交")
            
        return workflow
        
    except json.JSONDecodeError as e:
        print(f"❌ JSON 解析错误: {e}")
        return None
    except Exception as e:
        print(f"❌ 无法加载工作流文件: {e}")
        return None

def submit_workflow(workflow_data):
    """提交工作流到 ComfyUI API"""
    api_url = "http://127.0.0.1:8188/api/prompt"
    
    # 准备请求数据
    payload = {"prompt": workflow_data}
    data = json.dumps(payload).encode('utf-8')
    
    # 创建请求
    req = urllib.request.Request(
        api_url,
        data=data,
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    
    try:
        # 发送请求
        response = urllib.request.urlopen(req, timeout=30)
        response_data = json.loads(response.read().decode('utf-8'))
        
        print(f"✅ 工作流提交成功!")
        print(f"   提示词 ID: {response_data.get('prompt_id')}")
        print(f"   节点数: {response_data.get('number', 'N/A')}")
        return True, response_data
        
    except urllib.error.HTTPError as e:
        print(f"❌ HTTP 错误: {e.code} {e.reason}")
        
        try:
            error_body = e.read().decode('utf-8')
            error_json = json.loads(error_body)
            
            if 'error' in error_json:
                error_info = error_json['error']
                print(f"   错误类型: {error_info.get('type')}")
                print(f"   错误信息: {error_info.get('message')}")
                
                # 显示节点错误
                if 'node_errors' in error_json:
                    for node_id, node_error in error_json['node_errors'].items():
                        print(f"   节点 {node_id} 错误:")
                        for err in node_error.get('errors', []):
                            print(f"     - {err.get('message')}: {err.get('details')}")
            
        except:
            print(f"   错误响应: {error_body[:200]}")
            
        return False, None
        
    except Exception as e:
        print(f"❌ 请求错误: {e}")
        return False, None

def check_comfyui_status():
    """检查 ComfyUI 服务状态"""
    try:
        req = urllib.request.Request("http://127.0.0.1:8188/system_stats", method='GET')
        response = urllib.request.urlopen(req, timeout=5)
        return response.getcode() == 200
    except:
        return False

def main():
    if len(sys.argv) != 2:
        print("用法: python3 submit.py <工作流文件路径>")
        print("示例: python3 submit.py ../workflow/landscape_corrected.json")
        print("")
        print("注意：工作流文件必须是 API 格式（新格式）")
        print("在 ComfyUI 中保存工作流时选择 'Save (API format)'")
        sys.exit(1)
    
    workflow_path = sys.argv[1]
    
    print("=" * 60)
    print("🚀 ComfyUI API 工作流提交工具")
    print(f"文件: {workflow_path}")
    print("=" * 60)
    
    # 检查文件是否存在
    if not os.path.exists(workflow_path):
        print(f"❌ 文件不存在: {workflow_path}")
        sys.exit(1)
    
    # 检查 ComfyUI 服务状态
    print("检查 ComfyUI 服务状态...")
    if not check_comfyui_status():
        print("❌ ComfyUI 服务未运行")
        print("请先启动 ComfyUI 服务:")
        print("  cd ~/tools/ComfyUI && ./start.sh")
        sys.exit(1)
    print("✅ ComfyUI 服务正在运行")
    
    # 加载工作流
    print("加载工作流文件...")
    workflow = load_workflow(workflow_path)
    if not workflow:
        sys.exit(1)
    
    # 显示工作流信息
    node_count = len(workflow)
    print(f"✅ 工作流加载成功，包含 {node_count} 个节点")
    
    # 提交工作流
    print("提交工作流到 ComfyUI API...")
    success, result = submit_workflow(workflow)
    
    print("=" * 60)
    if success:
        print("🎉 提交成功!")
        print(f"提示词 ID: {result.get('prompt_id')}")
        print(f"可以在 ComfyUI Web 界面中查看生成进度")
        print(f"URL: http://127.0.0.1:8188")
        sys.exit(0)
    else:
        print("❌ 提交失败")
        print("\n🔧 调试建议:")
        print("1. 确保工作流是 API 格式（在 ComfyUI 中保存时选择 'Save (API format)'）")
        print("2. 在 Web 界面中测试工作流: http://127.0.0.1:8188")
        print("3. 检查 ComfyUI 日志: tail -f ~/tools/ComfyUI/logs/comfyui.log")
        print("4. 确保所有模型文件存在且可访问")
        sys.exit(1)

if __name__ == "__main__":
    main()