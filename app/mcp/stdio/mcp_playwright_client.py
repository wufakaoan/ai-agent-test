import asyncio

from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import StdioServerParameters, stdio_client, ClientSession
from langgraph.prebuilt import create_react_agent

from app.bailian.common import llm


async def mcp_playwright_client():
    # server_params = StdioServerParameters(
    #     command="npx",
    #     args=["@playwright/mcp@latest"],
    # )
    server_params = StdioServerParameters(
        command="node",
        args=["D:\\dev_tool\\nodejs261101\\node_modules\\@executeautomation\\playwright-mcp-server\\dist"],
    )

    async with stdio_client(server_params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            # 获取mcp tools
            tools = await load_mcp_tools(session)
            print(tools)
            print("="*30)

            agent = create_react_agent(model=llm,tools=tools,debug=True)
            response = await agent.ainvoke(input={"messages":[("user","在百度中查询珠海今天的天气,读取页面信息并告诉我珠海今天的温度、湿度和出行建议")]})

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


asyncio.run(mcp_playwright_client())