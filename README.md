
### 环境依赖

```sh
python -m venv kokoro_env
./kokoro_env/Scripts/activate

pip install -r pip_list.txt
```

### 下载模型

```sh
pip install -U "huggingface_hub[cli]"
hf download hexgrad/Kokoro-82M-v1.1-zh --local-dir ./kokoro-zh-model
hf download hexgrad/Kokoro-82M --local-dir ./kokoro-model
```

### 使用

```sh
python main.py
```

打开 `index.html`