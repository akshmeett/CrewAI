from dotenv import load_dotenv
load_dotenv()   # loads .env before CrewAI imports

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from typing import List, Optional
import pathlib
import os

from crew.recipe_crew import run_recipe_crew

HERE = pathlib.Path(__file__).parent

app = FastAPI(title="Agentic 3-Ingredient Recipe (CrewAI)")

# static folder (favicon, apple-touch-icon)
static_dir = HERE / "static"
if not static_dir.exists():
    static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

@app.get("/favicon.ico")
async def favicon():
    return FileResponse(HERE / "static" / "favicon.ico")

@app.get("/apple-touch-icon.png")
async def apple_touch_icon():
    return FileResponse(HERE / "static" / "apple-touch-icon.png")


# -----------------------------
# MODELS
# -----------------------------
class RecipeRequest(BaseModel):
    ingredients: List[str]
    constraints: Optional[str] = None

class RecipeResponse(BaseModel):
    title: str
    style: str
    roles: str
    description: str
    steps: str


# -----------------------------
# API ENDPOINT
# -----------------------------
@app.post("/generate", response_model=RecipeResponse)
async def generate_recipe(req: RecipeRequest):
    if not req.ingredients:
        raise HTTPException(status_code=400, detail="Provide at least 1 ingredient.")

    result = run_recipe_crew(req.ingredients[:3], constraints=req.constraints)

    return RecipeResponse(
        title=result.get("title", "Simple Recipe"),
        style=result.get("style", "Everyday"),
        roles=result.get("roles", ""),
        description=result.get("description", ""),
        steps=result.get("steps", "")
    )


# -----------------------------
# HTML UI
# -----------------------------
@app.get("/", response_class=HTMLResponse)
async def index():
    html = """<!doctype html>
<html>
  <head>
    <meta charset="utf-8"/>
    <title>CrewAI 3-Ingredient Recipe</title>
    <link rel="icon" href="/favicon.ico" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
    <style>
      body { font-family: Arial, Helvetica, sans-serif; max-width: 760px; margin: 36px auto; padding: 0 16px; color: #111; }
      input[type=text] { width: 100%; padding: 8px; margin: 6px 0; border: 1px solid #ccc; border-radius: 4px; }
      button { padding: 10px 14px; border: none; border-radius: 6px; background: #0b74de; color: white; cursor: pointer; }
      pre { white-space: pre-wrap; background: #fafafa; border: 1px solid #eee; padding: 12px; border-radius: 6px; }
      label { display: block; margin-top: 8px; }
    </style>
  </head>
  <body>
    <h1>CrewAI — 3-Ingredient Recipe</h1>
    <p>Enter up to 3 ingredients and optionally add constraints (e.g., "vegan", "gluten-free").</p>
    
    <form id="f">
      <label>Ingredient 1: <input type="text" name="i1" placeholder="e.g., paneer" /></label>
      <label>Ingredient 2: <input type="text" name="i2" placeholder="e.g., spinach" /></label>
      <label>Ingredient 3: <input type="text" name="i3" placeholder="e.g., garlic" /></label>
      <label>Constraints (optional): <input type="text" name="cons" placeholder="e.g., Indian, vegetarian" /></label>

      <div style="margin-top:12px">
        <button id="go" type="submit">Generate Recipe</button>
      </div>
    </form>

    <h3>Output</h3>
    <pre id="out">No recipe generated yet.</pre>

    <script>
      const f = document.getElementById('f');
      const out = document.getElementById('out');

      f.addEventListener('submit', async (e) => {
        e.preventDefault();

        const form = new FormData(f);
        const ingredients = [form.get('i1'), form.get('i2'), form.get('i3')].filter(Boolean);
        const cons = form.get('cons') || '';

        if (ingredients.length === 0) {
          out.textContent = 'Please provide at least one ingredient.';
          return;
        }

        out.textContent = 'Thinking with CrewAI...';

        try {
          const res = await fetch('/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ingredients, constraints: cons })
          });

          const text = await res.text();
          let data = null;

          try {
            data = JSON.parse(text);
          } catch {
            out.textContent = `Server returned non-JSON (status ${res.status}):\\n\\n${text}`;
            return;
          }

          if (!res.ok) {
            out.textContent = "Error: " + (data.detail || JSON.stringify(data));
            return;
          }

          out.textContent =
            "Title: " + data.title + "\\n" +
            "Style: " + data.style + "\\n" +
            "Roles: " + data.roles + "\\n" +
            "Description: " + data.description + "\\n\\n" +
            "Steps:\\n" + data.steps;

        } catch (err) {
          out.textContent = 'Request failed: ' + err;
        }
      });
    </script>
  </body>
</html>"""
    return HTMLResponse(content=html)
