# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an OpenClaw Skill for ComfyUI integration. It provides a command-line interface to generate images, videos, and other media using ComfyUI workflows. The skill includes workflow templates, parameter substitution, and automatic server management.

## Project Structure

- `scripts/comfyui.py` - Main command-line interface for ComfyUI generation
- `scripts/start.sh` - Script to start ComfyUI server with optimized settings for WSL2/RTX 4090
- `workflow/` - Directory containing ComfyUI workflow templates (JSON files)
  - `text-to-image.json` - Text-to-image generation workflow
  - `text-to-vidio.json` - Text-to-video generation workflow
- `references/` - Documentation files for model selection and output delivery
  - `image-models.md` - Image model selection guidelines
  - `video-models.md` - Video model selection guidelines
  - `output-delivery.md` - Output delivery specifications
- `SKILL.md` - Skill definition file for OpenClaw integration

## Common Commands

### Server Management
```bash
# Check if ComfyUI server is running
python3 scripts/comfyui.py --check

# Get server status and system information
python3 scripts/comfyui.py --info

# List available resources
python3 scripts/comfyui.py --list --type checkpoint
python3 scripts/comfyui.py --list --type lora
python3 scripts/comfyui.py --list --type workflows
```

### Image Generation
```bash
# Text-to-image generation
python3 scripts/comfyui.py \
  --workflow text-to-image \
  --prompt "a cute puppy, 4K cinematic" \
  --param resolution=2k --param aspectRatio=16:9 \
  -o ~/platform/projects/output/image/puppy_$(date +%s).png

# Image-to-image generation
python3 scripts/comfyui.py \
  --workflow image-to-image \
  --prompt "anime style" \
  --image input.jpg \
  -o output.png
```

### Video Generation
```bash
# Text-to-video generation (automatically shows progress notification)
python3 scripts/comfyui.py \
  --workflow text-to-video \
  --prompt "a cat running in the park" \
  -o output.mp4
```

### Parameter Customization
```bash
# Custom parameters via --param (repeatable)
python3 scripts/comfyui.py \
  --workflow text-to-image \
  --prompt "landscape" \
  --param seed=12345 \
  --param steps=30 \
  --param cfg_scale=7.5 \
  -o output.png
```

## Architecture

### ComfyUI Client (`scripts/comfyui.py`)
- **Command-line parser**: Uses argparse with support for all generation parameters
- **Server controller**: Checks ComfyUI status and auto-starts via `start.sh` if needed
- **Workflow engine**: Loads JSON templates from `workflow/` and performs parameter substitution
- **API communication**: Submits prompts, polls for completion, downloads results
- **Task type detection**: Identifies video tasks and shows appropriate notifications

### Workflow Templates
- Stored as JSON files in `workflow/` directory
- Can be referenced by name (without .json extension)
- Support dynamic parameter replacement for prompts, images, and custom parameters
- Video workflows automatically trigger progress notifications

### Parameter Substitution System
- `--prompt`: Replaces positive prompt in CLIPTextEncode nodes
- `--negative`: Replaces negative prompt in CLIPTextEncode nodes
- `--image`: Replaces image input in LoadImage nodes
- `--param key=value`: Replaces any parameter in workflow nodes
- Type conversion: Automatically converts strings to booleans, integers, floats

### Output Delivery
- Generated files are saved to the path specified by `-o`
- Script outputs `OUTPUT_FILE:<path>` for integration with OpenClaw skill system
- Video tasks show "开始生成啦，视频一般需要几分钟，请稍等～ 🎬" notification before starting
- All media delivery follows specifications in `references/output-delivery.md`

## Integration Notes

- The skill expects ComfyUI to be running on `http://127.0.0.1:8188` by default
- Server auto-start requires `start.sh` to be executable and configured correctly
- Workflow templates must be compatible with the installed ComfyUI version
- Generated files are delivered via OpenClaw's message system (not just file paths)
- Chinese-language responses are used for user interaction (per SKILL.md persona)

## Development

- No external dependencies beyond Python standard library
- Uses ComfyUI's REST API for all operations
- Error handling includes server status checks, timeout management, and user-friendly messages
- All file operations use pathlib for cross-platform compatibility

## Reference Documentation

- `SKILL.md` defines the skill's behavior, persona, and critical rules
- `references/image-models.md` specifies image model selection workflow
- `references/video-models.md` specifies video model selection workflow
- `references/output-delivery.md` defines media delivery protocol