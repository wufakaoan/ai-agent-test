from langchain_core.prompts import ChatMessagePromptTemplate, ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import SecretStr,BaseModel,Field
from langchain_core.tools import tool
from langchain_community.agent_toolkits import FileManagementToolkit

llm = ChatOpenAI(
    # model="qwen4-max",
    # base_url= "https://ws-qsuscubw0cjk7h2s.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
    model="qwen3.8-omni-flash",
    base_url="https://ws-qsuscubw0cjk7h2s.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
    api_key=SecretStr("sk-ws-H.YILIIXX.rinU.MEQCIFNNFaic60P45h3b8RP4IEEEk91LGWMV1wPUWrAS4q0YAiBFiS_0xF0bRkL-Fr0Hm1uKvJSW1ejYwa0OO4D8icv3WQ"),
    # stream=True,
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


class AddInputArgs(BaseModel):
    a:int=Field(description="first number")
    b:int=Field(description="second number")

@tool(
    description="add two numbers",
    args_schema=AddInputArgs,
    return_direct=False,
)
def add(a,b):
    """add two numbers"""
    return a + b

# add_tools = Tool.from_function(
#     func=add,
#     name="add",
#     description="add two numbers"
# )

def create_calc_tools():
    return [add]

calc_tools = create_calc_tools()

file_toolkit = FileManagementToolkit
# file_tools = file_toolkit.get_tools(root_dir = r"F:\\uv\\ai-code_agent-test\.temp")
file_toolkit = FileManagementToolkit(root_dir=r"F:\\uv\\ai-agent-test\\.temp")
file_tools = file_toolkit.get_tools()