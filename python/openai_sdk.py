"""Chat and a tool call through the official OpenAI Python SDK.

pip install openai
export TADLY_API_KEY=<your key>
python openai_sdk.py
"""
import json
import os

from openai import OpenAI

client = OpenAI(base_url="https://api.tadly.dev/v1", api_key=os.environ["TADLY_API_KEY"])

reply = client.chat.completions.create(
    model="qwen3.5",
    messages=[{"role": "user", "content": "Name three uses of a hash map."}],
)
print(reply.choices[0].message.content)

tools = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Current weather for a city",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
}]
call = client.chat.completions.create(
    model="qwen3.5",
    messages=[{"role": "user", "content": "What's the weather in Pune?"}],
    tools=tools,
)
for tc in call.choices[0].message.tool_calls or []:
    print(tc.function.name, json.loads(tc.function.arguments))
