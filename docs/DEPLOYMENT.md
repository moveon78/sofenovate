# 部署与数据库迁移

下文适用于单机 SQLite 部署。开发和演示可直接使用 README 中的本地启动方法。

## 准备应用

1. 在开发机或 CI 使用锁文件安装前端依赖并执行 `npm --prefix frontend run build`。把同一次提交的 `frontend/dist` 与后端源码部署到相邻的 frontend 和 backend 目录。
2. 服务端创建专用应用账号、Python 虚拟环境和可写数据目录。安装 `backend/requirements.txt`。需要照片识别时使用 `backend/requirements-ocr.txt`，预留 ONNX 模型和上传文件的磁盘空间。
3. 在服务端私有环境中设置 `DATABASE_URL=sqlite:////var/lib/course-notes/learning.db`、`AI_PROVIDER=deepseek`、`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL` 和账号可用的 `DEEPSEEK_MODEL`。在 HTTPS 站点设置 `COOKIE_SECURE=1`。应用系统账号以外的普通用户不应能读取环境文件和数据目录。

## 在副本上验证迁移

停止源库写入后，使用 Python 标准库的 SQLite Backup API 复制库文件。将以下代码保存到运维机受限目录执行，两个参数分别为已存在的源库和全新的备份文件。备份包含账号、原件和历史记录，须以与原库相同的权限保管。

```python
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

source = Path(sys.argv[1]).resolve(strict=True)
snapshot = Path(sys.argv[2]).resolve()
with snapshot.open("xb"):
    pass
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
    with closing(sqlite3.connect(snapshot)) as backup:
        original.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("备份完整性检查失败")
```

保留一份只读备份。再复制出验证库，将测试实例的 DATABASE_URL 指向验证库，并从 backend 工作目录启动和停止服务两次。分别核对迁移前后的账号数、旧材料与题库记录数，并用测试账号检查自己的资料下载和修改。历史公共题的判定依据见基线审计。上线应安排停写窗口，记录旧程序版本、环境设置与对应备份；需要回退时将旧程序指向新路径下的备份副本，保留问题现场以便核查。

## 服务与验收

从 backend 工作目录以虚拟环境解释器启动 `python -m uvicorn serve:app --host 127.0.0.1 --port 18174 --workers 1`。反向代理负责 TLS，把同一域名下的页面、静态文件与 /api 请求均转发至此端口，保留 Host。代理请求体限制应略大于 8 MiB，以容纳 multipart 包装。应用端独立校验单文件上限。

用两个合成账号测试登录、上传、原件与复习记录的访问范围。用同一账号在第二个会话校对同一页，确认旧版本提交会得到冲突提示。使用真实 DeepSeek 配置时，再运行 README 中的模型验证脚本。1.8 GiB 主机需在使用真实大小的脱敏样本时测量 OCR 峰值内存、剩余磁盘和响应时间，依据测量结果控制并发。生产部署另需登录失败限流、日志轮转和备份保留策略。
