#!/usr/bin/env python3
import argparse
import re
import sys
import os

def main():
    parser = argparse.ArgumentParser(description="JSON template parser")
    parser.add_argument("-i", required=True, help="Input template file .json.temp")
    parser.add_argument("-o", required=True, help="Output file .json")
    parser.add_argument("-p", action="append", help="Parameter: -p key=value")

    args = parser.parse_args()

    # 读取模板
    with open(args.i, "r", encoding="utf-8") as f:
        content = f.read()

    # 提取模板里所有需要的变量 {{var}}
    required_vars = set(re.findall(r"{{([a-zA-Z0-9_]+)}}", content))

    # 解析用户传入的变量
    user_vars = {}
    if args.p:
        for p in args.p:
            if "=" in p:
                key, val = p.split("=", 1)
                user_vars[key] = val

    # 检查缺少的变量
    missing_vars = [v for v in required_vars if v not in user_vars]

    if missing_vars:
        print("ERROR: Missing required variables:")
        for v in missing_vars:
            print(f"  - {v}")
        sys.exit(1)

    # 全部存在 → 替换
    for key, val in user_vars.items():
        content = content.replace(f"{{{{{key}}}}}", val)

    # 确保输出目录存在
    output_dir = os.path.dirname(args.o)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # 写入文件
    with open(args.o, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"✅ Success: {args.o}")

if __name__ == "__main__":
    main()