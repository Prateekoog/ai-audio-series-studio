"""Phase 0: list the Flash/TTS models this key can use, then make one test call."""
import config
from llm import client, generate_text

print(f"Models with 'flash' or 'tts' in the name (API {config.API_VERSION}):\n")
for m in client.models.list(config={"page_size": 1000}):  # default returns only the first page
    if "flash" in m.name or "tts" in m.name:
        print(f"  {m.name:45} {m.supported_actions}")

if config.TEXT_MODEL:
    print(f"\nTest call to {config.TEXT_MODEL}:")
    print(generate_text("In one short line, greet a new Hindi audio-drama pipeline."))
else:
    print("\nNow set TEXT_MODEL and TTS_MODEL in config.py and run this again.")
