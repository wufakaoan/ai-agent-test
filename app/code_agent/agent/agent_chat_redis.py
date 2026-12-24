from ctypes import memmove

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.redis import RedisSaver
from langgraph.prebuilt import create_react_agent

from app.code_agent.model.qwen import llm_qwen
from app.code_agent.tools.file_tools import file_tools


def create_agnet():
    # memory = MemorySaver()

    with RedisSaver.from_conn_string("redis://127.0.0.1:6379/0") as memory:
        memory.setup()

        agent = create_react_agent(
            model=llm_qwen,
            tools=file_tools,
            checkpointer=memory,
            # debug=True,
        )

        return agent

def run_agent():
    config = RunnableConfig(configurable={"thread_id":2})

    agent = create_agnet()
    # res = agent.invoke(input={"messages":[("user","我是mastiff")]},config=config)
    res = agent.invoke(input={"messages":[("user","我是谁")]},config=config)
    # res = agent.invoke(input={"messages":[("user","我们刚才聊了什么")]},config=config)
    print("="*31)
    print(res)
    print("="*31)

    # res = agent.invoke(input={"messages":[("user","what is my name")]},config=config)
    # print("="*31)
    # print(res)
    # print("="*31)

if __name__ == "__main__":
    run_agent()


