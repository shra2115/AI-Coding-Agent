from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from orchestrator import Orchestrator
from llm_backend import MockLLMBackend
from tools import Workspace

app = FastAPI(title="AI Coding Agent")

# Allow frontend to call backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static assets (style.css, script.js)
app.mount("/static", StaticFiles(directory="frontend"), name="static")


@app.get("/")
def home():
    return FileResponse("frontend/index.html")


class TaskRequest(BaseModel):
    task: str
    max_iterations: int = 5


@app.post("/run")
def run_task(req: TaskRequest):
    # MockLLMBackend is deterministic and offline (no API key needed) and
    # recognizes a handful of demo task patterns -- see llm_backend.py.
    # Swap this for RealLLMBackend() once it's implemented against a real
    # model provider to support open-ended tasks.
    backend = MockLLMBackend()

    orch = Orchestrator(
        backend=backend,
        workspace_root="workspace/run",
        max_iterations=req.max_iterations,
    )

    result = orch.run(req.task)

    # Only return the final solution code -- no filenames, no metadata.
    ws = Workspace("workspace/run")
    try:
        answer = ws.read_file("solution.py")
    except Exception:
        answer = "No solution generated."

    return {
        "success": result.success,
        "answer": answer,
    }