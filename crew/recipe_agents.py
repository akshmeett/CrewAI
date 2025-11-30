from crewai import Agent

def create_ingredient_agent():
    return Agent(role="Ingredient Normalizer", goal="Normalize ingredient names.", backstory="Normalize messy inputs.", verbose=False)

def create_recipe_agent():
    return Agent(role="Recipe Designer", goal="Design quick recipe JSON.", backstory="Chef expert.", verbose=False)

def create_steps_agent():
    return Agent(role="Cooking Instructor", goal="Write steps.", backstory="Cooking instructor.", verbose=False)
