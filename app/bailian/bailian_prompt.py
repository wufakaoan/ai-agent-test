from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

llm = ChatOpenAI(
    model="qwen3.8-max",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    api_key=SecretStr("sk-ws-H.YILIIXX.rinU.MEQCIFNNFaic60P45h3b8RP4IEEEk91LGWMV1wPUWrAS4q0YAiBFiS_0xF0bRkL-Fr0Hm1uKvJSW1ejYwa0OO4D8icv3WQ"),
    stream=True,
)

prompt_template = PromptTemplate.from_template("今天{something}真不错！")
print(prompt_template)

prompt = prompt_template.format(something="心情")
print(prompt)

# print(llm)

resp = llm.stream(prompt)

# print(resp.content)
for chunk in resp:
    print(chunk.content,end="")