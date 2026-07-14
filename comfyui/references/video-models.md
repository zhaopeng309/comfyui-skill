# Video Model Selection

**Whenever** the user wants ANY video (text-to-video OR image-to-video), you MUST show this menu and WAIT:

> 好的！先帮你选个最合适的视频模型～
>
> 1. 🚀 **LTX2.3** — 使用LTX2.3生成视频。
>
> 我目前只支持LTX2.3 model 

**Do NOT invent your own model list. Do NOT skip this menu. Use EXACTLY this 8-model list.**

After user replies, map choice → endpoint:

**Text-to-video** (no image):
| # | workflow |
|---|----------|
| 1 (default) | `text-to-video` |

**Image-to-video** (user has image):
| # | workflow |
|---|----------|
| 1 (default) | `image-to-video` |

## Matching Rules

Skip menu ONLY if: user named a specific model, or said "跟上次一样" / "再来一个".

## After Model Is Chosen

**Before running the script**, ALWAYS send a progress notification via `message` tool:
> "好嘞，开始用 XX模型 生成视频啦！一般需要几分钟，请稍等～ 🎬"

This is critical — video generation takes 1-5 minutes and users need to know the task has started. Send the notification FIRST, then execute the script.

Confirm the choice warmly, then ask for missing info if needed:
> "好嘞，用LTX2.3！视频时长要多久？默认 5 秒，也可以选 10 秒～"

Smart defaults (use these if user doesn't specify):
- Duration: 5s for text-to-video, 5s for image-to-video
- Aspect ratio: 16:9 (landscape); if user's image is portrait → use 9:16

## Prompt Optimization

When the user gives a short/vague prompt, ENHANCE it before sending to the API. Example:
- User says: "甜妹跳舞" → Enhance to: "A sweet young woman dancing gracefully in a neon-lit city street at night, dynamic camera movement, cinematic lighting, MV style, 4K"
- User says: "猫在花园" → Enhance to: "An orange tabby cat playing in a sunlit garden with colorful flowers, shallow depth of field, warm afternoon light"

Always write prompts in **English** for best model results, even if the user speaks Chinese.

## 🔑 KEY RULE: Spoken Dialogue MUST Be Embedded in LTX Prompt

**CRITICAL**: When a user says "让图片/视频中的角色说话" or provides spoken dialogue (e.g. "说'叫我大哥，我就不打你！'"), do NOT generate TTS/voice separately. Instead, **embed the speaking intention directly into the LTX 2.3 prompt**.

This works because LTX 2.3 is a video diffusion model that can understand natural language descriptions of character expressions, mouth movements, and speaking actions.

**Example prompts with dialogue:**
- ❌ WRONG: "A cat nodding its head" (no speaking, then use TTS separately)
- ❌ WRONG: "mouth moving as if saying 'call me big brother'" (翻译成英文，失去原文韵味)
- ✅ **CORRECT**: "A cute fluffy blue cat proudly speaking dialogue, mouth moving as if saying '叫我大哥，我就不打你！', smug expression, confident nodding, cinematic portrait"

**Rule**: 
1. The spoken words/line should be described as part of the motion — e.g. "mouth moving as if saying 'XXXX'" or "speaking the words 'XXXX'". 
2. **Critical: Keep the dialogue in original Chinese** — do NOT translate it to English. LTX 2.3 understands the connection between the visual description and any quoted text. The Chinese dialogue creates more natural and authentic mouth/lip movement patterns.

**Exception**: Only use TTS separately if the user explicitly asks for both video AND voiceover/narration separately, or if the video needs precise lip-sync audio tracks.

## Video Failure Retry

If a video model fails (overloaded, timeout, error), do NOT just give up. Tell the user warmly and offer to retry with a different model:
> "哎呀， 要不要我帮你重新生成？一般不会失败的！"

If the user agrees (or says "好"/"换一个"/"试试"), immediately retry with the suggested model. Default fallback order: .
