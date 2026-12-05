plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.rabbitc.subway"
    compileSdk = 35
    buildToolsVersion = "35.0.1"

    defaultConfig {
        applicationId = "com.rabbitc.subway"
        minSdk = 31
        targetSdk = 35
        versionCode = 255
        versionName = "1.2.10"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    flavorDimensions += listOf("edition")
    productFlavors {
        // full：五城数据 + 离线底图瓦片 + ML Kit 中文 OCR（约 81 MB）
        create("full") {
            dimension = "edition"
            versionNameSuffix = "-full"
        }
        // lite：去 OCR，保留底图（约 37 MB）
        create("lite") {
            dimension = "edition"
            versionNameSuffix = "-lite"
        }
        // tiny：再去底图瓦片，还剩线路数据本身（约 8 MB）
        create("tiny") {
            dimension = "edition"
            versionNameSuffix = "-tiny"
        }
        // ocr：要 OCR 不要底图瓦片。给「只想拍 JD 截图解析、不在乎离线地图」的人用，
        // 比 full 少 30 MB 瓦片；数据（五城 JSON）仍然完整，地图退化成空白底。
        create("ocr") {
            dimension = "edition"
            versionNameSuffix = "-ocr"
        }
    }

    sourceSets {
        // 底图瓦片有 30 MB、2495 个文件，放在 src/tiles 而不是 main/assets：
        // 只有 full / lite 把它当资源目录，tiny 因此天然不带瓦片。
        // 运行时靠 map.js 的兜底发现「JSON 写着 basemap 但没有图」，自动关底图。
        getByName("full").assets.srcDir("src/tiles")
        getByName("lite").assets.srcDir("src/tiles")
        // tiny 复用 lite 的无 OCR 实现与资源，不复制第二份
        getByName("tiny") {
            java.srcDirs("src/tiny/java", "src/lite/java")
            res.srcDirs("src/tiny/res", "src/lite/res")
        }
        // ocr 直接复用 full 的 JdOcrProvider（那里面才是 ML Kit 调用），
        // 但**不**引入 src/tiles，所以底图瓦片不会被塞进包里
        getByName("ocr") {
            java.srcDirs("src/full/java")
        }
    }

    // release 用本机的调试签名库签。
    // 理由：这个应用不上架商店，之前装过的包（含上面那些 release）都是 debug 签名；
    // 换成一把新 key 会出现「签名冲突装不上，必须卸载重装」，而卸载会连本地数据一起清掉。
    // 代价是这个 key 绑在机器上：换电脑发布，要把 ~/.android/debug.keystore 一起带走。
    signingConfigs {
        create("edition") {
            val debugStore = File(System.getProperty("user.home"), ".android/debug.keystore")
            if (debugStore.exists()) {
                storeFile = debugStore
                storePassword = "android"
                keyAlias = "androiddebugkey"
                keyPassword = "android"
            }
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("edition")
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    sourceSets {
        getByName("main") {
            assets {
                srcDirs("src\\main\\assets", "src\\main\\assets")
            }
        }
    }
    // AI 真实调用测试：把 shell/env 的 key 透传给 test JVM（daemon 不继承新 shell 的 env）
    tasks.withType<Test>().configureEach {
        val key = System.getenv("DEEPSEEK_API_KEY") ?: System.getProperty("DEEPSEEK_API_KEY") ?: ""
        systemProperty("DEEPSEEK_API_KEY", key)
        environment("DEEPSEEK_API_KEY", key)
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_11)
    }
}

dependencies {
    implementation(libs.gson)
    implementation(libs.appcompat)
    implementation(libs.material)
    implementation(libs.activity)
    implementation(libs.constraintlayout)
    implementation(libs.cardview)
    implementation(libs.recyclerview)
    // 求职助手（JD 解析 / 评分 / AI 招呼语与简历）
    implementation(libs.coroutines.android)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)
    // ML Kit 中文 OCR 模型 ~20MB，仅 full 版打包；lite 版走 createJdOcr() 返回 null 降级为文本粘贴
    "fullImplementation"(libs.mlkit.text.chinese)
    // ocr 版同样需要 OCR 模型，只是不带地图瓦片
    "ocrImplementation"(libs.mlkit.text.chinese)
    testImplementation(libs.junit)
    androidTestImplementation(libs.ext.junit)
    androidTestImplementation(libs.espresso.core)
}

