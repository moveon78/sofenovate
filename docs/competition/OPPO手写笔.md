# Android 原生手写与 OPPO 接入

课堂上写下公式或画数据结构后，用户点击保存，应用把实际触控点绘制的 PNG 交给资料采集。学习者可查看原件，纠正 OCR 后再生成练习。此路径支持手指与笔压输入。

## SDK 来源

2026-12-02 从 OPPO 开放平台的「手写笔能力接入指南」进入官方 Maven 下载入口，同时取得官网示例压缩包核对接入流程。Gradle 引用 com.oplus.ocs:ipe_sdk:1.0.4。所下载 AAR 的 SHA-256 为 f6d4e57224467d942b4a29beb3cfd7fe0f21bfb7851072b300a85cbbaeca85b0，大小 451005 字节。官方示例包内另附早期 1.0.2 版，本工程采用 Maven 的 1.0.4。Maven POM 标注 Apache License 2.0。仓库以依赖坐标还原 SDK，未导入示例中的授权配置。[OPPO 接入指南](https://open.oppomobile.com/documentation/page/info?id=13306) · [官方发布坐标](https://central.sonatype.com/artifact/com.oplus.ocs/ipe_sdk/1.0.4)

## 调用链

原生资料选择器 → InkView → MotionEvent 历史点和当前点 → OPPO MotionPredictor → 临时绘制预测线段。抬笔清掉预测段，导出时取只记录实测点的 Bitmap。新笔画重置预测器，离开画板释放 native 句柄。预测窗口配置为 16 ms，并传入刷新率及横纵 DPI。这是参数设置，实际延迟改善仍需实测。[SDK 接口](https://open.oppomobile.com/documentation/page/info?id=13307)

## 开通与验收

官网列出带智能手写笔的指定 ColorOS 平板与大折叠手机。作品的 Android 最低系统版本由 SDK Manifest 确认为 API 28；满足最低系统版本只说明可以安装。按官网流程以自己的应用包名、签名申请开通。取得本应用授权码后，在私有构建环境配置 OPPO_PEN_AUTH_CODE 再构建，授权码通过清单占位写入安装包。调试和发布签名应分别核对。当前配置在 OPPO／OnePlus 设备检测到手写笔输入并配置授权码后才尝试预测。普通输入持续可用。[支持机型与笔型号](https://open.oppomobile.com/documentation/page/info?id=13305)

已完成 SDK 下载、公开接口签名核对、Android 编译、APK 原生库与签名校验。未取得本应用厂商授权码、兼容实机及手写笔，尚未验证预测线段在设备上的实际效果。双击和振动需要另一套能力接入，本版未启用。比赛能力清单中的超级碰一碰、设备发现也未作为成果申报。

真机对照可在同一设备、刷新率与笔刷下，关闭和开启预测各书写同一组符号，记录设备型号、系统、SDK、显示刷新率、触笔到墨迹的高速摄影帧差、折线拐角偏差及保存的原件。最后导入识别较差的手写页，核对能否修正并追溯原始笔迹。
