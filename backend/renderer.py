import subprocess
import json
import os
import sys
import asyncio

async def render_video(script_data):
    # 1. Save the Gemini JSON to a file (absolute path)
    # Use a temp file name that is constant for overwrite, or unique per job if needed. 
    # For simplicity, overwrite temp_props.json.
    input_props_path = os.path.abspath("temp_props.json")
    
    # Ensure script_data fits VideoSchema structure if not already valid
    if "scenes" not in script_data:
        print("Invalid script data structure")
        return # Skip

    with open(input_props_path, "w") as f:
        json.dump(script_data, f)
    
    # 2. Construct command
    # On Windows, use npx and escape paths correctly if needed, but abspath usually works
    # Using list allows subprocess to escape arguments
    
    # We render to "out.mp4" inside remotion-app
    output_video_path = "out.mp4"
    
    cmd = [
        "npx", "remotion", "render",
        "AgenticVideo", # The ID we set in Root.tsx
        output_video_path,
        f"--props={input_props_path}",
        "--concurrency=1", 
        "--overwrite"
    ]

    # Convert cmd list to string for shell=True on Windows
    if sys.platform == "win32":
        cmd_str = subprocess.list2cmdline(cmd)
    else:
        cmd_str = cmd # Or join if needed
    
    print(f"Starting Render: {cmd_str}")
    
    # 3. Run safely
    try:
        # Run inside the remotion-app folder
        cwd = os.path.abspath("remotion-app")
        
        # Use asyncio create_subprocess for non-blocking if needed, but valid plan says run_in_executor/background task
        # Since this runs in a BackgroundTask from FastAPI, synchronous run is okay if it doesn't block main loop too hard
        # But wait, BackgroundTasks run in thread pool by default? No, starlette BackgroundTasks run in event loop if async func?
        # Actually standard practice for CPU bound task is run_in_executor.
        # But for subprocess, use asyncio.create_subprocess_shell
        
        if sys.platform == "win32":
             process = await asyncio.create_subprocess_shell(
                cmd_str,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd
            )
        else:
             process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd
            )
            
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            error_msg = stderr.decode()
            print(f"Render Failed: {error_msg}")
        else:
            print(f"Render Success! Saved to {os.path.join(cwd, output_video_path)}")
            
    except Exception as e:
        print(f"System Error: {e}")
