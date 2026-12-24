import os
from openai import OpenAI

client = OpenAI(
    # 若没有配置环境变量，请用百炼API Key将下行替换为：api_key="sk-xxx"
    api_key="sk-ws-H.YILIIXX.rinU.MEQCIFNNFaic60P45h3b8RP4IEEEk91LGWMV1wPUWrAS4q0YAiBFiS_0xF0bRkL-Fr0Hm1uKvJSW1ejYwa0OO4D8icv3WQ",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)

# completion = client.chat.completions.create(
#     # 模型列表：https://help.aliyun.com/zh/model-studio/getting-started/models
#     model="qwen3.8-flash",
#     messages=[
#         {"role": "system", "content": "You are a helpful assistant."},
#         {"role": "user", "content": "今天天气怎么样？我在珠海"},
#     ]
# )
# print(completion.model_dump_json())


messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "今天天气怎么样？我在珠海"},
    ]
completion = client.chat.completions.create(
    model="qwen3.8-flash",  # 您可以按需更换为其它深度思考模型
    messages=messages,
    extra_body={"enable_thinking": True},
    stream=True
)
is_answering = False  # 是否进入回复阶段
print("\n" + "=" * 20 + "思考过程" + "=" * 20)
for chunk in completion:
    if not chunk.choices:
        continue
    delta = chunk.choices[0].delta
    if hasattr(delta, "reasoning_content") and delta.reasoning_content is not None:
        if not is_answering:
            print(delta.reasoning_content, end="", flush=True)
    if hasattr(delta, "content") and delta.content:
        if not is_answering:
            print("\n" + "=" * 20 + "完整回复" + "=" * 20)
            is_answering = True
        print(delta.content, end="", flush=True)