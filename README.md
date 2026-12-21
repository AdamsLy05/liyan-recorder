# 理砚（自用记录）

> 理砚集 · 作品 01 / [个人网站项目记录](https://adamsly05.github.io/blog/work/liyan-recorder/)

理砚是一套只给自己使用的 Android 记录工具。它不上架、不联云，日常记录存在手机本地；工程里同时保留了桌面端的读取、整理与报告脚本。

> 这是独立的 `com.myai.daily` 工程。另一个名为「理砚助手」的 `com.myai.afterimage` 项目是不同产品，不在本仓库范围内。

## 当前版本与能力

- Android `versionName = 2.4.7`
- 每日记录：心情、睡眠、支出、天气与自由文字
- 年轮：日历、那年今日、倒数日与长期趋势
- 时光回忆 / 时光馆：按本机相册元数据整理时间线
- 本地 Room 数据库、备份恢复、导入导出
- 中文与英文资源；应用内语言切换
- 发布包目录保留从 `v2.4.4` 到 `v2.4.7` 的历史 APK

## 目录

```text
理砚手机端/   Kotlin + Jetpack Compose Android 工程
理砚电脑端/   Python 桌面辅助与报告工具
素材/         截图、原始图像和音频素材
```

## 构建

环境要求：JDK 17、Android SDK Platform 35、Android Build-Tools 35.0.1。

```powershell
cd 理砚手机端
.\gradlew.bat test
.\gradlew.bat assembleDebug
```

签名文件和 `local.properties` 不进入源码副本。release 构建应在本机或安全环境中提供签名，不应把证书或口令重新写回 Gradle 文件。

## 隐私

- 应用数据默认只保存在本机
- 相册索引只读系统元数据，不复制原始照片
- 截图对外发布前必须遮盖姓名、账号与其他个人标识
- 从完整交付压缩包整理出的源码副本明确排除了密钥归档、签名证书和本机路径

## 验证状态

完整交付包保留了既有测试报告与多个构建产物。本轮完成了源码、版本、隐私和文档审计；当前工作环境没有 Android SDK/JDK，未把这些历史结果当作本轮重跑结果。

## 开源协议与参与

- 原创源码与项目文档采用 [MIT License](LICENSE)。
- 第三方库、PySide6 和视觉素材的边界见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 提交代码前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 隐私和数据安全问题请按 [SECURITY.md](SECURITY.md) 私下报告。
- 变更记录见 [CHANGELOG.md](CHANGELOG.md)。
