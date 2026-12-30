import java.io.OutputStream
import java.security.DigestOutputStream
import java.security.MessageDigest
import java.util.HexFormat
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "com.sunveda.healthapp"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.sunveda.healthapp"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "0.1.0"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    sourceSets.getByName("debug").assets.srcDir("../../../packages/domain/native-samples")

    buildFeatures {
        compose = true
    }

    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
        unitTests.isIncludeAndroidResources = true
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.08.00"))
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    debugImplementation("androidx.compose.ui:ui-tooling")
    testImplementation("junit:junit:4.13.2")
    add("testDebugImplementation", "org.robolectric:robolectric:4.16.1")
    add("testDebugImplementation", "androidx.compose.ui:ui-test-junit4")
}

// Keep staging variables local. Release lint analyzes top-level Kotlin script properties.
run {
    // Robolectric 4.16.1 DefaultSdkProvider uses the API 35 preinstrumented image
    // for these @Config tests and the highest supported image for compile resources.
    // Keep them in a separate configuration, never on an app or test classpath.
    fun androidImage(version: String) = configurations.detachedConfiguration(
        dependencies.create("org.robolectric:android-all-instrumented:$version@jar")
    ).apply {
        isTransitive = false
    }

    // Resolve each version separately so conflict resolution keeps both on JDK 21+.
    val sdkVersion = "15-robolectric-13954326-i7"
    val mirror = providers.environmentVariable("RUNNER_TEMP").orNull
        ?.takeIf { providers.environmentVariable("GITHUB_ACTIONS").orNull == "true" }
        ?.let { file("$it/verified-robolectric/android-all-instrumented-$sdkVersion.jar") }
        ?.takeIf { it.isFile }
    val testImage: FileCollection = if (mirror == null) androidImage(sdkVersion) else files(mirror)
    val compileImage = if (JavaVersion.current().isCompatibleWith(JavaVersion.VERSION_21)) {
        androidImage("16-robolectric-13921718-i7")
    } else null

    // Match the native distribution resolved by Robolectric 4.16.1 on the
    // debug test runtime classpath. Warm Gradle's cache before any tests.
    val nativeRuntime = configurations.detachedConfiguration(
        dependencies.create("org.robolectric:nativeruntime-dist-compat:1.0.18")
    ).apply {
        isTransitive = false
    }

    val imageDirectory = layout.buildDirectory.dir("robolectric-images")
    val prepareRobolectricImages = tasks.register<Sync>("prepareRobolectricImages") {
        // Only the SDK images belong in Robolectric's offline directory.
        inputs.files(nativeRuntime).withPropertyName("robolectricNativeRuntime")
            .withPathSensitivity(PathSensitivity.NAME_ONLY)
        if (mirror != null) {
            doFirst {
                val digest = MessageDigest.getInstance("SHA-256")
                mirror.inputStream().use { input ->
                    input.transferTo(DigestOutputStream(OutputStream.nullOutputStream(), digest))
                }
                check(HexFormat.of().formatHex(digest.digest()) ==
                    "06c4c8602d6db7486266a982bc55834ed6dfebd62a0b88daca204139ecf142cb"
                ) { "Unexpected mirrored Robolectric image" }
            }
        }
        from(testImage)
        compileImage?.let { from(it) }
        into(imageDirectory)
    }

    tasks.withType<Test>().matching { it.name == "testDebugUnitTest" }.configureEach {
        dependsOn(prepareRobolectricImages)
        inputs.files(prepareRobolectricImages).withPropertyName("robolectricImages")
            .withPathSensitivity(PathSensitivity.RELATIVE)
        systemProperty("robolectric.offline", "true")
        systemProperty("robolectric.dependency.dir", imageDirectory.get().asFile.absolutePath)
    }
}
