import os
import json
import logging
from typing import List, Optional
from pathlib import Path

# Load .env from project root *before* importing google.genai so GEMINI_API_KEY is visible
# (this ensures the key is read even if main.py didn't call load_dotenv())
try:
    from dotenv import load_dotenv
    # assume .env is at project root (one level up from this crew/ folder)
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=str(env_path))
    else:
        # fallback: attempt to load default .env in CWD
        load_dotenv()
except Exception:
    # dotenv not present — proceed (but genai will need env var set externally)
    pass

# Google GenAI SDK (import after .env load)
try:
    # official import pattern from Google docs
    from google import genai
except Exception:
    genai = None

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)

# config from env
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
# genai client will pick API key from GEMINI_API_KEY env var automatically, or you can pass explicitly.
# ensure main.py loads .env (you already did load_dotenv())

def _local_stub(ingredients: List[str], constraints: Optional[str] = None):
    title = " & ".join([i.capitalize() for i in ingredients[:2]]) if ingredients else "Stub Recipe"
    return {
        "ingredients": ingredients,
        "title": title,
        "style": "Dev Stub",
        "roles": ", ".join([f"{i}=main" for i in ingredients]) if ingredients else "",
        "description": "Local fallback stub (Gemini unavailable).",
        "steps": "1. Prep ingredients.\n2. Cook simply.\n3. Serve hot."
    }

def _call_gemini(prompt: str, temperature: float = 0.7, max_output_tokens: int = 512) -> str:
    """
    Call Google Gemini via the GenAI SDK. Returns text on success, raises exception on failure.
    This diagnostic version logs environment + raw response and re-raises exceptions so we can see root cause.
    """
    # Diagnostic: ensure import present
    if genai is None:
        logger.error("google-genai import missing: 'genai' is None. Please install 'google-genai' in the runtime env.")
        raise RuntimeError("google-genai package not installed")

    # Diagnostic: log env visibility
    logger.debug("GEMINI_API_KEY present: %s", bool(os.getenv("GEMINI_API_KEY")))
    logger.debug("GEMINI_MODEL: %s", os.getenv("GEMINI_MODEL", GEMINI_MODEL))

    client = genai.Client()
    try:
        resp = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", GEMINI_MODEL),
            contents=prompt,
        )
        # log raw response representation for debugging
        try:
            logger.debug("Raw gemini response repr: %r", resp)
        except Exception:
            # in case repr() fails for some SDK object
            logger.debug("Raw gemini response (repr failed)")

        # Preferred path: resp.text
        if hasattr(resp, "text") and resp.text:
            text = resp.text
        else:
            # older/alternate SDK response shapes
            try:
                text = resp.output[0].content[0].text
            except Exception as e:
                logger.exception("Unexpected response shape from Gemini SDK: %s", e)
                # fallback to stringified response so we can inspect
                text = str(resp)

        logger.debug("Gemini returned text length=%s", len(text) if text else 0)
        return text

    except Exception as e:
        # Log and re-raise so caller logs show the full stacktrace and the real error
        logger.exception("Gemini API call raised exception: %s", e)
        raise

def run_recipe_crew(ingredients: List[str], constraints: Optional[str] = None):
    """
    Orchestrates 3 sequential Gemini calls:
      1) Normalize ingredients
      2) Propose recipe (JSON)
      3) Produce steps

    On any error, returns a safe local stub.
    """

    # safety: ensure a list
    if not ingredients:
        return _local_stub([], constraints)

    try:
        # ---------- 1) Normalize ingredients ----------
        prompt_norm = (
            "Normalize these ingredient strings for recipe creation.\n"
            "Rules:\n"
            "- Lowercase, remove quantities/units (e.g., '2 pcs', '200g').\n"
            "- Remove words like 'fresh', 'pcs', 'pieces'.\n"
            "- Convert obvious plurals to singulars (tomatoes -> tomato).\n"
            "- Return only a single comma-separated list of cleaned names (no commentary).\n\n"
            f"Ingredients: {', '.join(ingredients)}"
        )
        norm_out = _call_gemini(prompt_norm, temperature=0.0, max_output_tokens=120)
        # attempt to parse normalized list
        normalized = []
        if norm_out:
            # extract first line or text and split by commas
            text = norm_out.strip().splitlines()[0]
            normalized = [s.strip() for s in text.split(",") if s.strip()]
        if not normalized:
            normalized = [i.strip().lower() for i in ingredients][:3]

        # ---------- 2) Recipe proposal (JSON) ----------
        prompt_recipe = (
            "You are a creative chef. Given up to three normalized ingredients, produce a JSON object with keys:\n"
            "title (short, max 6 words), style (cuisine/style), roles (assignment like 'ingredient=main,ingredient=flavor'), and description (one line).\n"
            "Constraints: if any, follow them.\n\n"
            f"Ingredients: {', '.join(normalized)}\n"
            f"Constraints: {constraints or 'none'}\n\n"
            "Return STRICT JSON only (no surrounding text)."
        )
        recipe_out = _call_gemini(prompt_recipe, temperature=0.8, max_output_tokens=200)

        # extract JSON substring
        recipe_obj = {"title": "Simple Recipe", "style": "Everyday", "roles": "", "description": ""}
        if recipe_out:
            try:
                first = recipe_out.index("{")
                last = recipe_out.rindex("}") + 1
                jtext = recipe_out[first:last]
                recipe_obj = json.loads(jtext)
            except Exception:
                # try to be forgiving: find lines and heuristics
                lines = [ln.strip() for ln in (recipe_out or "").splitlines() if ln.strip()]
                if lines:
                    recipe_obj["title"] = lines[0][:60]
                    recipe_obj["description"] = " ".join(lines[1:3])[:200]

        # ---------- 3) Steps generation ----------
        title = recipe_obj.get("title", "Simple Recipe")
        style = recipe_obj.get("style", "Everyday")
        roles = recipe_obj.get("roles", "")
        prompt_steps = (
            f'You are a helpful cooking instructor. Create 5-8 numbered steps for "{title}" (style: {style}) '
            f'using these ingredients: {", ".join(normalized)}. Roles: {roles}.\n'
            "- Keep steps short (1-2 sentences each).\n"
            "- Include estimated total time (prep + cook) in minutes.\n"
            "- Add 2 quick tips at the end.\n\nReturn plain text (no JSON)."
        )
        steps_out = _call_gemini(prompt_steps, temperature=0.8, max_output_tokens=400)
        steps_text = steps_out.strip() if steps_out else "1. Prep ingredients.\n2. Cook.\n3. Serve."

        return {
            "ingredients": normalized,
            "title": recipe_obj.get("title", "Simple Recipe"),
            "style": recipe_obj.get("style", "Everyday"),
            "roles": recipe_obj.get("roles", ""),
            "description": recipe_obj.get("description", ""),
            "steps": steps_text
        }

    except Exception as e:
        logger.exception("Gemini call failed, returning local stub: %s", e)
        return _local_stub(ingredients, constraints)
