import os

from app.code_agent.utils.mcp import create_mcp_stdio_client


async def get_stdio_self_rag_tools():
    params={
        "command":"python",
        "args":[
            "F:\\uv\\ai-agent-test\\app\\code_agent\\rag\\rag.py"
        ],
        # 'env': os.environ.copy(),
    }

    client,tools = await create_mcp_stdio_client("self_rag_tools",params)

    return tools