#!/usr/bin/env python3
"""
测试解析后的工作流
"""

import json
import requests
import os
import sys

# 禁用代理
os.environ['NO_PROXY'] = '*'

def test_workflow(workflow_path):
    """测试工作流是否能正常提交"""
    endpoint = "http://127.0.0.1:8188"
    
    # 加载工作流
    with open(workflow_path, 'r') as f:
        workflow = json.load(f)
    
    print(f"测试工作流: {workflow_path}")
    print(f"节点数量: {len(workflow.get('nodes', []))}")
    
    # 创建session
    session = requests.Session()
    session.trust_env = False
    
    # 测试API连接
    print("\n1. 测试API连接...")
    try:
        response = session.get(f"{endpoint}/system_stats", timeout=10)
        if response.status_code == 200:
            print("   ✅ API连接正常")
        else:
            print(f"   ❌ API连接失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ API连接错误: {e}")
        return False
    
    # 提交工作流
    print("\n2. 提交工作流...")
    try:
        response = session.post(f"{endpoint}/api/prompt", json={"prompt": workflow}, timeout=30)
        print(f"   状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            prompt_id = result.get('prompt_id')
            print(f"   ✅ 提交成功!")
            print(f"   提示词ID: {prompt_id}")
            return True
        else:
            print(f"   ❌ 提交失败: {response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ 提交异常: {e}")
        return False

def main():
    print("=" * 60)
    print("测试解析后的SD3工作流")
    print("=" * 60)
    
    workflow_path = "workflow/landscape_final_fixed.json"
    
    if not os.path.exists(workflow_path):
        print(f"❌ 工作流文件不存在: {workflow_path}")
        return 1
    
    success = test_workflow(workflow_path)
    
    if success:
        print("\n" + "=" * 60)
        print("✅ 工作流测试通过!")
        print("工作流已成功提交到ComfyUI")
        print("请检查ComfyUI界面查看生成进度")
        print("=" * 60)
        return 0
    else:
        print("\n" + "=" * 60)
        print("❌ 工作流测试失败")
        print("=" * 60)
        return 1

if __name__ == "__main__":
    sys.exit(main())