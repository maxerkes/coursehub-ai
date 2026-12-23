
from openai import OpenAI
from time import perf_counter

client = OpenAI(
    base_url="http://127.0.0.1:1235/v1",
    api_key="local",
    timeout=60.0,
    max_retries=0
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Получить статус заказа по номеру.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "integer",
                        "description": "Номер заказа"
                    }
                },
                "required": ["order_id"]
            }
        }
    }
]

print("Sending tool calling request...", flush=True)
start = perf_counter()

response = client.chat.completions.create(
    model="qwen4-35b-a3b",
    messages=[
        {
            "role": "system",
            "content": (
                "Ты агент поддержки магазина. "
                "Используй инструменты для получения "
                "информации о заказах."
            )
        },
        {
            "role": "user",
            "content": "Какой статус у моего заказа номер 123?"
        }
    ],
    tools=tools,
    tool_choice="auto",
    max_tokens=1024
)

message = response.choices[0].message

print("Content:", message.content)
print("Tool calls:", message.tool_calls)
print("Finish reason:", response.choices[0].finish_reason)
print("Usage:", response.usage)

if message.tool_calls:
    for call in message.tool_calls:
        print("Function:", call.function.name)
        print("Arguments:", call.function.arguments)

print(f"Time: {perf_counter() - start:.2f} seconds")
