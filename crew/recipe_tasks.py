from crewai import Task
from typing import List, Optional

def ingredient_task(agent, ingredients: List[str]) -> Task:
    prompt = (
        "Normalize the following ingredient names for recipe creation.\n"
        "Rules:\n"
        "- Lowercase.\n"
        "- Remove quantities and units.\n"
        "- Remove words like 'fresh', 'pcs', 'pieces'.\n"
        "- Convert plurals to singular when obvious.\n"
        "- Respond with only a comma-separated list, no explanations.\n\n"
        f"Ingredients: {', '.join(ingredients)}"
    )
    return Task(
        description=prompt,
        agent=agent,
        expected_output="A single line with clean ingredient names, comma-separated, e.g.: tomato, onion, garlic"
    )

def recipe_task(agent, constraints: Optional[str] = None) -> Task:
    prompt = (
        "You will receive normalized ingredients from a previous step.\n"
        "Using ONLY those ingredients, propose a recipe:\n"
        "1) title (max 5 words)\n"
        "2) style/cuisine (e.g., Indian breakfast, quick stir-fry)\n"
        "3) roles for each ingredient (main/flavor/filler)\n"
        "4) one-line description.\n\n"
        f"Constraints: {constraints or 'none'}\n\n"
        "IMPORTANT: Return a JSON object with keys exactly:\n"
        "  title, style, roles, description\n"
        "No extra keys, no commentary."
    )
    return Task(
        description=prompt,
        agent=agent,
        expected_output=(
            "A valid JSON object like: "
            '{"title": "...", "style": "...", "roles": "tomato=main, onion=flavor", "description": "..."}'
        )
    )

def steps_task(agent, constraints: Optional[str] = None) -> Task:
    prompt = (
        "You will receive a recipe JSON with keys: title, style, roles, description.\n"
        "Using that and the ingredients context, write a concise recipe:\n"
        "- 5 to 8 numbered steps.\n"
        "- Each step 1-2 short sentences.\n"
        "- Mention total time in minutes (prep + cook).\n"
        "- Add 2 short tips or variations at the end.\n\n"
        f"Constraints: {constraints or 'none'}\n\n"
        "Output plain text, no JSON."
    )
    return Task(
        description=prompt,
        agent=agent,
        expected_output=(
            "Plain text steps and tips, e.g.:\n"
            "1. Chop ingredients...\n2. Cook...\n\nTime: X minutes\nTips:\n- ...\n- ..."
        )
    )
