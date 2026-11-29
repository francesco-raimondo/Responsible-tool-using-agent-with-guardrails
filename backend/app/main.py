import os
from fastapi import APIRouter, FastAPI
from pydantic import BaseModel
from openai import OpenAI

app = FastAPI(title="API", docs_url="/api/docs", openapi_url="/api/openapi.json")

_client = OpenAI(
    base_url=os.environ["LLM_BASE_URL"],
    api_key=os.environ.get("LLM_API_KEY", "not-needed"),
)

class ChatReq(BaseModel):
    prompt: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/chat")
def chat(req: ChatReq):
    resp = _client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "user", "content": req.prompt}],
    )
    return {"reply": resp.choices[0].message.content}
 