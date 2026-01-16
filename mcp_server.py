from fastmcp import FastMCP
from openai import OpenAI
from dotenv import load_dotenv
import os
import json

load_dotenv()

# Initialize FastMCP server
mcp = FastMCP("openai-moderation")
client = OpenAI()

@mcp.tool()
def moderate_content(text: str) -> str:
    """
    Moderates content using OpenAI's Omni moderation model.
    Returns the moderation result as a JSON string.
    """
    try:
        response = client.moderations.create(
            model="omni-moderation-latest",
            input=text,
        )
        return response.model_dump_json()
    except Exception as e:
        return json.dumps({"error": str(e)})

if __name__ == "__main__":
    mcp.run()
