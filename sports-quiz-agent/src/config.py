"""
config.py
---------
Centralized configuration loader. Reads sensitive values (like the
OpenAI API key) from a local .env file so they never get hardcoded
or committed to source control.
"""

import os
from dotenv import load_dotenv

# Load variables from .env file into the process environment
load_dotenv()

# Centralized configuration values
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Default model to use for quiz generation. Can be overridden via .env
# if you want to switch to gpt-4o or another chat-completions model.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

if not OPENAI_API_KEY:
    print("[WARNING]: OPENAI_API_KEY is missing. Check your .env file setup!")
