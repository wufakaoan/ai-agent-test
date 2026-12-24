import os
import asyncio

from langchain_classic.agents import initialize_agent, AgentType
from langchain_core.prompts import  PromptTemplate
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.bailian.common import llm


async def create_amap_mcp_client():
    amap_key = "f0dd0cfdba877b268fb4c7d6c7ec20a0"

    mcp_config = {
        "amap-maps": {
            "url": f"https://mcp.amap.com/mcp?key={amap_key}",
            "transport": "streamable_http"
        }
    }
    client = MultiServerMCPClient(mcp_config)
    tools = await client.get_tools()
    print(tools)
    print("="*30)
    return client,tools


async def create_and_run_agent():
    client,tools = await create_amap_mcp_client()
    agent = initialize_agent(
        llm =llm,
        tools = tools,
        agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
        verbose=True,
    )

    prompt_template = PromptTemplate.from_template("你是一个智能助手，可以调用高德mcp工具。\n\n问题：{input}")
    prompt =prompt_template.format(input = "规划广州南站到珠海金湾华发商都的公共交通工具路线")
    print(prompt)
    print("=" * 30)

    resp =  await agent.ainvoke(prompt)
    print(resp)
    print("=" * 30)
    return resp


asyncio.run(create_and_run_agent())
