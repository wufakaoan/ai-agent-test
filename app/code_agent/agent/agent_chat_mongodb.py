from ctypes import memmove

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.redis import RedisSaver
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.prebuilt import create_react_agent

from app.code_agent.agent.agent_chat import create_agnet
from app.code_agent.model.qwen import llm_qwen
from app.code_agent.tools.file_tools import file_tools


def run_agent():

    with MongoDBSaver.from_conn_string("mongodb://127.0.0.1:27017","chat") as memory:

        agent = create_react_agent(
            model=llm_qwen,
            tools=file_tools,
            checkpointer=memory,
            # debug=True,
        )

        config = RunnableConfig(configurable={"thread_id": 2})

        res = agent.invoke(input={"messages": [("user", "我们刚才聊了什么")]}, config=config)
        print("=" * 31)
        print(res)
        print("=" * 31)

        # res = agent.invoke(input={"messages":[("user","what is my name")]},config=config)
        # print("="*31)
        # print(res)
        # print("="*31)

        memory.close()





if __name__ == "__main__":
    run_agent()


