# AI 私厨助手

一个基于 `FastAPI + Jinja2 + LangChain` 的多模态 AI 私厨助手。用户上传食材图片后，系统调用 OpenAI-compatible 视觉模型识别食材和分量，生成菜谱卡片，并在用户选择菜品后输出详细做法。

## 快速开始

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

打开 `http://127.0.0.1:8000`。

## 配置国内兼容模型

在 `.env` 中填写兼容 OpenAI Chat Completions 的服务：

```env
AI_BASE_URL=https://your-provider.example.com/v1
AI_API_KEY=your-key
AI_MODEL=your-vision-model
```

如果只是演示界面和流程，可以设置：

```env
DEMO_MODE=true
```

## 生成真实菜品图

默认关闭菜品图生成，以保证识别和推荐速度。需要时可以用同一个阿里云百炼 API Key 调用通义万相生成菜品图，并保存到 `static/generated/`：

```env
IMAGE_GENERATION_ENABLED=false
IMAGE_MODEL=wan2.7-image
IMAGE_SIZE=1K
```

如果图片生成接口不可用，会自动回退到本地占位图。

## 功能

- 对话式上传食材图片和口味偏好
- 识别食材名称、估算分量、置信度和备注
- 生成 3-6 道菜谱，每道包含图片、营养价值、难易程度和预计时间
- 点击菜谱后继续生成详细做法
- 对模型返回的非 JSON 内容进行一次修复解析
