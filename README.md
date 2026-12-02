# 课程手记 · AI 学习生产力平台

课程手记把课堂原件、可校对的逐页文本、带引文的练习、答题记录和复习时间保存在同一账号中。手机拍摄板书或导入 PDF，平板可以手写，电脑可以接续阅读并导出学习报告。竞赛开发基于作者既有的兴趣项目，新增能力和验证边界见 [基线审计](docs/CURRENT_STATE.md) 与 [比赛材料](docs/competition/设计与验证.md)。

## 本地运行

已验证的环境为 Windows、Python 3.13、Node.js 与 npm、SQLite。首次运行在仓库根目录执行以下 PowerShell 命令。数据库缺省放在启动后端时的工作目录。请先用新的开发库运行。

```powershell
py -3.13 -m venv .runtime/py
.runtime/py/Scripts/python -m pip install -r backend/requirements-ocr.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
cd backend
../.runtime/py/Scripts/python -m uvicorn serve:app --host 127.0.0.1 --port 18174
```

在浏览器打开 http://127.0.0.1:18174/study，注册个人账号。Linux 使用 python3 创建虚拟环境，并将上述解释器路径替换为 .runtime/py/bin/python。开发时可以在 8000 端口运行 main:app，再从前端目录运行 npm run dev。生产前端使用本地或 CI 的 Vite 构建结果。

## 模型和资料解析

在 backend/.env 填写服务端配置。修改后重新启动后端。DEEPSEEK_MODEL 以账号实际可见的模型清单为准，示例采用核对过的官方模型名。编译前端和 APK 均无需模型密钥。

```dotenv
AI_PROVIDER=deepseek
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
```

在 backend 目录运行以下命令会用一段合成课程文字进行一次真实结构化生成，产生模型用量。脚本先用当前凭据查询模型清单，再检验返回引文。

```powershell
../.runtime/py/Scripts/python scripts/check_study_provider.py
```

新流程复用共享 DeepSeek 适配器、连接池、并发限制、超时、结构校验和一次结构修复。用户点整理、提问或多份资料提纲后，相应原文片段才会发送给模型。已成功生成的学习卡复用已存结果。模型按 Token 计费。图片 OCR 使用本地 CPU 上的 RapidOCR/ONNX Runtime，无按次服务费。只安装 requirements.txt 时照片仍可留存并手工补录。文本型 PDF 使用 pypdf，扫描 PDF 可逐页补录或将所需页转成照片。录音可保存并回放，浏览器可选转写与设备能力有关。旧版 ChatDoc 云文档解析另需对应的讯飞服务配置。[DeepSeek 模型清单](https://api-docs.deepseek.com/api/list-models/)

## 演示入口

1. 打开 /study，选择课程，拍照或导入不超过 8 MiB 的资料。核对原件、修改识别文字，点击「确认并保存」。
2. 点击「整理并练习」。校验器要求每题引用能在指定原页找到，摘要覆盖最多前 20 个非空页，每页取前 2000 字。课程问答检索同一账号、同一课程的确认文本，返回可定位的来源。
3. 作答后在「复盘」查看选项、解释、原文和复习时间，也可评价反馈、改期或跳过。再次登录同一账号可接续阅读位置。「版本与离线阅读」可查看校对历史或保存一份可用口令解锁的本机副本。
4. 「整理学习报告」支持编辑和 Markdown 下载，浏览器打印可输出 PDF。选中多份个人资料并写下学习目标，可调用模型生成附来源的提纲。原有知识图谱、路径、学习分析等入口在 /home。

## Android 与 OPPO 手写笔

android 是带原生拍摄、文件选择和手写输入的 Android 客户端。登录、资料和复习界面使用同源移动 Web。以 JDK 17、Android SDK 36 和 Gradle Wrapper 构建。最低 Android 9。APK 首次连接时填写部署好的 HTTPS 学习平台地址，也可用 USB 调试转发本机端口。

```powershell
cd android
.\gradlew.bat '-Pandroid.overridePathCheck=true' :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb reverse tcp:18174 tcp:18174
```

使用 USB 时，客户端地址填写 http://127.0.0.1:18174。应用内点击「选择文件」后选择「原生手写页」。标准笔迹可保存为 PNG 并进入同一个 OCR 流程。厂商增强采用 OPPO 官网指向的 com.oplus.ocs:ipe_sdk:1.0.4，包含 MotionPredictor 和四种 ABI 的预测库。支持机型、权限和测试状态见 [OPPO 接入记录](docs/competition/OPPO手写笔.md)。

## 数据库与部署

SQLAlchemy 首次启动创建表，对既有 SQLite 采用增量迁移。可用 DATABASE_URL 指向开发副本，课程原件以 BLOB 保存。目录无法从 Web 作为公开上传目录读取。迁移前停止写入并用 SQLite backup API 生成一致性备份，在备份副本上运行初始化两次，验证账号数、原始记录数及业务读写，再独立安排上线。历史归属不明确的题目仅在与内置种子匹配后进入公共集合；请另行核对其他旧数据的实际归属。

在约 1.8 GiB 内存服务器上部署预构建的 frontend/dist，后端经 HTTPS 反向代理提供同源 Web/API。代理保留 Host，允许文件体积与后端限制一致；配置 COOKIE_SECURE=1。先用一个 ASGI worker，使用可写的专用数据卷。OCR 串行占用 CPU，需用目标机器测量 RSS 与耗时。项目不包含生产密钥、数据库或上线操作。

## 测试

```powershell
.runtime/py/Scripts/python -m pip install pytest
cd backend
../.runtime/py/Scripts/python -m pytest tests -q
cd ..
node --test tests/*.test.mjs frontend/tests/*.test.mjs
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

两账号 HTTP 测试覆盖读取、写入、删除、原件及旧接口的身份检查。真实浏览器测试需启动本地一次性测试数据库，安装 playwright、Pillow、reportlab，并安装 Edge 或指定 BROWSER_CHANNEL。设置 STUDY_PREVIEW 为该实例的回环地址，运行 python tests/study_browser.py。测试会创建合成账号、图片和 PDF。离线阅读需要 HTTPS 或回环地址，主动保存的副本以口令派生密钥加密。

[部署与迁移操作](docs/DEPLOYMENT.md) · [验收记录](docs/competition/验收记录.md) · [功能与赛题对应、创新指标和演示脚本](docs/competition/设计与验证.md) · [开发与验证记录](docs/internal/开发记录.md)
