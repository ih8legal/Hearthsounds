import org.jetbrains.kotlin.gradle.ExperimentalWasmDsl

// What the Android app and the website have in common.
plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.multiplatform.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

kotlin {
    jvmToolchain(21)

    androidLibrary {
        namespace = "io.github.ih8legal.hearthsounds.shared"
        compileSdk {
            version =
                release(37) {
                    minorApiLevel = 1
                }
        }
        minSdk = 30
        androidResources { enable = true }
    }

    @OptIn(ExperimentalWasmDsl::class)
    wasmJs {
        browser()
    }

    sourceSets {
        androidMain.dependencies {\n            implementation(libs.okhttp)\n        }\n\n        commonMain.dependencies {
            api(libs.multiplatform.ui)
            api(libs.multiplatform.foundation)
            api(libs.multiplatform.material3)
            api(libs.multiplatform.resources)
            api(libs.kotlinx.coroutines.core)
            api(libs.kotlinx.serialization.json)
        }
    }
}

compose.resources {
    publicResClass = true
    packageOfResClass = "io.github.ih8legal.hearthsounds.resources"
}
