# OpenClaw ComfyUI Skill

本地ComfyUI文生图、文生视频技能，通过本地ComfyUI环境生成图像、视频、音频和3D模型。

## 功能特性

- ✅ **文生图** (Text-to-Image) - 使用提示词生成高质量图像
- ✅ **图生图** (Image-to-Image) - 基于现有图像生成新图像
- ✅ **文生视频** (Text-to-Video) - 使用提示词生成短视频
- ✅ **图生视频** (Image-to-Video) - 基于图像生成视频
- ✅ **自动服务器管理** - 自动检查并启动ComfyUI服务器
- ✅ **工作流模板** - 预置优化的ComfyUI工作流
- ✅ **参数自定义** - 支持自定义分辨率、长宽比等参数

## 安装要求

### 系统要求
- Linux/WSL2 (推荐)
- Python 3.8+
- ComfyUI 已安装并配置
- NVIDIA GPU (推荐，支持CUDA)

### ComfyUI安装
确保已安装ComfyUI并可以正常运行：
```bash
# 克隆ComfyUI仓库
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
pip install -r requirements.txt
```

## 安装技能

```bash
# 进入技能目录
cd OpenClaw_ComfyUI_Skill

# 运行安装脚本
chmod +x install.sh
./install.sh
```

安装脚本会自动将技能复制到OpenClaw的skills目录。

## 使用方法

### 1. 检查ComfyUI状态
```bash
python3 scripts/comfyui.py --check
```

### 2. 查看可用工作流
```bash
python3 scripts/comfyui.py --list --type workflows
```

### 3. 查看服务器信息
```bash
python3 scripts/comfyui.py --info
```

### 4. 文生图示例
```bash
python3 scripts/comfyui.py \
  --workflow text-to-image \
  --prompt "a cute puppy, 4K cinematic" \
  --param resolution=2k \
  --param aspectRatio=16:9 \
  -o ~/platform/projects/output/image/puppy_$(date +%s).png
```

### 5. 图生图示例
```bash
python3 scripts/comfyui.py \
  --workflow image-to-image \
  --prompt "anime style" \
  --image input.jpg \
  -o ~/platform/projects/output/image/anime_$(date +%s).png
```

### 6. 文生视频示例
```bash
python3 scripts/comfyui.py \
  --workflow text-to-video \
  --prompt "a cat running in the park" \
  -o ~/platform/projects/output/video/cat_$(date +%s).mp4
```

## 工作流模板

技能包含以下预置工作流：

1. **text-to-image.json** - 文生图工作流
2. **text-to-vidio.json** - 文生视频工作流
3. **image-to-image.json** - 图生图工作流（待创建）
4. **image-to-vidio.json** - 图生视频工作流（待创建）

## 在OpenClaw中使用

当用户要求本地生成图像或视频时，使用此技能：

1. **本地生成** → 使用此ComfyUI技能
2. **在线生成** → 使用OpenClaw_RH_Skills

### 对话示例
```
用户：帮我用本地方式生成一张猫的图片
大龙虾：好的！先帮你选个图片模型～
      1. 🎨 图生图 — 给定一张图片，生成类似风格的另一张图片。
      2. ⚡ 文生图 — 给出提示词，生成图片。
      
      说个数字就行～ 不选的话我默认用 ⚡ 文生图 哦！

用户：2
大龙虾：好嘞！有什么画面要求吗？比如风格、尺寸、画质～
用户：一只可爱的橘猫，在窗台上晒太阳
大龙虾：搞定啦！开始生成～
      （自动调用comfyui.py脚本生成图片）
      图片生成好了！要不要做成视频？🐱
```

## 配置说明

### ComfyUI服务器配置
默认服务器地址：`http://127.0.0.1:8188`

如需修改，可通过`--endpoint`参数指定：
```bash
python3 scripts/comfyui.py --endpoint http://192.168.1.100:8188 --check
```

### 输出目录配置
默认输出目录：`~/platform/projects/output/`

目录结构：
```
~/platform/projects/output/
├── image/     # 图片输出
├── video/     # 视频输出
├── audio/     # 音频输出
└── 3d/        # 3D模型输出
```

## 故障排除

### 1. ComfyUI服务器未启动
```bash
# 手动启动ComfyUI
cd /path/to/ComfyUI
source venv/bin/activate
python main.py --listen 0.0.0.0 --port 8188
```

### 2. 权限问题
```bash
# 确保脚本可执行
chmod +x scripts/*.py scripts/*.sh
```

### 3. Python依赖问题
```bash
# 安装所需依赖
pip install requests urllib3
```

### 4. 网络连接问题
```bash
# 检查服务器是否可达
curl http://127.0.0.1:8188/system_stats
```

## 开发说明

### 添加新工作流
1. 在ComfyUI中创建并测试工作流
2. 导出为JSON文件
3. 保存到`workflow/`目录
4. 更新SKILL.md中的工作流列表

### 扩展功能
- 修改`scripts/comfyui.py`添加新功能
- 更新`references/`目录下的文档
- 添加新的工作流模板

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！

## 更新日志

### v1.0.0 (2026-03-26)
- 初始版本发布
- 支持文生图、文生视频
- 自动服务器管理
- 预置工作流模板