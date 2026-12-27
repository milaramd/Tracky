import java.util.Properties

plugins { id("com.android.application") }

// The version lives in the server's Cargo.toml: 1.2.0 shows as 1.2, code 10200
val version = Regex("""(?m)^version = "(\d+)\.(\d+)\.(\d+)"""").find(rootProject.file("../Cargo.toml").readText())!!.groupValues.drop(1).map { it.toInt() }
val shown = version.joinToString(".").removeSuffix(".0")

// -Pabi=arm64-v8a,x86_64 to build for an emulator too
val abis = (findProperty("abi") as String? ?: "arm64-v8a").split(",")
val signing = Properties().apply { rootProject.file("signing.properties").takeIf { it.exists() }?.reader()?.use { load(it) } }

android {
    namespace = "dev.marcel.e46"
    compileSdk = 36
    buildToolsVersion = "36.0.0"
    defaultConfig {
        applicationId = "dev.marcel.e46"
        minSdk = 30
        targetSdk = 36
        versionCode = version[0] * 10000 + version[1] * 100 + version[2]
        versionName = shown
        manifestPlaceholders["label"] = "E46 $shown"
        ndk { abiFilters += abis }
    }
    signingConfigs {
        if (!signing.isEmpty) create("own") {
            storeFile = rootProject.file(signing.getProperty("file"))
            storePassword = signing.getProperty("password")
            keyAlias = signing.getProperty("alias")
            keyPassword = signing.getProperty("password")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.findByName("own") ?: signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies { implementation("androidx.core:core:1.16.0") }

val cargo = tasks.register<Exec>("cargo") {
    commandLine(listOf(rootProject.file("build-native.sh").path) + abis)
    environment("ANDROID_HOME", android.sdkDirectory.path)
}
tasks.named("preBuild") { dependsOn(cargo) }
