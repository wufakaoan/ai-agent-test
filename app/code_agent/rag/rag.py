"""百炼 RAG MCP 工具（修复版 v2）。

修复清单：
1. query_rag_from_bailian：检索词由写死的 "终端操作规范" 改为真实入参 query。
2. query_rag_from_bailian：判空分支补 return，修 'NoneType' object has no attribute 'nodes'。
3. _safe 嵌套调用少传一个参数（v1 笔误）导致 TypeError，已修正为两层调用。
4. upload_rag_to_bailian：返回值由 SDK 对象改为 str（JSON），修 Pydantic string_type 校验失败。
5. add_document_to_index：只提交作业并返回 job_id，满足「上传 -> 查状态 -> 检索验证」闭环。
6. query_bailian_rag_job_status：补 -> str 注解，状态对象序列化为可读文本。
7. 移除 from multipart import file_path；print 调试输出改 logging，避免污染 stdio JSON-RPC。
"""

import hashlib
import json
import logging
import os
from typing import Annotated

import requests
from dotenv import load_dotenv
from pydantic import Field

import alibabacloud_bailian20231229.client as bailian_20231229_client
from alibabacloud_bailian20231229 import models as bailian_20231229_models
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_tea_util import models as util_models

from mcp.server.fastmcp import FastMCP

logger = logging.getLogger(__name__)

mcp = FastMCP()
load_dotenv()

WORKSPACE_ID = "ws-qsuscubw0cjk7h2s"
CATEGORY_ID = "cate_27b9a328ac0b47d0b112d455883427e4_16932967"
INDEX_ID = "lhbptb46i7"


def _safe(obj, name: str, default=None):
    """安全取属性：obj 为 None 时直接返回 default。"""
    return getattr(obj, name, default) if obj is not None else default


def _body_data(response):
    """response -> response.body.data，任一环节缺失都返回 None。"""
    body = _safe(response, "body")
    return _safe(body, "data")


def create_client() -> bailian_20231229_client.Client:
    config = open_api_models.Config(
        access_key_id=os.environ["ALIBABA_CLOUD_ACCESS_KEY_ID"],
        access_key_secret=os.environ["ALIBABA_CLOUD_ACCESS_KEY_SECRET"],
    )
    config.endpoint = "bailian.cn-beijing.aliyuncs.com"
    return bailian_20231229_client.Client(config)


# ---------------------------------------------------------------- 检索

def retrieve_index(client, workspace_id, index_id, query):
    retrieve_request = bailian_20231229_models.RetrieveRequest(
        index_id=index_id,
        query=query,
    )
    return client.retrieve_with_options(
        workspace_id, retrieve_request, {}, util_models.RuntimeOptions())


# ---------------------------------------------------------------- 上传链路

def calculate_md5(file_path: str) -> str:
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def get_file_info(file_path: str):
    return (os.path.basename(file_path),
            os.path.getsize(file_path),
            calculate_md5(file_path))


def apply_lease(client, category_id, file_name, file_md5, file_size, workspace_id):
    request = bailian_20231229_models.ApplyFileUploadLeaseRequest(
        file_name=file_name,
        md_5=file_md5,
        size_in_bytes=file_size,
    )
    return client.apply_file_upload_lease_with_options(
        category_id, workspace_id, request, {}, util_models.RuntimeOptions())


def apply_lease_by_file_path(client, category_id, workspace_id, file_path):
    file_name, file_size, file_md5 = get_file_info(file_path)
    return apply_lease(client, category_id, file_name, file_md5, file_size, workspace_id)


def upload_file_to_bailian(upload_url, headers, file_path):
    with open(file_path, "rb") as f:
        file_content = f.read()
    upload_headers = {
        "Content-Type": headers["Content-Type"],
        "X-bailian-extra": headers["X-bailian-extra"],
    }
    response = requests.put(upload_url, data=file_content,
                            headers=upload_headers, timeout=120)
    logger.info("upload file http status=%s", response.status_code)
    response.raise_for_status()


def add_file_to_bailian_category(client, lease_id, parser, category_id, workspace_id):
    request = bailian_20231229_models.AddFileRequest(
        lease_id=lease_id,
        parser=parser,
        category_id=category_id,
    )
    return client.add_file_with_options(
        workspace_id, request, {}, util_models.RuntimeOptions())


def describe_file(client, workspace_id, file_id):
    return client.describe_file_with_options(
        workspace_id, file_id, {}, util_models.RuntimeOptions())


def submit_index_add_documents_job(client, workspace_id, index_id, file_id,
                                   source_type="DATA_CENTER_FILE"):
    request = bailian_20231229_models.SubmitIndexAddDocumentsJobRequest(
        index_id=index_id,
        document_ids=[file_id],
        source_type=source_type,
    )
    return client.submit_index_add_documents_job_with_options(
        workspace_id, request, {}, util_models.RuntimeOptions())


def get_index_job_status(client, workspace_id, index_id, job_id):
    request = bailian_20231229_models.GetIndexJobStatusRequest(
        index_id=index_id,
        job_id=job_id,
    )
    return client.get_index_job_status_with_options(
        workspace_id, request, {}, util_models.RuntimeOptions())


def upload_rag_file_to_bailian(client, workspace_id, category_id, file_path) -> str:
    """上传文件到百炼数据中心并加入指定分类，返回 file_id。"""
    if not os.path.isabs(file_path):
        raise ValueError(f"必须传绝对路径，当前为: {file_path}")
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    lease = apply_lease_by_file_path(client, category_id, workspace_id, file_path)
    lease_data = _body_data(lease)
    param = _safe(lease_data, "param")
    headers = _safe(param, "headers") or {}
    lease_id = _safe(lease_data, "file_upload_lease_id")
    lease_url = _safe(param, "url")
    if not lease_id or not lease_url:
        raise RuntimeError("申请文件租约失败：lease_id 或 url 为空")
    logger.info("lease ok lease_id=%s", lease_id)

    upload_file_to_bailian(lease_url, headers, file_path)

    add_file_response = add_file_to_bailian_category(
        client, lease_id, "DASHSCOPE_DOCMIND", category_id, workspace_id)
    file_id = _safe(_body_data(add_file_response), "file_id")
    if not file_id:
        raise RuntimeError("添加文件到分类失败：file_id 为空")
    logger.info("add file ok file_id=%s", file_id)

    describe_file(client, workspace_id, file_id)
    return file_id


def add_document_to_index(client, workspace_id, index_id, file_id) -> str:
    """提交追加文档作业，只返回 job_id；状态查询交给 query_bailian_rag_job_status。"""
    job_response = submit_index_add_documents_job(client, workspace_id, index_id, file_id)
    job_id = _safe(_body_data(job_response), "id")
    if not job_id:
        raise RuntimeError("提交索引作业失败：job_id 为空")
    return job_id


# -------------------------------------------------- 兼容保留（原版存在，可能被外部引用）

def create_index(client, workspace_id, name, file_id, structure_type="unstructured",
                 source_type="DATA_CENTER_FILE", sink_type="BUILT_IN"):
    request = bailian_20231229_models.CreateIndexRequest(
        structure_type=structure_type,
        source_type=source_type,
        sink_type=sink_type,
        name=name,
        document_ids=[file_id],
    )
    return client.create_index_with_options(
        workspace_id, request, {}, util_models.RuntimeOptions())


def submit_index(client, workspace_id, index_id):
    request = bailian_20231229_models.SubmitIndexJobRequest(index_id=index_id)
    return client.submit_index_job_with_options(
        workspace_id, request, {}, util_models.RuntimeOptions())


def list_indices(client, workspace_id):
    request = bailian_20231229_models.ListIndicesRequest()
    return client.list_indices_with_options(
        workspace_id, request, {}, util_models.RuntimeOptions())


category_id = CATEGORY_ID
workspace_id = WORKSPACE_ID
index_id = INDEX_ID


# ---------------------------------------------------------------- MCP 工具

# @mcp.tool(name="query_rag", description="从百炼平台查询知识库信息")
# def query_rag_from_bailian(
#     query: Annotated[str, Field(
#         description="访问知识库查询的内容",
#         examples="终端操作规范")]) -> str:
#     if not query or not query.strip():
#         return "ERROR: 查询内容为空，请提供具体的检索关键词。"
#
#     try:
#         rag = retrieve_index(create_client(), WORKSPACE_ID, INDEX_ID, query.strip())
#     except Exception as e:
#         return f"ERROR: 知识库检索异常 {type(e).__name__}: {e}"
#
#     data = _body_data(rag)
#     nodes = _safe(data, "nodes")
#     if not nodes:
#         return f"知识库未检索到与「{query.strip()}」相关的内容。"
#
#     return "".join(f"{_safe(n, 'text', '')}\n---" for n in nodes)


@mcp.tool(name="query_rag", description="从百炼平台查询知识库信息")
def query_rag_from_bailian(query: Annotated[str, Field(
        description="访问知识库查询的内容", examples="终端操作规范")]) -> str:
    if not query or not query.strip():
        return "ERROR: 查询内容为空，请提供具体的检索关键词。"
    q = query.strip()

    try:
        body = retrieve_index(create_client(), WORKSPACE_ID, INDEX_ID, q).body
    except Exception as e:
        return f"ERROR: 知识库检索异常 {type(e).__name__}: {e}"

    # ① 业务失败要显式暴露，不能伪装成"没查到"
    if body is not None and getattr(body, "success", True) is False:
        return (f"ERROR: 检索失败 code={getattr(body, 'code', '')} "
                f"message={getattr(body, 'message', '')} "
                f"request_id={getattr(body, 'request_id', '')}")

    data = _safe(body, "data")
    if data is None:
        return (f"ERROR: 响应 data 为空（索引或参数异常）"
                f" code={getattr(body, 'code', '')} "
                f" message={getattr(body, 'message', '')}")

    nodes = _safe(data, "nodes")
    if not nodes:
        return f"知识库未检索到与「{q}」相关的内容。"   # ② 这才是真的空结果

    return "".join(f"{_safe(n, 'text', '')}\n---" for n in nodes)


@mcp.tool(name="upload_local_file_to_bailian_rag",
          description="将本地的知识上传到百炼平台知识库")
def upload_rag_to_bailian(
    file_path: Annotated[str, Field(
        description="本地知识文件的路径,需要传入绝对路径",
        examples=r"F:\uv\ai-agent-test\app\code_agent\rag\rag_test.txt")]) -> str:
    try:
        client = create_client()
        file_id = upload_rag_file_to_bailian(client, WORKSPACE_ID, CATEGORY_ID, file_path)
        job_id = add_document_to_index(client, WORKSPACE_ID, INDEX_ID, file_id)
    except Exception as e:
        return f"ERROR: 上传失败 {type(e).__name__}: {e}"

    return json.dumps({
        "status": "SUBMITTED",
        "file_id": file_id,
        "job_id": job_id,
        "index_id": INDEX_ID,
        "next_step": (f"调用 query_bailian_rag_job_status(job_id=\"{job_id}\") 轮询，"
                      f"待 SUCCESS/COMPLETED 后再用 query_rag 验证召回"),
    }, ensure_ascii=False)


@mcp.tool(name="query_bailian_rag_job_status",
          description="查询上传到百炼知识库中的知识文件的处理状态")
def query_bailian_rag_job_status(job_id: str) -> str:
    if not job_id or not job_id.strip():
        return "ERROR: job_id 不能为空。"

    try:
        resp = get_index_job_status(create_client(), WORKSPACE_ID, INDEX_ID, job_id.strip())
        data = _body_data(resp)
    except Exception as e:
        return f"ERROR: 查询状态异常 {type(e).__name__}: {e}"

    if data is None:
        return f"ERROR: 未查询到 job_id={job_id.strip()} 的状态（响应 data 为空）。"

    lines = [
        f"job_id: {job_id.strip()}",
        f"status: {_safe(data, 'status', 'UNKNOWN')}",
    ]
    message = _safe(data, "message") or _safe(data, "status_message") or ""
    if message:
        lines.append(f"message: {message}")

    for doc in (_safe(data, "documents") or []):
        doc_id = _safe(doc, "doc_id") or _safe(doc, "id") or ""
        doc_status = _safe(doc, "status") or ""
        doc_msg = _safe(doc, "status_message") or _safe(doc, "message") or ""
        lines.append(f"  - doc_id={doc_id} status={doc_status} msg={doc_msg}".rstrip())

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
