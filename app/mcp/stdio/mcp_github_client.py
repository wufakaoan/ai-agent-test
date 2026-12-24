import asyncio

from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import StdioServerParameters, stdio_client, ClientSession
from langgraph.prebuilt import create_react_agent

from app.bailian.common import llm


async def mcp_github_client():
    # server_params = StdioServerParameters(
    #     command="npx",
    #     args=["@github/mcp@latest"],
    # )
    server_params = StdioServerParameters(
        command="npx",
        args=["-y","@modelcontextprotocol/server-github"],

    )

    async with stdio_client(server_params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            # 获取mcp tools
            tools = await load_mcp_tools(session)
            print(tools)
            print("="*30)

            agent = create_react_agent(model=llm,tools=tools,debug=True)
            response = await agent.ainvoke(input={"messages":[("user","我有哪些代码仓库，star数是多少")]})

            print("=" * 30)
            print(response)
            print("=" * 30)
            messages = response["messages"]
            for message in messages:
                if isinstance(message,HumanMessage):
                    print("用户：",message.content)
                elif isinstance(message,AIMessage):
                    if message.content:
                        print("助理：",message.content)
                    else:
                        for tool_call in message.tool_calls:
                            print("调用工具：", tool_call["name"],tool_call["args"])
                elif isinstance(message, ToolMessage):
                    print("调用工具：",message.name,message.content)


asyncio.run(mcp_github_client())