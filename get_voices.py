import os
import json

def generate_voice_list(folder_path, lang_type="en"):
    voices = []
    
    if not os.path.exists(folder_path):
        print(f"❌ 路径不存在: {folder_path}")
        return voices

    for file in os.listdir(folder_path):
        if file.endswith(".pt"):
            name = os.path.splitext(file)[0]

            # 自动生成 label
            if lang_type == "zh":
                if name.startswith("zf"):
                    label = f"{name} (女声)"
                elif name.startswith("zm"):
                    label = f"{name} (男声)"
                else:
                    label = name
            else:
                label = name

            voices.append({
                "val": name,
                "label": label
            })

    # 排序（更整齐）
    voices.sort(key=lambda x: x["val"])
    return voices


# === 路径（按你实际情况修改）===
english_path = r"kokoro-model\voices"
chinese_path = r"kokoro-zh-model\voices"

voiceData = {
    "english": generate_voice_list(english_path, "en"),
    "chinese": generate_voice_list(chinese_path, "zh")
}

# === 输出为 JS 格式 ===
js_output = "const voiceData = " + json.dumps(voiceData, indent=4, ensure_ascii=False) + ";"

print(js_output)

# 可选：写入文件
with open("voiceData.js", "w", encoding="utf-8") as f:
    f.write(js_output)

print("\n✅ 已生成 voiceData.js")