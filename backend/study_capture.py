"""Local extraction. Page boundaries are preserved until the student confirms them."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
from PIL import Image, ImageOps
from pypdf import PdfReader

MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 60
MAX_CHARS = 150000
ocr_lock = Lock()


@lru_cache(maxsize=1)
def ocr_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def extract(name, raw):
    ext = Path(name).suffix.lower()
    if not raw or len(raw) > MAX_BYTES:
        raise HTTPException(413, "请选择 8 MiB 以内的非空文件")
    try:
        if ext == ".pdf" and raw.startswith(b"%PDF-"):
            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted or len(reader.pages) > MAX_PAGES:
                raise HTTPException(422, "仅支持未加密、最多 60 页的 PDF")
            pages = [(page.extract_text() or "").strip() for page in reader.pages]
            mime = "application/pdf"
        elif ext in {".png", ".jpg", ".jpeg", ".webp"}:
            with Image.open(BytesIO(raw)) as img:
                if (
                    img.format not in {"PNG", "JPEG", "WEBP"}
                    or img.width * img.height > 20000000
                ):
                    raise HTTPException(422, "照片格式或分辨率不支持")
                mime = Image.MIME[img.format]
                image = ImageOps.exif_transpose(img).convert("RGB")
                image.thumbnail((2400, 2400))
                try:
                    import numpy as np

                    with ocr_lock:
                        lines, _ = ocr_engine()(np.array(image))
                    pages = ["\n".join(item[1] for item in lines or [])]
                except ImportError:
                    pages = [""]
        elif ext == ".webm" and raw.startswith(bytes.fromhex("1a45dfa3")):
            pages, mime = [""], "audio/webm"
        elif ext == ".ogg" and raw.startswith(b"OggS"):
            pages, mime = [""], "audio/ogg"
        elif ext in {".txt", ".md"}:
            pages = [raw.decode("utf-8-sig").strip()]
            mime = "text/plain"
        else:
            raise HTTPException(415, "支持 PDF、PNG、JPEG、WebP 和 UTF-8 文本")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "资料无法解析，请检查文件格式或改用文本导入")
    if sum(map(len, pages)) > MAX_CHARS or not pages:
        raise HTTPException(422, "资料过长或没有页面，请拆分后导入")
    return pages, mime
