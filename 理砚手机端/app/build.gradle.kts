plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.devtools.ksp")
}

android {
    namespace = "com.myai.daily"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.myai.daily"
        minSdk = 26
        targetSdk = 35
        // 【版本说明】
        // v2.0.0 = 结构大改（主页 / 年轮 / 工具页 / 关于理砚 / 沉浸式记录页）。
        // v2.0.1 = 用户看第一眼后的三点修正：主页去掉设置齿轮（首屏只留问候与今天要做的事）、
        //          年轮两半的标题栏钉住不随内容滚动、倒数日改成底部弹窗。
        // v2.1.0 = 信息架构收口 + 视觉动效：
        //          ① 修 bug：设置里换配色主题不再被弹回工具页；
        //          ② 那年今日 / 倒数日 从工具页搬进年轮；
        //          ③ 工具页重做（收纳导入导出/备份/题库，删掉与年轮重复的两个入口，
        //             新增「随机抽一题」小工具）；
        //          ④ 设置入口改为工具页右上角齿轮，其他页面右上角不显示；
        //          ⑤ 顶部渐变分割线、音乐灵动岛展开、播放时顶部波浪；
        //          ⑥ 主页重做（配色跟时段走 + 今日完成度圆环 + 入场动效）；
        //          ⑦ 新增 ui/theme/Motion.kt 统一动效规范；
        //          ⑧ 性能：音乐控件不再常驻每帧重绘、记录页不再每次重组查文件系统。
        //
        // v2.1.1 = v2.1.0 走查后的三处修补：
        //          ① 【真 bug】年轮改成**整页滚动** —— v2.1.0 的"上下各半 + 各自滚动"
        //             在 2400px 的屏幕上两半各只有 ~927px，日历卡本身就要 ~1130px，
        //             导致上半日历第 6 行被裁、下半「那年今日 / 倒数日」可视高度接近 0，
        //             用户实测"滑不出来"；
        //          ② 设置入口加重：右上角齿轮 34→38dp 且换品牌色实体感，
        //             并在工具页内容区新增一张独立的 hero 式设置入口卡
        //             （用户反馈"设置太小了不明显也不好看"）；
        //          ③ 修文案：设置页副标题还写着已搬走的「题库」。
        //
        // v2.1.2 = 用户走查 v2.1.1 后的四条需求（视觉与新手向）：
        //          ① 左上角账号区**只在主页显示**，其他页面那个位置让给徽章；
        //             顺带修掉一个从 v2.1.0 就存在的顶栏 bug —— 昵称作为无 weight
        //             子项先按内容占宽，空间不够时全压给最后的齿轮，把它挤成竖条；
        //          ② 账号管理重做（不再是"一行行列表"，改成大色块身份卡）；
        //          ③ 连续天数做成**分级徽章**（火种/萌芽/入轨/深耕/百日/年轮），
        //             越长越高级落在"色相 + 实心度 + 光"三样上；
        //          ④ 新增**新手引导**：首次打开询问是否体验，可单个跳过/全部跳过，
        //             设置里能再进一次。
        //
        // v2.1.3 = 用户对设置入口位置的架构修正（推翻 v2.1.1 的"工具页右上角齿轮"）：
        //          ① Dock 从 4 项加为 5 项，最右新增「我的」—— 账号 + 徽章 + 设置的家；
        //          ② 设置入口从工具页右上角撤走（那个齿轮连带整页 SettingsEntryCard
        //             一并删除），改从「我的」进；工具页因此回到"纯工具"；
        //          ③ 主页左上角账号入口**保留不动**（用户强调"不冲突"），
        //             但点击落点从浮层面板改为「我的」页 —— 不再维护两套账号 UI。
        //
        // v2.2.0 = 用户走查 v2.1.3 后的四条（一次明确的"收口"）：
        //          ① 配色主题搬进**个性化设置**，设置页的「外观」与「个性化」两节删除
        //             （"这个 App 长什么样"从此只在一个地方管）；
        //          ② 关于页的更新日志**不再堆在页面上**，改成一个「更新日志」入口 +
        //             **居中弹窗**；日志文案改为"一句话主题 + 规整条目 + 可选旁白"；
        //          ③ 造一套**长周期的示例数据**，让人一装上就能体验图表 / 年轮 / 统计；
        //          ④ 年轮左上角加「数据须知」：说清当前是示例数据、给一个一键清空的出口，
        //             删掉之后这个模块自己消失。
        //
        // 为什么开发中途就把版本号升上来：这一批要反复装机给用户看，
        // 若还挂着 1.13.0，用 `dumpsys package` 分不出装的是哪一次构建；
        // 而且「关于理砚」页头部读 BuildConfig、时间线首条写 v2.0.0 ——
        // 两者不一致时用户会以为页面在说谎。版本号是每一批的"身份"。
        // release.py 会硬校验产物 badging 与这里一致。
        // v2.3.0 = 奶蛙（角色模式）重做：
        //          ① 动作不再"切一张静止图"——改成程序化动效（起手/过冲/衰减回弹），
        //             新增 logic/FrogAction.kt，播完自动回落常态（上一版点完不回位）；
        //          ② 点击命中去掉"方形白底图的矩形分区"误判，改走轮廓掩码
        //             （新增 logic/FrogHit.kt + logic/FrogKeying.kt，抠图顺带算 alpha 网格），
        //             点在空气上不再触发；
        //          ③ 房间与奶蛙**固定不动**：尺寸只由 screenHeightDp 推出，键盘不再能推动它们
        //             （原先把它们放在会被 imePadding 挤压的槽位里，键盘一弹就缩）；
        //          ④ 键盘弹起时输入栏盖住房间下半部，奶蛙露出上半身；
        //          ⑤ 删掉"静音动嘴"，回答落地改成一次「回应」动作（点头+眨眼+轻跳）；
        //          ⑥ 新增 tools/frog-preview/：浏览器里预览奶蛙动效与命中区域（不占真机）。
        // v2.4.0 = 时光回忆（本地相册回忆）：
        //          ① 新增「相册索引」：只读 MediaStore 元数据，**不复制任何原图**
        //             （data/MediaAsset.kt + MediaAssetDao.kt，Room 升到 v5，
        //              迁移只建新表、不碰旧表）；
        //          ② 三态授权（完整 / 部分 / 拒绝）：部分授权下查不到 ≠ 已删除，
        //             扫描器在这种状态下**不做删除判定**（system/MediaPermissions.kt）；
        //          ③ 增量同步按 (volume, mediaStoreId) 比对，重复扫描幂等
        //             （system/MediaScanner.kt）；
        //          ④ 新页「时光回忆」：时间线 / 那年今日 / 往年回顾 三种看法，
        //             年轮页下半区加入口卡（缩略图条 + 张数）。
        //          ⑤ 缩略图自建 LruCache + 并发闸门，不引第三方图片库。
        // v2.4.1 = 时光回忆补完 + 相册改版：
        //          ① 时间线从三列小格改成"一天一条"（1 大 / 2 并排 / 1 大 2 小 + 还有 N 张）；
        //          ② 那年今日改成"一年一张大卡片"（去年的今天 / N 年前的今天 + 4:3 大图）；
        //          ③ 入口卡提到年轮页最上面（原来要滚两三屏才看见）；
        //          ④ 缩略图并发 3→4、大图 720px 解码；
        //          ⑤ 【计划书 3.1】断点续扫：每卷每类各记一个 `_ID` 游标（新增
        //             logic/MediaCursorBook.kt），进程被杀后接着扫；续扫的卷
        //             **不许做删除/隐藏判定**（MediaSyncPolicy 增加 startedFresh 参数）；
        //          ⑥ 【计划书 5.4】补上 (mediaType, sortMs) 组合索引；
        //          ⑦ Room 升 v6，迁移只有一条 CREATE INDEX + 一条 ADD COLUMN；
        //          ⑧ 智询默认回到纯文字（带一次性迁移，见 SettingsStore）。
        // v2.4.2 = 语言（第一批）：
        //          ① 引入 strings.xml 资源体系（中文为默认），相册模块「整块」抽完：
        //             页面标题/三个选项卡/扫描状态与结果/空态/授权门/重建确认/看图页/年轮入口卡；
        //          ② 新增 res/values-en 英文对照，同一批 key 全覆盖；
        //          ③ 日期/年份/月份标题改为**按 locale 格式化**（MediaDate 三个函数 + 回归单测）；
        //          ④ AndroidManifest 加 localeConfig、supportsRtl 改 true（为阿拉伯语铺路）。
        // v2.4.7 = 六项改进 + VEYRA 并入：
        //          ① 语言改应用内切换（LangPref + 底部面板），并清掉 v2.4.6 遗留的 bo-CN；
        //          ② 折叠组露出半截 + 渐隐（PeekBox / PeekRowBox）；
        //          ③ 徽章墙横排 + 右渐隐；关于页功能介绍改手风琴；
        //          ④ 时间选择换自绘滚轮面板（TimeWheelSheet，两处调用点）；
        //          ⑤ 相册改名「时光馆」，并入 VEYRA 的收藏集（Room v7，两张表）；
        //          ⑥ 收藏集只存 (volume, mediaStoreId)，重建索引不丢盒子。
        versionCode = 48
        versionName = "2.4.7"
        vectorDrawables { useSupportLibrary = true }
    }

    buildTypes {
        release {
            // v2.4.5：开启 R8 代码压缩 + 无用资源清理，APK 103MB → 92MB
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            // 用 debug 签名，方便直接安装；零基础用户不必配签名文件
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
        isCoreLibraryDesugaringEnabled = true
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    packaging {
        resources { excludes += "/META-INF/{AL2.0,LGPL2.1}" }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    // viewModel() 这个 Compose 函数来自 lifecycle-viewmodel-compose。
    // 之前是靠 navigation-compose 传递引入的，移除 navigation 后必须显式声明。
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.activity:activity-compose:1.9.3")

    val composeBom = platform("androidx.compose:compose-bom:2024.10.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    // 说明：页面切换是手写的 Tab 枚举 + AnimatedContent，没用到 navigation-compose，
    // 故不引入该依赖（少一个库，APK 更小、启动更快）。

    implementation("androidx.room:room-runtime:2.6.1")
    implementation("androidx.room:room-ktx:2.6.1")
    ksp("androidx.room:room-compiler:2.6.1")

    implementation("androidx.datastore:datastore-preferences:1.1.1")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("androidx.exifinterface:exifinterface:1.3.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

    // 智询（AI 对话）：OkHttp 负责 HTTP + SSE 流式读取，org.json 解析响应
    implementation("com.squareup.okhttp3:okhttp:4.12.0")

    // ─────────────────────────────────────────────────────────────────────
    // 应用锁（指纹 / 人脸 / 锁屏密码）。
    //
    // 【为什么必须引这个库 —— 不要删】
    // 系统自带的 android.hardware.biometrics.BiometricPrompt 是编不过的：
    // 它的错误码常量（ERROR_USER_CANCELED 等）是 @hide、三参构造器也不是
    // 公开 API，而它在 API 26 上根本不存在。用系统类就必须自己写
    // FingerprintManager + KeyguardManager 的多级回退，且覆盖不了厂商差异。
    //
    // androidx.biometric 是 Google 官方封装（约 40KB），一次给到：
    // 全 API 级别统一入口 + 指纹/人脸/屏下指纹的厂商适配 + "生物识别或密码"混合验证。
    // 它在国产 ROM 上的适配质量是自写代码给不了的。
    //
    // 注：它内部依赖 androidx.fragment，因此 MainActivity 的基类必须是
    // FragmentActivity（而非 ComponentActivity）—— 改基类时别改回去。
    // ─────────────────────────────────────────────────────────────────────
    implementation("androidx.biometric:biometric:1.1.0")

    // biometric 1.1.0 传递依赖的是 fragment 1.2.5，那个版本太老：
    // MainActivity 改成 FragmentActivity 之后，ActivityResult API（通知权限申请、
    // 文件选择器）会被 lint 判定为致命错误 —— 1.3.0 之前的 FragmentActivity
    // 不会正确调用 super.onRequestPermissionsResult()，回调会丢。
    // 所以显式把它顶到新版。别删这一行。
    implementation("androidx.fragment:fragment-ktx:1.8.5")

    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.3")

    // ─────────────────────────────────────────────────────────────────────
    // JVM 单元测试（src/test）。只测纯函数：Calc / QuestionPicker / FormMapper /
    // MarkdownExporter / NotifyTexts —— 这些算错了会直接把错数据写进库再喂给 AI。
    //
    // 注意 testImplementation 不会打进 APK，对安装包体积零影响。
    // 另：这些测试刻意不碰 org.json（Android 的实现是空壳，JVM 里跑会抛
    // "not mocked"）。真要测 org.json 就得引 Robolectric，代价大于收益。
    // ─────────────────────────────────────────────────────────────────────
    testImplementation("junit:junit:4.13.2")

    debugImplementation("androidx.compose.ui:ui-tooling")
}
