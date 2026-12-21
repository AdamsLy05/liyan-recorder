// 依赖仓库配置（已针对中国大陆网络优化）
// 优先走阿里云 / 腾讯云镜像，官方源作为兜底，避免长时间等待或超时
pluginManagement {
    repositories {
        // --- 国内镜像 ---
        maven("https://maven.aliyun.com/repository/gradle-plugin")
        maven("https://maven.aliyun.com/repository/google")
        maven("https://maven.aliyun.com/repository/public")
        // --- 官方源兜底 ---
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        // --- 国内镜像 ---
        maven("https://maven.aliyun.com/repository/google")
        maven("https://maven.aliyun.com/repository/public")
        maven("https://maven.aliyun.com/repository/central")
        // --- 官方源兜底 ---
        google()
        mavenCentral()
    }
}

rootProject.name = "Liyan"
include(":app")
