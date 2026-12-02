import asyncio
import os

import httpx
import pytest

from knowledge.clients.chatdoc import XfyunChatDocClient
from knowledge.clients.spark import XfyunSparkClient
from knowledge.config import XfyunSettings


async def wait_for_status(client, file_id, accepted, attempts=45):
    for _ in range(attempts):
        statuses = await client.get_file_status([file_id])
        status = statuses[0].status if statuses else "unknown"
        if status in accepted:
            return status
        if status == "failed":
            raise AssertionError("remote document processing failed")
        await asyncio.sleep(2)
    raise AssertionError("remote document processing timed out")


@pytest.mark.skipif(os.getenv("RUN_XFYUN_LIVE") != "1", reason="live quota test is opt-in")
def test_xfyun_credentials_and_tiny_document():
    async def scenario():
        settings = XfyunSettings.from_env()
        assert settings.public_status()["chatdoc_configured"]
        assert settings.public_status()["spark_configured"]
        async with (
            httpx.AsyncClient(timeout=120) as chatdoc_http,
            httpx.AsyncClient(timeout=180) as spark_http,
        ):
            chatdoc = XfyunChatDocClient(settings, chatdoc_http)
            spark = XfyunSparkClient(settings, spark_http)
            uploaded = await chatdoc.upload_document(
                "codex-xfyun-smoke.md",
                "# 二叉树\n二叉树由节点构成，深度优先遍历通常使用栈。".encode("utf-8"),
                [],
            )
            try:
                status = await wait_for_status(chatdoc, uploaded.file_id, {"splited", "vectored"})
                if status != "vectored":
                    await chatdoc.vectorize([uploaded.file_id])
                    status = await wait_for_status(chatdoc, uploaded.file_id, {"vectored"})
                hits = await chatdoc.hybrid_search(
                    "深度优先遍历使用什么数据结构？",
                    file_ids=[uploaded.file_id],
                    top_n=2,
                )
                completion = await spark.complete(
                    [{"role": "user", "content": "只回答两个字：测试"}],
                    thinking="disabled",
                    max_tokens=16,
                )
                print(f"remote_status={status} search_hits={len(hits)} spark_tokens={completion.usage.total_tokens}")
                assert status == "vectored"
                assert hits
                assert completion.usage.total_tokens > 0
            finally:
                await chatdoc.delete_documents([uploaded.file_id])

    asyncio.run(scenario())
