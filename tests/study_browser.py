"""Run against a local, disposable preview database. Requires Playwright, Pillow and reportlab."""

import os
import secrets
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from reportlab.pdfgen.canvas import Canvas

base = os.getenv("STUDY_PREVIEW", "http://127.0.0.1:18173")
assert urlsplit(base).hostname in {"localhost", "127.0.0.1"}
account = "fixture" + secrets.token_hex(5)
password = secrets.token_urlsafe(18)


def login(context):
    page = context.new_page()
    page.goto(base + "/study")
    page.get_by_placeholder("用户名", exact=True).fill(account)
    page.get_by_placeholder("密码", exact=True).fill(password)
    page.get_by_role("button", name="登录", exact=True).last.click()
    page.get_by_role("heading", name="课程手记").wait_for()
    return page


with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
    image = Path(folder) / "stack.png"
    pdf = Path(folder) / "stack.pdf"
    paper = Image.new("RGB", (900, 220), "white")
    draw = ImageDraw.Draw(paper)
    draw.multiline_text(
        (30, 30),
        "STACK NOTES\nLast in, first out.",
        fill="black",
        font=ImageFont.truetype(os.getenv("TEST_FONT", "arial.ttf"), 44),
    )
    paper.save(image)
    doc = Canvas(str(pdf))
    doc.drawString(40, 720, "A stack follows last in first out.")
    doc.showPage()
    doc.drawString(40, 720, "A queue follows first in first out.")
    doc.save()
    browser = p.chromium.launch(
        channel=os.getenv("BROWSER_CHANNEL", "msedge"), args=["--no-proxy-server"]
    )
    mobile = browser.new_context(
        viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True
    )
    reg = mobile.request.post(
        base + "/api/register",
        data={
            "username": account,
            "password": password,
            "email": account + "@example.org",
        },
    )
    assert reg.ok
    mobile.clear_cookies()
    phone = login(mobile)
    for f in (image, pdf):
        phone.locator("input[type=file]").last.set_input_files(str(f))
        phone.get_by_role("heading", name=f.name, exact=True).wait_for(timeout=45000)
        assert "stack" in phone.locator("textarea").first.input_value().lower()
        phone.get_by_role("button", name="确认并保存").click()
        phone.get_by_text("已确认，其他设备可继续学习。").wait_for()
    phone.get_by_role("button", name="下一页").click()
    phone.get_by_text("第 2 页 · 校对文本").wait_for()
    assert phone.evaluate("document.documentElement.scrollWidth<=innerWidth")
    desk = login(browser.new_context(viewport={"width": 1366, "height": 900}))
    desk.get_by_text("第 2 页 · 校对文本").wait_for()
    phone.get_by_text("版本与离线阅读").click()
    phone.get_by_label("本机离线口令").fill(password)
    phone.get_by_role("button", name="保存加密离线副本").click()
    phone.get_by_text("已保存。离线时", exact=False).wait_for()
    mobile.set_offline(True)
    phone.goto(base + "/offline.html")
    phone.get_by_label("本机离线口令").fill(password)
    phone.get_by_role("button", name="解锁资料").click()
    phone.locator("#note").fill("Offline revision of the stack notes.")
    phone.get_by_role("button", name="加密保存修改").click()
    phone.get_by_text("已加密保存在本机").wait_for()
    desk.get_by_role("button", name="复盘", exact=True).click()
    desk.get_by_role("button", name="明天复习").click()
    desk.get_by_role("button", name="整理学习报告").click()
    with desk.expect_download() as dl:
        desk.get_by_role("button", name="下载 Markdown").click()
    assert dl.value.suggested_filename.endswith(".md")
    mobile.set_offline(False)
    phone.get_by_text("其他设备已修改此资料。", exact=False).wait_for()
    assert (
        phone.locator("#note").input_value() == "Offline revision of the stack notes."
    )
    print(
        "PASS: mobile OCR, two-page PDF, confirmation, second login, resume, review plan, report, encrypted offline edits, conflict preservation"
    )
    browser.close()
