import sys
import os
# Ensure we can import properly if run as python -m backend.main or python backend/main.py
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
if root_dir not in sys.path:
    sys.path.append(root_dir)

from fastapi import FastAPI, UploadFile, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import shutil
import uuid
from backend.agent import generate_script
from backend.renderer import render_video

from fastapi.responses import FileResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Upload directory
OS_UPLOAD_PATH = os.path.join(current_dir, "static", "uploads")
os.makedirs(OS_UPLOAD_PATH, exist_ok=True)

# Mount static files so Remotion can access them via http://localhost:8000/static/...
app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")), name="static")

@app.get("/")
async def read_index():
    return FileResponse(os.path.join(current_dir, "static", "index.html"))

@app.get("/output.mp4")
async def get_output_video():
    video_path = os.path.join(root_dir, "remotion-app", "out.mp4")
    if os.path.exists(video_path):
        return FileResponse(video_path)
    return {"error": "Video not ready yet"}


@app.post("/upload")
async def upload_image(file: UploadFile):
    clean_filename = "".join(c for c in file.filename if c.isalnum() or c in "._-")
    filename = f"{uuid.uuid4().hex[:8]}_{clean_filename}"
    file_location = os.path.join(OS_UPLOAD_PATH, filename)
    
    try:
        with open(file_location, "wb+") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        url = f"http://127.0.0.1:8000/static/uploads/{filename}"
        return {"filename": filename, "url": url}
    except Exception as e:
        return {"error": str(e)}

@app.post("/generate")
async def generate(prompt: str, background_tasks: BackgroundTasks):
    print(f"Received generation request: {prompt}")
    
    # 1. Ask Gemini for the JSON Plan
    script_data = await generate_script(prompt)
    
    print(f"Generated script: {script_data}")
    
    # 2. Add to Render Queue (Non-blocking)
    background_tasks.add_task(render_video, script_data)
    
    return {"status": "queued", "data": script_data}
