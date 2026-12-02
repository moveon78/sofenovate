"""Check the configured model with synthetic, non-personal text. Run from backend."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from knowledge.config import XfyunSettings
from study import StudyPack, structured


async def main():
    cfg = XfyunSettings.from_env()
    if not cfg.deepseek_api_key:
        raise SystemExit("DEEPSEEK_API_KEY 未配置")
    async with httpx.AsyncClient(timeout=20) as http:
        response = await http.get(
            cfg.deepseek_base_url + "/models",
            headers={"Authorization": "Bearer " + cfg.deepseek_api_key},
        )
        response.raise_for_status()
        if cfg.deepseek_model not in {m["id"] for m in response.json()["data"]}:
            raise SystemExit("当前凭据的模型清单中没有配置的模型")
    source = "A stack follows last in first out. Push adds one item to the top."
    pack = await structured(
        StudyPack,
        "第1页："
        + source
        + "。依据原文生成一题。quote逐字引用连续英文原文，正确选项从0起。",
    )
    if any(card.page != 1 or card.quote not in source for card in pack.cards):
        raise SystemExit("模型返回的引用未通过原文校验")
    print(cfg.deepseek_model, "模型可用；真实生成与逐字引用校验通过")


if __name__ == "__main__":
    asyncio.run(main())
