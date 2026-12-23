
from openai import OpenAI
from time import perf_counter

client = OpenAI(
    base_url="http://127.0.0.1:1235/v1",
    api_key="local",
    timeout=60.0,
    max_retries=0
)

print("Checking API...", flush=True)

models = client.models.list()
print("Models:", [m.id for m in models.data], flush=True)

print("Sending prompt...", flush=True)
start = perf_counter()

try:
    response = client.chat.completions.create(
        model="qwen4-35b-a3b",
        messages=[
            {
                "role": "system",
                "content": "Ты ассистент магазина онлайн-курсов."
            },
            {
                "role": "user",
                "content": (
                    "Расскажи на русском языке, чем ты можешь "
                    "помочь покупателю онлайн-курсов. "
                    "Ответь в 5 предложениях."
                )
            }
        ],
        max_tokens=1024
    )

    print("Response:", response.choices[0].message.content)
    print("Usage:", response.usage)
    print("Finish reason:", response.choices[0].finish_reason)
    print(
        "Effective speed:",
        round(response.usage.completion_tokens /
            (perf_counter() - start), 2),
        "tokens/s"
    )

except Exception as e:
    print("Error:", type(e).__name__)
    print("Details:", str(e))

finally:
    print(f"Time: {perf_counter() - start:.2f} seconds")
