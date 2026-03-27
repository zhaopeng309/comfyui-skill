#!/bin/bash
# 测试修正后的工作流

echo "=========================================="
echo "测试修正后的SD3工作流"
echo "=========================================="

cd /home/designer/.openclaw/workspace/skills/comfyui

echo "1. 检查工作流文件..."
if [ ! -f "workflow/landscape_corrected.json" ]; then
    echo "❌ 工作流文件不存在"
    exit 1
fi

echo "✅ 工作流文件存在"

echo -e "\n2. 检查JSON格式..."
python3 -c "
import json
try:
    with open('workflow/landscape_corrected.json', 'r') as f:
        data = json.load(f)
    print('✅ JSON格式正确')
    print(f'   节点数: {len(data.get(\"nodes\", []))}')
except Exception as e:
    print(f'❌ JSON格式错误: {e}')
    exit(1)
"

echo -e "\n3. 测试ComfyUI API连接..."
curl --noproxy "*" -s "http://127.0.0.1:8188/system_stats" > /dev/null
if [ $? -eq 0 ]; then
    echo "✅ API连接正常"
else
    echo "❌ API连接失败"
    exit 1
fi

echo -e "\n4. 提交工作流到ComfyUI..."
echo "   使用详细模式查看错误信息..."
echo "   ------------------------------------------"

curl --noproxy "*" -X POST \
  -H "Content-Type: application/json" \
  -d @workflow/landscape_corrected.json \
  "http://127.0.0.1:8188/api/prompt" \
  -v

EXIT_CODE=$?

echo -e "\n=========================================="
if [ $EXIT_CODE -eq 0 ]; then
    echo "✅ 命令执行成功"
    echo "注意：即使命令成功，也可能返回500错误"
    echo "请查看上面的HTTP响应状态码"
else
    echo "❌ 命令执行失败"
fi
echo "=========================================="

# 如果失败，提供调试建议
if [ $EXIT_CODE -ne 0 ]; then
    echo -e "\n🔍 调试建议："
    echo "1. 检查ComfyUI是否正在运行：ps aux | grep comfy"
    echo "2. 查看ComfyUI控制台输出中的错误信息"
    echo "3. 尝试在ComfyUI Web界面中手动加载工作流"
    echo "4. 检查模型文件是否存在且可访问"
fi