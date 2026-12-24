from sys import prefix

from langchain_core.prompts import ChatPromptTemplate,ChatMessagePromptTemplate,FewShotPromptTemplate,PromptTemplate
# from langchain_core.messages import SystemMessage,AIMessage,HumanMessage,ToolMessage
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

llm = ChatOpenAI(
    model="qwen3.8-max",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    api_key=SecretStr("sk-ws-H.YILIIXX.rinU.MEQCIFNNFaic60P45h3b8RP4IEEEk91LGWMV1wPUWrAS4q0YAiBFiS_0xF0bRkL-Fr0Hm1uKvJSW1ejYwa0OO4D8icv3WQ"),
    stream=True,
)

system_message_template = ChatMessagePromptTemplate.from_template(
    template="你是一位{role}专家,擅长回答{domain}领域的问题",
    role = "system",
)
human_message_template = ChatMessagePromptTemplate.from_template(
    template ="用户问题:{question}",
    role = "user",
)
# 创建提示词模板
chat_prompt_template = ChatPromptTemplate.from_messages([
    system_message_template,
    human_message_template,
])
print(chat_prompt_template)
print("="*20)
# 模板+变量=>提示词
# prompt = chat_prompt_template.format_messages(role="影视",domain="影视作品赏析",question="影视作品血色传说有哪些值得回味的地方？")
# print(prompt)
# print("="*20)
# print(llm)

# resp = llm.stream(prompt)

# print(resp.content)
# for chunk in resp:
#     print(chunk.content,end="")

examples = [
    {"input":"将'hello'翻译成中文","output":"你好"},
    {"input":"将'goodbye'翻译成中文","output":"再见"},
]
example_template = "输入：{input}\n输出：{output}"

few_shot_prompt_template = FewShotPromptTemplate(
    examples = examples,
    example_prompt=PromptTemplate.from_template(example_template),
    prefix="请将以下英文翻译成中文：",
    suffix = "输入：{text}\n输出：",
    input_variables=["text"]
)

print(few_shot_prompt_template)
print("="*20)

prompt=few_shot_prompt_template.format(text="good")

print(prompt)
print("="*20)

# resp = llm.stream(prompt)
chain = few_shot_prompt_template | llm
resp = chain.stream(input={"text":"thank you"})
# print(resp)
for chunk in resp:
    print(chunk.content,end="")