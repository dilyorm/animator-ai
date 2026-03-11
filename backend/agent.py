import google.generativeai as genai
import json
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    # try looking in parent dir if run from backend/
    load_dotenv("../.env")
    api_key = os.getenv("GEMINI_API_KEY")

if api_key:
    genai.configure(api_key=api_key)

SYSTEM_PROMPT = """
You are a Motion Design Architect. Do not write code.
Output a JSON object that strictly adheres to this schema:
{
  "fps": 30,
  "scenes": [
    {
      "type": "TitleCard",
      "duration": <int (30 frames = 1 sec)>,
      "props": { "title": <str>, "subtitle": <str>, "color": <hex> }
    },
    # More types can be added later
  ]
}
If the user mentions an uploaded image, use the URL provided in the context.
Ensure "color" is a valid hex code like "#FF5733".
"""

async def generate_script(user_prompt: str):
    print(f"Generating script for: {user_prompt}")
    model = genai.GenerativeModel("gemini-2.0-flash")
    
    try:
        response = await model.generate_content_async(
            f"{SYSTEM_PROMPT}\nUSER REQUEST: {user_prompt}",
            generation_config={"response_mime_type": "application/json"}
        )
        
        text = response.text.strip()
        # Clean up if markdown is present (though response_mime_type helps)
        if text.startswith("```json"):
            text = text[7:-3]
        elif text.startswith("```"):
            text = text[3:-3]
            
        data = json.loads(text)
        # Ensure FPS is set
        if "fps" not in data:
            data["fps"] = 30
            
        return data
    except Exception as e:
        print(f"Gemini Error: {e}")
        # Fallback simple scene
        return {
            "fps": 30,
            "scenes": [
                {
                    "type": "TitleCard",
                    "duration": 90,
                    "props": {
                        "title": "Error generating script",
                        "subtitle": str(e),
                        "color": "#FF0000"
                    }
                }
            ]
        }
