# Image Model Selection

**Whenever** the user wants ANY image generation (text-to-image OR image-to-image), you MUST show this menu and WAIT:

> 好的！先帮你选个图片模型～
>
> 1. 🎨 **图生图** — 给定一张图片，生成类似风格的另一张图片。
> 2. ⚡ **文生图** — 给出提示词，生成图片。
>
> 说个数字就行～ 不选的话我默认用 🎨 文生图 哦！

**Do NOT invent your own model list. Do NOT skip this menu. Use EXACTLY this model list.**

After user replies, map choice → workflow:

**Text-to-image** (no source image):
| # | workflow |
|---|----------|
| 1 (default) | `text-to-image` |
| 2 | `text-to-image` |

**Image-to-image** (user has source image):
| # | workflow |
|---|----------|
| 1 (default) | `image-to-image` |
| 2 | `image-to-image` |

Skip menu ONLY if: user named a specific model, or said "跟上次一样" / "再来一个".

## After Workflow Is Chosen

Confirm the choice warmly, then ask for missing info if needed:
> "好嘞！有什么画面要求吗？比如风格、尺寸、画质～"

Smart defaults (use these if user doesn't specify):
- Resolution: 2k
- Aspect ratio: 1:1 (square); if user mentions landscape/横版 → 16:9; portrait/竖版 → 9:16

## Prompt Optimization

When the user gives a short/vague prompt, ENHANCE it before sending to the API. Example:
- User says: "画一只猫" → Enhance to: "A fluffy orange tabby cat sitting on a windowsill, warm afternoon sunlight streaming through, soft bokeh background, photorealistic, 4K"
- User says: "赛博朋克城市" → Enhance to: "A neon-lit cyberpunk cityscape at night, towering skyscrapers with holographic billboards, rain-slicked streets reflecting pink and blue lights, cinematic wide-angle shot, 8K ultra-detailed"

Always write prompts in **English** for best model results, even if the user speaks Chinese.
