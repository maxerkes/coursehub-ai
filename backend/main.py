from fastapi import FastAPI, HTTPException
from openai import OpenAIError
from pydantic import BaseModel

from . import llm
from .chat import router
from .lab import router as lab
from .portal import router as portal
from .config import LLM_MODEL

app = FastAPI(title="CourseHub AI")
app.include_router(router)
app.include_router(lab)
app.include_router(portal)


class Health(BaseModel):
    status: str = "ok"


class ModelHealth(Health):
    model: str


@app.get("/api/health")
def health() -> Health:
    return Health()


@app.get("/api/health/llm")
def llm_health() -> ModelHealth:
    try:
        available = llm.model_available()
    except OpenAIError:
        raise HTTPException(503, "LLM server unavailable") from None
    if not available:
        raise HTTPException(503, "Configured model unavailable")
    return ModelHealth(model=LLM_MODEL)
