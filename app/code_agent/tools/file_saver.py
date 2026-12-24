import json
import os
from pathlib import Path
from typing import Sequence, Any
import pickle,base64

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver, CheckpointTuple, CheckpointMetadata, ChannelVersions, \
    Checkpoint
from langchain.agents import create_agent

from app.code_agent.model.qwen import llm_qwen
from app.code_agent.tools.file_tools import file_tools


class FileSaver(BaseCheckpointSaver):
    def __init__(self, basepath:str = "F:\\uv\\ai-agent-test\\.temp\\checkpoint"):
        super().__init__()
        self.basepath = basepath

        os.makedirs((basepath), exist_ok=True)

    def _get_checkpoint_path(self,thread_id,checkpoint_id):
        dir_path = os.path.join(self.basepath, thread_id)
        os.makedirs(dir_path, exist_ok=True)
        file_path = os.path.join(dir_path, checkpoint_id+".json")
        return file_path

    def _serialize_checkpoint(self,data) -> str:
        pickled = pickle.dumps(data)
        return base64.b64encode(pickled).decode()

    def _deserialize_data(self,data) -> str:
        decoded = base64.b64decode(data)
        return pickle.loads(decoded)

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Fetch a checkpoint tuple using the given configuration.

        Args:
            config: Configuration specifying which checkpoint to retrieve.

        Returns:
            The requested checkpoint tuple, or `None` if not found. Its
                `pending_writes` must be in `writes_sort_key` order.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """

        # 找到正确的checkpoint文件路径
        thread_id = config["configurable"]["thread_id"]
        # checkpoint_id = config["configurable"].get("checkpoint_id")

        # 读取checkpoint文件内容
        dir_path = os.path.join(self.basepath, thread_id)
        checkpoint_files = list(Path(dir_path).glob("*.json"))
        checkpoint_files.sort(key=lambda x: x.stem,reverse=True)
        if len(checkpoint_files) > 0:
            latest_checkpoint = checkpoint_files[0]
            checkpoint_id = latest_checkpoint.stem
            checkpoint_file_path = self._get_checkpoint_path(thread_id,checkpoint_id)

            # 对文件内容进行反序列化
            with open(checkpoint_file_path,"r",encoding="utf8") as f:
                data = json.load(f)
            checkpoint = self._deserialize_data(data["checkpoint"])
            metadata = self._deserialize_data(data["metadata"])

            # 返回checkpoint对象

            return CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_id": checkpoint_id,
                    }
                },
                checkpoint=checkpoint,
                metadata=metadata,
            )
        else:
            return None

    def put(
            self,
            config: RunnableConfig,
            checkpoint: Checkpoint,
            metadata: CheckpointMetadata,
            new_versions: ChannelVersions,
    josn=None) -> RunnableConfig:
        """Store a checkpoint with its configuration and metadata.

        Args:
            config: Configuration for the checkpoint.
            checkpoint: The checkpoint to store.
            metadata: Additional metadata for the checkpoint.
            new_versions: New channel versions as of this write.

        Returns:
            RunnableConfig: Updated configuration after storing the checkpoint.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """

        # 生成存储的json文件路径
        thread_id = config["configurable"]["thread_id"]
        checkpoint_id = checkpoint["id"]

        checkpoint_path = self._get_checkpoint_path(thread_id, checkpoint_id)

        # 将checkpoint进行序列化
        checkpoint_data={
            "checkpoint": self._serialize_checkpoint(checkpoint),
            "metadata": self._serialize_checkpoint(metadata),
        }

        # 将checkpoint存储到文件系统
        with open(checkpoint_path,"w",encoding="utf-8") as f:
            json.dump(checkpoint_data,f,indent=2,ensure_ascii=False)
        # with open(checkpoint_path, "wb") as f:  # 注意：必须是 "wb" (二进制写模式)
        #     pickle.dump(checkpoint_data, f)
        # 生成返回值
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
            self,
            config: RunnableConfig,
            writes: Sequence[tuple[str, Any]],
            task_id: str,
            task_path: str = "",
    ) -> None:
        """Store intermediate writes linked to a checkpoint.

        Args:
            config: Configuration of the related checkpoint.
            writes: List of writes to store.
            task_id: Identifier for the task creating the writes.
            task_path: Path of the task creating the writes.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        return None
        # print("---put_writes---")

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Asynchronously fetch a checkpoint tuple using the given configuration.

        Args:
            config: Configuration specifying which checkpoint to retrieve.

        Returns:
            The requested checkpoint tuple, or `None` if not found. Its
                `pending_writes` must be in `writes_sort_key` order.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        return self.get_tuple(config)

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Asynchronously store a checkpoint with its configuration and metadata.

        Args:
            config: Configuration for the checkpoint.
            checkpoint: The checkpoint to store.
            metadata: Additional metadata for the checkpoint.
            new_versions: New channel versions as of this write.

        Returns:
            RunnableConfig: Updated configuration after storing the checkpoint.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        return self.put(config, checkpoint, metadata, new_versions)

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        """Asynchronously store intermediate writes linked to a checkpoint.

        Args:
            config: Configuration of the related checkpoint.
            writes: List of writes to store.
            task_id: Identifier for the task creating the writes.
            task_path: Path of the task creating the writes.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        return self.put_writes(config, writes, task_id, task_path)

if __name__=="__main__":
    memory = FileSaver()
    agent = create_agent(
        model=llm_qwen,
        tools=file_tools,
        checkpointer=memory,
        debug=False,
    )

    config = RunnableConfig(configurable={"thread_id":3})
    while True:
        user_input=input("用户：")
        if user_input.lower() == "exit":
            break
        resp = agent.invoke(input={"messages":user_input},config=config)
        print("助理：" + resp["messages"][-1].content)
        print("\n")

