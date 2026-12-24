import uuid

from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableSequence, RunnableParallel
from langchain_community.chat_message_histories import ChatMessageHistory,FileChatMessageHistory
from langchain_core.runnables import RunnableWithMessageHistory
from langchain_community.agent_toolkits.file_management import FileManagementToolkit

from app.code_agent.model.qwen import llm_qwen
from app.code_agent.prompts.multi_chat_prompts import multi_chat_prompt
from app.bailian.common import file_toolkit


# def get_session_history(session_id:str):
#     if session_id not in store:
#         store[session_id] = ChatMessageHistory()
#     return store[session_id]

def get_session_history(session_id:str):
    return FileChatMessageHistory(f"{session_id}.json")

file_toolkit = FileManagementToolkit(root_dir ="/llm/.temp")
file_tools = file_toolkit.get_tools()

llm_with_tools = llm_qwen.bind_tools(tools = file_tools)

# chain = multi_chat_prompt | llm_with_tools | StrOutputParser()
# chain = multi_chat_prompt.pipe(llm_with_tools).pipe(StrOutputParser())
chain = RunnableSequence(
    first=multi_chat_prompt,
    middle=[llm_with_tools],
    last=StrOutputParser()
)


# chat_history = ChatMessageHistory(messages=[HumanMessage("i am mastiff")])
# chat_history = ChatMessageHistory()
# chat_history.add_user_message(HumanMessage(content="我们要做什么项目"))
# chat_history.add_ai_message(AIMessage(content="我们要做编程智能体项目"))


chain_with_hiistory = RunnableWithMessageHistory(
    runnable=chain,
    get_session_history=get_session_history,
    input_messages_key="question",
    history_messages_key="chat_history",
)

# for chunk in chain.stream({"question":"what is my name？","chat_history":chat_history.messages}):
# for chunk in chain.stream({"question":"what is my name？","chat_history":[]}):
#     print(chunk,end="")

# chat_session_id = uuid.uuid4()
chat_session_id = "123456"


while True:
    user_input  = input("用户:")
    # print(user_input)
    # print("=" * 31)
    if user_input.lower() == "exit":
        break
    # response = chain_with_hiistory.invoke(
    #     {"question": user_input},
    #     config={"configurable":{"session_id":chat_session_id}},
    # )
    # print("助理：",end  = "")
    # for chunk in response:
    #     print(chunk,end  = "")

    print("助理：", end="")
    for chunk in chain_with_hiistory.stream(
    {"question": user_input},
        config={"configurable":{"session_id":chat_session_id}},
    ):
        print(chunk, end="")

    print("\n")