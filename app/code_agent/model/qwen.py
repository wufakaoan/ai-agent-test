from langchain_openai import ChatOpenAI
from pydantic import SecretStr

llm_qwen= ChatOpenAI(
    # model="qwen4-max",
    # base_url="https://ws-qsuscubw0cjk7h2s.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
    # model="qwen3.8-omni-flash",
    # base_url="https://ws-qsuscubw0cjk7h2s.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
    model="qwen3.8-flash",
    base_url="https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1",

    api_key=SecretStr("sk-sp-H.HYRDDD.HjAa.MEUCIQCkH_6BFPH3nFB7PO-Ip0tGoniR-HgfjUY1GvImtwzzIwIgbYLkQczVNDMHCYn1dICh34cZ6N50PuVSFvS61ERhWI4"),
    # api_key=SecretStr("sk-ws-H.YILIIXX.rinU.MEQCIFNNFaic60P45h3b8RP4IEEEk91LGWMV1wPUWrAS4q0YAiBFiS_0xF0bRkL-Fr0Hm1uKvJSW1ejYwa0OO4D8icv3WQ"),
    # stream=True,
    # stream=False,
)