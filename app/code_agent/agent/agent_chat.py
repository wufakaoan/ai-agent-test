from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from app.code_agent.model.qwen import llm_qwen
from app.code_agent.tools.file_tools import file_tools


def create_agnet():
    memory = MemorySaver()


    agent = create_react_agent(
        model=llm_qwen,
        tools=file_tools,
        checkpointer=memory,
        debug=True,
    )

    return agent

def run_agent():
    config = RunnableConfig(configurable={"thread_id":1})

    agent = create_agnet()
    res = agent.invoke(input={"messages":[("user","i am mastiff")]},config=config)
    print("="*31)
    print(res)
    print("="*31)

    res = agent.invoke(input={"messages":[("user","what is my name")]},config=config)
    print("="*31)
    print(res)
    print("="*31)

if __name__ == "__main__":
    run_agent()


