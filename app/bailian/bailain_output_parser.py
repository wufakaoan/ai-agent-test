from langchain_core.output_parsers import StrOutputParser,CommaSeparatedListOutputParser,JsonOutputParser
from langchain_classic.output_parsers.boolean import BooleanOutputParser
from langchain_classic.output_parsers.datetime import DatetimeOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.bailian.common import llm,chat_prompt_template

# parser= StrOutputParser()
# parser= CommaSeparatedListOutputParser()
# parser= BooleanOutputParser()
# parser= JsonOutputParser()
parser= DatetimeOutputParser()

instructions= parser.get_format_instructions()



prompt = ChatPromptTemplate.from_messages([
    ("system",f"必须按照以下格式返回日期时间：{instructions}"),
    ("human","请将以下自然语言转换成标准的日期时间格式：{text}")
])

# chain =chat_prompt_template |llm |parser
chain =prompt |llm |parser
resp = chain.invoke({"text":"二零二六年七月八日下午3点"})

print(resp)