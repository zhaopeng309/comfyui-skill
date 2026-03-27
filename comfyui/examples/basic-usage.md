# ComfyUI Skill 使用示例

## 示例1：文生图

```bash
# 生成一张猫的图片
python3 scripts/comfyui.py \
  --workflow text-to-image \
  --prompt "a cute orange tabby cat sitting on a windowsill, warm sunlight, photorealistic, 4K" \
  --param resolution=2k \
  --param aspectRatio=1:1 \
  -o ~/platform/projects/output/image/cat_$(date +%s).png
```

## 示例2：图生图

```bash
# 将现有图片转换为动漫风格
python3 scripts/comfyui.py \
  --workflow image-to-image \
  --prompt "anime style, studio ghibli, masterpiece" \
  --image ~/Downloads/input_photo.jpg \
  --param strength=0.7 \
  -o ~/platform/projects/output/image/anime_$(date +%s).png
```

## 示例3：文生视频

```bash
# 生成一个猫跑动的视频
python3 scripts/comfyui.py \
  --workflow text-to-video \
  --prompt "a cat running through a field of flowers, cinematic, slow motion" \
  --param duration=5 \
  --param fps=24 \
  -o ~/platform/projects/output/video/cat_running_$(date +%s).mp4
```

## 示例4：图生视频

```bash
# 基于图片生成动画视频
python3 scripts/comfyui.py \
  --workflow image-to-vidio \
  --prompt "cinematic animation, smooth motion" \
  --image ~/platform/projects/output/image/cat_1234567890.png \
  --param motion_strength=0.5 \
  -o ~/platform/projects/output/video/animated_cat_$(date +%s).mp4
```

## 示例5：批量生成

```bash
#!/bin/bash
# batch_generate.sh

PROMPTS=(
  "a majestic dragon flying over mountains, fantasy art"
  "cyberpunk city at night, neon lights, rain"
  "underwater coral reef with tropical fish, photorealistic"
  "ancient temple in jungle, mysterious atmosphere"
)

for i in "${!PROMPTS[@]}"; do
  echo "生成图片 $((i+1)): ${PROMPTS[$i]}"
  python3 scripts/comfyui.py \
    --workflow text-to-image \
    --prompt "${PROMPTS[$i]}" \
    -o ~/platform/projects/output/image/batch_${i}_$(date +%s).png
  sleep 2
done
```

## 示例6：使用自定义参数

```bash
# 自定义各种参数
python3 scripts/comfyui.py \
  --workflow text-to-image \
  --prompt "portrait of a beautiful woman, detailed eyes, soft lighting" \
  --param resolution=4k \
  --param aspectRatio=9:16 \
  --param steps=30 \
  --param cfg_scale=7.5 \
  --param sampler="euler_a" \
  --param seed=123456 \
  -o ~/platform/projects/output/image/portrait_$(date +%s).png
```

## 示例7：检查和管理

```bash
# 检查服务器状态
python3 scripts/comfyui.py --check

# 查看服务器信息
python3 scripts/comfyui.py --info

# 列出所有工作流
python3 scripts/comfyui.py --list --type workflows

# 列出所有模型
python3 scripts/comfyui.py --list --type checkpoint

# 使用自定义服务器地址
python3 scripts/comfyui.py --endpoint http://192.168.1.100:8188 --check
```

## 在OpenClaw对话中使用

当用户说：
- "帮我用本地方式生成一张风景图"
- "用ComfyUI做个视频"
- "图生图，把这张照片变成油画风格"

你应该：
1. 根据references/image-models.md或references/video-models.md显示模型选择菜单
2. 等待用户选择
3. 询问详细要求（提示词、尺寸等）
4. 调用相应的comfyui.py脚本
5. 使用message工具发送生成的文件
6. 提供后续建议（如"要不要做成视频？"）