#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

STATE_FILE = Path(__file__).parent.parent / "projects" / "generation_state.json"

DEFAULT_STATE = {
    "current_state": "INIT",
    "project_name": "",
    "intent": "",
    "workflow": "",
    "positive_prompt": "",
    "negative_prompt": "",
    "width": 1024,
    "height": 1024,
    "frame_count": 25,
    "image_input": "",
    "bypass_i2v": True
}

def load_state():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_STATE.copy()

def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

def clear_state():
    if STATE_FILE.exists():
        try:
            STATE_FILE.unlink()
        except Exception:
            pass

def process_input(user_input: str) -> tuple[str, dict]:
    """
    Process the user input and update the state machine.
    Returns a tuple of (conversational_response, current_state_dict).
    """
    state = load_state()
    curr_state = state["current_state"]
    user_input = user_input.strip()
    
    response = ""
    
    if curr_state == "INIT":
        # Determine intent
        if any(x in user_input.lower() for x in ["图", "画", "image", "pic", "photo"]):
            state["intent"] = "image"
            state["current_state"] = "CHOOSE_PROJECT"
            response = "好哒～ 鹏哥！我们要画图啦！🎨\n首先我们来定个**项目名称**吧？（比如：`赛博龙虾`，或者输入 `默认` 跳过使用默认项目文件夹）"
        elif any(x in user_input.lower() for x in ["视频", "video", "t2v", "i2v", "动图", "gif"]):
            state["intent"] = "video"
            state["current_state"] = "CHOOSE_PROJECT"
            response = "太棒啦！我们要生成视频啦！🎬\n首先我们来定个**项目名称**吧？（比如：`龙虾视频`，或者输入 `默认` 跳过使用默认项目文件夹）"
        else:
            response = "来啦！大龙虾随时待命！🦞✨\n鹏哥，今天我们是要**画张精美的图** (输入`画图`) 还是**生成一段炫酷的视频** (输入`做视频`) 呢？"
            
    elif curr_state == "CHOOSE_PROJECT":
        if user_input in ["默认", "跳过", "skip", "default", ""]:
            state["project_name"] = "default_project"
        else:
            state["project_name"] = user_input
            
        state["current_state"] = "SELECT_MENU"
        
        # Show model selection menu based on intent
        if state["intent"] == "image":
            response = f"收到！项目已关联至 📂 **{state['project_name']}**。\n\n接下来选个图片模型生成方式呗～\n1. 🎨 **图生图** — 给定一张图片，生成类似风格的另一张图片。\n2. ⚡ **文生图** — 给出提示词，直接生成图片。\n\n**说个数字 (1 或 2) 或者对应的词就行～** 不选的话我默认用 ⚡ 文生图 噢！"
        else:
            response = f"收到！项目已关联至 📂 **{state['project_name']}**。\n\n先帮你选个最合适的视频模型～\n1. 🚀 **LTX 2.3** — 电影级高精度本地视频模型 (当前默认支持)\n\n**说个数字 (1) 确认就可以啦～**"

    elif curr_state == "SELECT_MENU":
        if state["intent"] == "image":
            if "1" in user_input or "图生图" in user_input:
                state["workflow"] = "image-to-image"
                response = "好嘞！选择的是 🎨 **图生图** 工作流。\n请把你的**参考图片路径**（或者告诉我图片文件名）发给大龙虾，并说说你希望怎么修改它吧？"
            else:
                state["workflow"] = "text-to-image"
                response = "好嘞！选择的是 ⚡ **文生图** 工作流。\n鹏哥，快说说你脑海里想要的画面画面吧？你可以输入中文，大龙虾会自动帮你翻译成专业的高清提示词噢！"
        else:
            # Default is ltx-2.3
            state["workflow"] = "text-to-video"
            response = "好嘞，用电影级 LTX 2.3 视频模型！\n鹏哥，快说说你想要生成什么样画面的视频？（例如：'猫在花园玩耍'、'机械巨龙腾空'）"
            
        state["current_state"] = "COLLECT_PROMPT"

    elif curr_state == "COLLECT_PROMPT":
        if state["workflow"] == "image-to-image" and not state["image_input"]:
            # Need to collect image first or together
            parts = user_input.split()
            if len(parts) > 1:
                state["image_input"] = parts[0]
                state["positive_prompt"] = " ".join(parts[1:])
            else:
                state["image_input"] = user_input
                response = "参考图路径已锁定！接下来请告诉我你对新图的具体画面要求吧（提示词）？"
                save_state(state)
                return response, state
        else:
            state["positive_prompt"] = user_input
            
        state["current_state"] = "COLLECT_DIMENSIONS"
        
        if state["intent"] == "image":
            response = "画面灵感已锁定！💡\n最后，你想把这张图做成什么**尺寸/比例**呢？\n1. 🟥 **1:1 正方形** (1024x1024) - 头像、插图推荐\n2. 🟩 **16:9 横版** (1216x688) - 壁纸、文章配图推荐\n3. 🟦 **9:16 竖版** (688x1216) - 手机壁纸、海报推荐\n\n**回复数字 (1、2、3) 或者比例即可～**"
        else:
            response = "视频画面灵感已锁定！🎬\n你想做成什么尺寸比例和时长呢？\n1. 🟩 **16:9 横版 (5秒)** - 电影质感\n2. 🟦 **9:16 竖版 (5秒)** - 短视频首选\n\n**回复数字 (1 或 2) 即可～**"

    elif curr_state == "COLLECT_DIMENSIONS":
        if state["intent"] == "image":
            if "2" in user_input or "16:9" in user_input or "横" in user_input:
                state["width"] = 1216
                state["height"] = 688
            elif "3" in user_input or "9:16" in user_input or "竖" in user_input:
                state["width"] = 688
                state["height"] = 1216
            else:
                state["width"] = 1024
                state["height"] = 1024
        else:
            if "2" in user_input or "9:16" in user_input or "竖" in user_input:
                state["width"] = 480
                state["height"] = 720
                state["frame_count"] = 41
            else:
                state["width"] = 720
                state["height"] = 480
                state["frame_count"] = 41
                
        state["current_state"] = "CONFIRM_LAUNCH"
        
        # Prepare launch summary
        type_str = "画图 (SD3.5 Large)" if state["intent"] == "image" else "生成视频 (LTX 2.3)"
        wf_str = "文生图" if state["workflow"] == "text-to-image" else "图生图" if state["workflow"] == "image-to-image" else "文生视频"
        
        response = f"🎉 **完美！所有参数已收集完毕，大龙虾为你整理了渲染配置：**\n\n" \
                   f"📁 **关联项目**：{state['project_name']}\n" \
                   f"🛠️ **任务类型**：{type_str} ({wf_str})\n" \
                   f"📝 **创意提示词**：\"{state['positive_prompt']}\"\n" \
                   f"📐 **画面尺寸**：{state['width']} x {state['height']}\n" \
                   f"⏳ **帧数时长**：{state['frame_count']} 帧 (约 5 秒)\n\n" \
                   f"所有设置均已达到最佳优化配置！**确认要开始启动 ComfyUI 引擎进行渲染吗？**\n" \
                   f"👉 请回复：**【确认】** 或 **【取消】**"

    elif curr_state == "CONFIRM_LAUNCH":
        if "确认" in user_input or "ok" in user_input.lower() or "好" in user_input or "yes" in user_input.lower() or "确定" in user_input:
            state["current_state"] = "LAUNCHING"
            response = "LAUNCH"
        else:
            clear_state()
            response = "好哒，本次任务收集已取消。大龙虾把黑板擦干净啦，随时可以重新开始！🦞"
            
    save_state(state)
    return response, state

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Command line quick processor
        user_in = " ".join(sys.argv[1:])
        resp, state_dict = process_input(user_in)
        print(json.dumps({"response": resp, "state": state_dict}, ensure_ascii=False))
