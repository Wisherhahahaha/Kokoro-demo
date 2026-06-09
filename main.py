import os
import huggingface_hub

# 1. 彻底断开 Hugging Face 联网
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

# 2. 智能路由魔法：根据 repo_id 重定向到不同的本地文件夹
def offline_hf_hub_download(repo_id, filename, **kwargs):
    # 如果请求的是中文模型
    if repo_id == "hexgrad/Kokoro-82M-v1.1-zh":
        local_path = os.path.join("./kokoro-zh-model", filename)
    # 如果请求的是标准版(英文)模型
    else:
        local_path = os.path.join("./kokoro-model", filename)

    if not os.path.exists(local_path):
        print(f"⚠️ 警告: 找不到本地文件 {local_path} (来源请求: {repo_id})")
    
    return local_path

# 强行覆盖原本的下载函数
huggingface_hub.hf_hub_download = offline_hf_hub_download

# 3. ⚠️ 必须在替换之后，再导入 Kokoro 及其他库！
import asyncio
import io
import re
import soundfile as sf
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from kokoro import KPipeline

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. 初始化 Pipeline，加载双语模型
try:
    pipelines = {
        # 英文模型 (美音 a, 英音 b)
        "a": KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M"),
        "b": KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M"),
        # 中文模型
        "z": KPipeline(lang_code="z", repo_id="hexgrad/Kokoro-82M-v1.1-zh")
    }
except Exception as e:
    print(f"\n❌ 模型加载失败！报错信息: {e}")
    raise e

# ========= 文本智能分段 =========
def smart_split(text, max_len=150):
    text = text.strip()
    if not text:
        return []

    sentences = re.split(r"(?<=[.!?。！？\n])", text)
    chunks, current = [], ""

    for s in sentences:
        s = s.strip()
        if not s:
            continue
        if len(current) + len(s) < max_len:
            current += " " + s if current else s
        else:
            if current:
                chunks.append(current.strip())
            current = s

    if current:
        chunks.append(current.strip())

    return chunks

# ========= WebSocket 实时流 =========
@app.websocket("/ws/tts")
async def websocket_tts(ws: WebSocket):
    await ws.accept()

    try:
        data = await ws.receive_json()

        text = data.get("text", "")
        voice = data.get("voice", "af_heart") # 默认值，前端会根据语言传过来
        lang = data.get("lang", "a")
        speed = float(data.get("speed", 1.0))

        if not text:
            await ws.send_text("DONE")
            return

        # 获取对应的 pipeline
        pipeline = pipelines.get(lang, pipelines["a"])
        chunks = smart_split(text)

        for chunk in chunks:
            generator = pipeline(chunk, voice=voice, speed=speed, split_pattern=r"\n+")

            for _, _, audio in generator:
                if audio is None or len(audio) == 0:
                    continue

                buf = io.BytesIO()
                sf.write(buf, audio, 24000, format="WAV")
                buf.seek(0)

                await ws.send_bytes(buf.read())
                await asyncio.sleep(0.01)

        await ws.send_text("DONE")

    except WebSocketDisconnect:
        print("Client disconnected.")
    except Exception as e:
        print(f"Error during TTS generation: {e}")
        try:
            await ws.close()
        except:
            pass

def generate_audio_bytes(text, voice, lang, speed):
    pipeline = pipelines.get(lang, pipelines["a"])
    chunks = smart_split(text)

    full_audio = []

    for chunk in chunks:
        generator = pipeline(chunk, voice=voice, speed=speed)

        for _, _, audio in generator:
            if audio is not None and len(audio) > 0:
                full_audio.append(audio)

    if not full_audio:
        return None

    import numpy as np
    merged = np.concatenate(full_audio)

    buf = io.BytesIO()
    sf.write(buf, merged, 24000, format="WAV")
    buf.seek(0)

    return buf

from fastapi.responses import StreamingResponse

@app.post("/tts/download")
async def tts_download(data: dict):
    text = data.get("text", "")
    voice = data.get("voice", "af_heart")
    lang = data.get("lang", "a")
    speed = float(data.get("speed", 1.0))

    buf = generate_audio_bytes(text, voice, lang, speed)

    return StreamingResponse(
        buf,
        media_type="audio/wav",
        headers={"Content-Disposition": "attachment; filename=tts.wav"}
    )

from zipfile import ZipFile

@app.post("/tts/batch")
async def tts_batch(data: dict):
    texts = data.get("texts", [])
    voice = data.get("voice", "af_heart")
    lang = data.get("lang", "a")
    speed = float(data.get("speed", 1.0))

    zip_buffer = io.BytesIO()

    with ZipFile(zip_buffer, "w") as zipf:
        for i, text in enumerate(texts):
            buf = generate_audio_bytes(text, voice, lang, speed)
            if buf:
                zipf.writestr(f"audio_{i+1}.wav", buf.read())

    zip_buffer.seek(0)

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=tts_batch.zip"}
    )

from fastapi import UploadFile, File

@app.post("/tts/upload")
async def tts_upload(file: UploadFile = File(...)):
    content = await file.read()
    text = content.decode("utf-8")

    texts = [line.strip() for line in text.split("\n") if line.strip()]

    return {"texts": texts}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)