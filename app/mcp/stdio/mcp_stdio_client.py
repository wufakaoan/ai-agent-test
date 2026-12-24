import asyncio

from langchain_classic.agents import initialize_agent, AgentType
from mcp import ClientSession
from mcp import StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools

from app.bailian.common import llm


async def create_mcp_stdio_client():

    server_params = StdioServerParameters(
        command="python",
        args=["F:\\uv\\ai-code_agent-test\\app\\mcp\\stdio\\mcp_stdio_server.py"],

    )
    async with stdio_client(server_params) as (read ,write):
        async with  ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            print(tools)
            print("=" * 30)

            agent = initialize_agent(
                llm = llm,
                tools=tools,
                agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
                verbose=True
            )

            resp = await agent.ainvoke("1+4*2=?")
            return resp

asyncio.run(create_mcp_stdio_client())