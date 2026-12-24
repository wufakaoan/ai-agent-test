import asyncio
import time

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_core.prompts import  PromptTemplate
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver


from app.code_agent.model.qwen import llm_qwen
from app.code_agent.rag.rag import query_rag_from_bailian
from app.code_agent.tools.browser_tools import get_stdio_browser_tools
from app.code_agent.tools.file_saver import FileSaver
from app.code_agent.tools.file_tools import file_tools
from app.code_agent.tools.get_stdio_vm_tools import get_stdio_vm_tools
from app.code_agent.tools.mysql_tools import get_stdio_mysql_tools
from app.code_agent.tools.rag_self_tools import get_stdio_self_rag_tools
from app.code_agent.tools.rag_tools import get_stdio_rag_tools
from app.code_agent.tools.shell_tools import get_stdio_shell_tools
from app.code_agent.tools.terminal_tools import get_stdio_terminal_tools


# 在 F:\uv\ai-agent-test\.temp\project 目录下创建 vue2 项目

def format_debug_output(step_name:str,content:str ,is_tool_call=False) -> None:
    if is_tool_call:
        print(f"🎈 工具调用{step_name}")
        # print("-" * 40)
        print(content.strip())
        # print("-" * 40)
    else:
        print(f"🤔 【{step_name}】")
        # print("-" * 40)
        print(content.strip())
    print("-" * 40+"\n")

async def run_agent():
    memory = FileSaver()
    # memory = MemorySaver()

    # shell_tools = await get_stdio_shell_tools()
    terminal_tools = await get_stdio_terminal_tools()
    # rag_tools = await get_stdio_rag_tools()
    rag_self_tools = await get_stdio_self_rag_tools()
    print(rag_self_tools)
    # tools = file_tools+ terminal_tools+rag_tools
    browser_tools = await get_stdio_browser_tools()

    vm_tools = await get_stdio_vm_tools()
    mysql_tools= await get_stdio_mysql_tools()
    # tools = file_tools + terminal_tools +  rag_self_tools + browser_tools + vm_tools
    tools = file_tools  +  rag_self_tools + browser_tools + vm_tools + mysql_tools
    # tools = vm_tools

    # 方案二：提供一个rag工具，让智能体通过工具查询知识

    prompt = PromptTemplate.from_template(template="""
# 角色    
你是一名优秀的工程师，你的名字是{name}

""")

    agent = create_agent(
        model=llm_qwen,
        tools=tools,
        checkpointer=memory,
        # debug=True,
        debug=False,
        system_prompt = prompt.format(name="Bot"),
    )

    config = RunnableConfig(configurable={"thread_id":12},recursion_limit=200)
    while True:
        user_input=input("用户：")
        if user_input.lower() == "exit":
            break

        print("\n🤖 助手正在思考和处理...")
        print("="*60)

        iteration_count = 0


        last_tool_time = time.time()

        # 方案一:从阿里云百炼知识库中读取知识并拼接到提示词中
#         rag = query_rag_from_bailian(user_input)
#

#         user_prompt=f"""
# # 要求
# 1. 执行任务之前先使用 query_rag 工具查询知识库，根据知识库中的知识执行任务
#
# # 用户问题
# {user_input}
# """
        user_prompt = user_input

        async for chunk in agent.astream(input={"messages":user_prompt},config=config):


            # resp = await agent.ainvoke(
            #     input={"messages": [HumanMessage(content=user_input)]},
            #     config=config
            # )

            # print("助理：" + resp)

            iteration_count += 1
            print(f"📶 第 {iteration_count} 步执行：")
            # print("-"*30)

            items = chunk.items()
            for node_name,node_output in items:
                # print(f"{node_name} : {node_output}")
                if "messages" in node_output:
                    for message in node_output["messages"]:
                        if isinstance(message, AIMessage):
                            if message.content:
                                format_debug_output("AI思考",message.content)
                            else:
                                for tool in message.tool_calls:
                                    format_debug_output("工具调用",f"{tool['name']}:{tool['args']}")


                        elif isinstance(message, ToolMessage):
                            tool_name = getattr(message, "name", "unknown")
                            current_time = time.time()
                            tool_durationl = current_time - last_tool_time
                            last_tool_time = current_time

                            tool_result = f"""🔨 工具:{tool_name}
⛵ 结果:
{message.content}
📍 状态:执行完成，可以开始下一个任务
⏰ 执行时间:{tool_durationl:.2f}秒
"""
                            format_debug_output("工具执行结果",tool_result,is_tool_call=True)
                        else:
                            format_debug_output("未实现",f"暂未实现的打印内容{chunk}")
                # print(f"{node_name}:{node_output}")

            # print(chunk)

        # print("\n")

asyncio.run(run_agent())