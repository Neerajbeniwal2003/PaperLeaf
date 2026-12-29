// Minimal Android library build config for the Paperleaf Quick Write AppWidget.
// Pure Java avoids any Kotlin Gradle Plugin (KGP) version coupling on AGP 8/9+.
group = "com.paperleaf.widget"
version = "1.0.0"

plugins {
    id("com.android.library")
}

android {
    namespace = "com.paperleaf.widget"
    compileSdk = flutter.compileSdkVersion

    defaultConfig {
        minSdk = 24
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
