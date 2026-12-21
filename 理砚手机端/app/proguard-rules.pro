# ============================================================
# 理砚 · R8 / ProGuard 规则（v2.4.5 起 release 开启压缩）
#
# 原则：AGP 默认的 proguard-android-optimize.txt 已覆盖 AndroidX / Compose
# 的通用规则，这里只补「按类名反射实例化」与「序列化数据结构」两处，
# 其余交给 R8 自行裁剪，才能拿到 103MB → 92MB 的体积收益。
# ============================================================

# --- Room 生成的实现类通过反射/注解处理器引用，保留必要信息 ---
-keep class * extends androidx.room.RoomDatabase
-dontwarn androidx.room.paging.**
-keep class com.myai.daily.data.MyAiDatabase_Impl { *; }
-keep class com.myai.daily.data.**Dao_Impl { *; }

# --- WorkManager：Worker 按类名在运行时实例化，类名不能被混淆 ---
-keep class * extends androidx.work.CoroutineWorker
-keep class * extends androidx.work.Worker
-keep class com.myai.daily.system.ReminderWorker { *; }

# --- Kotlin 协程 / 序列化的签名与注解 ---
-keepattributes *Annotation*, InnerClasses, Signature, SourceFile, LineNumberTable
-dontwarn kotlinx.**

# --- 崩溃日志要能看懂：保留行号与源文件名 ---
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
