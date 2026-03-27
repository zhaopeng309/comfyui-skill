#!/bin/bash

# OpenClaw ComfyUI Skill Installer

set -e

echo "🚀 Installing OpenClaw ComfyUI Skill..."

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_NAME="comfyui"
SKILL_SOURCE="$SCRIPT_DIR"

# Determine OpenClaw skills directory
if [ -d "/home/designer/.openclaw/workspace/skills" ]; then
    SKILLS_DIR="/home/designer/.openclaw/workspace/skills"
elif [ -d "$HOME/.openclaw/workspace/skills" ]; then
    SKILLS_DIR="$HOME/.openclaw/workspace/skills"
else
    echo "❌ OpenClaw skills directory not found!"
    echo "Please specify the OpenClaw skills directory:"
    read -p "Skills directory: " SKILLS_DIR
fi

# Create skills directory if it doesn't exist
mkdir -p "$SKILLS_DIR"

# Target skill directory
TARGET_DIR="$SKILLS_DIR/$SKILL_NAME"

echo "📁 Source: $SKILL_SOURCE"
echo "🎯 Target: $TARGET_DIR"

# Check if skill already exists
if [ -d "$TARGET_DIR" ]; then
    echo "⚠️  Skill already exists at $TARGET_DIR"
    echo "Options:"
    echo "  1) Overwrite (backup existing)"
    echo "  2) Update (merge changes)"
    echo "  3) Cancel"
    read -p "Choose option (1-3): " choice
    
    case $choice in
        1)
            # Backup existing
            BACKUP_DIR="${TARGET_DIR}_backup_$(date +%Y%m%d_%H%M%S)"
            echo "📦 Backing up existing skill to $BACKUP_DIR"
            mv "$TARGET_DIR" "$BACKUP_DIR"
            ;;
        2)
            echo "🔄 Merging changes..."
            # Continue with copy
            ;;
        3)
            echo "❌ Installation cancelled."
            exit 0
            ;;
        *)
            echo "❌ Invalid choice. Installation cancelled."
            exit 1
            ;;
    esac
fi

# Copy skill files
echo "📋 Copying skill files..."
rsync -av --exclude='.git' --exclude='__pycache__' --exclude='*.pyc' "$SKILL_SOURCE/" "$TARGET_DIR/"

# Make scripts executable
chmod +x "$TARGET_DIR/scripts/"*.sh 2>/dev/null || true
chmod +x "$TARGET_DIR/scripts/"*.py 2>/dev/null || true

# Create necessary directories if they don't exist
mkdir -p "$TARGET_DIR/templates" 2>/dev/null || true
mkdir -p "$TARGET_DIR/assets" 2>/dev/null || true
mkdir -p "$TARGET_DIR/examples" 2>/dev/null || true

echo "✅ Skill installed successfully!"
echo ""
echo "📖 Usage:"
echo "   When user asks for local image/video generation, use this skill."
echo "   The skill will automatically check if ComfyUI is running and start it if needed."
echo ""
echo "🔧 Test the skill:"
echo "   cd $TARGET_DIR"
echo "   python3 scripts/comfyui.py --check"
echo ""
echo "🎨 Example commands:"
echo "   python3 scripts/comfyui.py --workflow text-to-image --prompt \"a cute cat\" -o ~/test.png"
echo "   python3 scripts/comfyui.py --list --type workflows"
echo "   python3 scripts/comfyui.py --info"
echo ""
echo "💡 Remember:"
echo "   - For local generation: Use this ComfyUI skill"
echo "   - For online generation: Use OpenClaw_RH_Skills"
echo ""
echo "🦞 Happy generating!"