import os
import asyncio

from langchain_classic.agents import initialize_agent, AgentType
from langchain_core.prompts import  PromptTemplate
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.bailian.common import llm, file_tools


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

    print(file_tools)
    print("=" * 30)
    agent = initialize_agent(
        llm =llm,
        tools = tools + file_tools,
        agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
        verbose=True,
    )

    prompt_template = PromptTemplate.from_template("你是一个智能助手，可以调用高德mcp工具。\n\n问题：{input}")
    prompt =prompt_template.format(input = """
目标：
- 明天上午九点我要从香洲总站到珠海金湾华发商都
- 路线选择公共交通工具或打车
- 考虑出行时间和路线，以及天气状况和穿衣建议

要求：
- 制作网页来展示出行线路和位置，输出一个 HTML 页面到：F:\\uv\\ai-code_agent-test\\.temp 目录下
- 网页使用简约美观的网页风格，以及卡片展示
- 形成规划的结果要能够在高德app中展示，并集成到h5页面中
    """)
    print(prompt)
    print("=" * 30)

    resp =  await agent.ainvoke(prompt)
    print(resp)
    print("=" * 30)
    return resp


asyncio.run(create_and_run_agent())
