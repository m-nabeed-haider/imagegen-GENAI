# Image Generation Service

A lightweight FastAPI wrapper around the HuggingFace Inference API (free tier)
for generating images from text prompts. Built to plug into a LangGraph/LangChain
multi-agent RAG system.

---

## Repo Structure

```
image-gen-service/
├── main.py            ← FastAPI app (deploy this on Render)
├── image_gen_tool.py  ← LangChain tool (copy into your main project)
├── requirements.txt
├── Dockerfile
└── .env.example
```

---

## 1. Local Development Setup

```bash
# Clone / create your repo and cd into it
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env and add your HF_API_TOKEN

# Run locally
uvicorn main:app --reload --port 8000
```

Visit http://localhost:8000/docs for the interactive Swagger UI.

---

## 2. Get Your HuggingFace Token

1. Go to https://huggingface.co/settings/tokens
2. Click **New token**
3. Name it anything (e.g. `image-gen-service`)
4. Role: **Read**
5. Copy the token → paste into .env as `HF_API_TOKEN`

---

## 3. Deploy on Render

### Step 1 — Push to GitHub
```bash
git init
git add .
git commit -m "initial commit"
git remote add origin https://github.com/YOUR_USERNAME/image-gen-service.git
git push -u origin main
```

### Step 2 — Create Render Web Service
1. Go to https://render.com → New → Web Service
2. Connect your GitHub repo
3. Settings:
   - **Runtime**: Docker
   - **Branch**: main
   - **Health Check Path**: /health

### Step 3 — Set Environment Variables on Render
In your Render service dashboard → Environment → Add:
```
HF_API_TOKEN        = hf_your_token_here
MODEL_ID            = stabilityai/stable-diffusion-xl-base-1.0
MAX_RETRIES         = 5
RETRY_DELAY_SECONDS = 10
```

### Step 4 — Deploy
Click **Deploy**. Render will build the Docker image and start the service.
Your URL will be: `https://your-service-name.onrender.com`

### Step 5 — Keep Render Warm (Free Tier)
The free tier spins down after 15 min of inactivity.
Set up a free UptimeRobot monitor:
1. Go to https://uptimerobot.com → Add Monitor
2. Type: HTTP(s)
3. URL: `https://your-service-name.onrender.com/health`
4. Interval: 14 minutes

---

## 4. Integrate into Your Main Project

Copy `image_gen_tool.py` into your main project. Then:

```python
# In your LangGraph agent setup
from image_gen_tool import ImageGenerationTool

tools = [
    ImageGenerationTool(),
    # ... your other tools
]
```

Set in your main project's environment:
```
IMAGE_SERVICE_URL=https://your-service-name.onrender.com
IMAGE_SERVICE_TIMEOUT=120
```

---

## 5. API Reference

### POST /generate
```json
Request:
{
  "prompt": "a red fox in a snowy forest",
  "negative_prompt": "optional — what to avoid",
  "width": 1024,
  "height": 1024,
  "num_inference_steps": 30
}

Response:
{
  "status": "success",
  "image_base64": "iVBORw0KGgo...",
  "prompt_used": "a red fox in a snowy forest, highly detailed...",
  "model_used": "stabilityai/stable-diffusion-xl-base-1.0"
}
```

### GET /health
```json
{ "status": "ok", "model": "stabilityai/stable-diffusion-xl-base-1.0" }
```

---

## 6. Switching Models

Change the `MODEL_ID` environment variable on Render — no code changes needed.

| Model | Quality | Speed | Output Size |
|-------|---------|-------|-------------|
| `stabilityai/stable-diffusion-xl-base-1.0` | ⭐⭐⭐⭐⭐ | Slower | 1024×1024 |
| `runwayml/stable-diffusion-v1-5`           | ⭐⭐⭐   | Faster | 512×512   |

---

## 7. Render + HF Cold Start — Expected Wait Times

| Scenario | Expected Wait |
|----------|---------------|
| Both Render and HF warm | 5–15 seconds |
| Render warm, HF cold | 30–70 seconds |
| Both cold | 60–120 seconds |
| After UptimeRobot keeps Render warm | 10–70 seconds |
