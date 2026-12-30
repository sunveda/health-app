import java.io.OutputStream
import java.security.DigestOutputStream
import java.security.MessageDigest
import java.util.HexFormat
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        // A verified fallback must serve both staging and the debug test classpath.
        val runner = providers.environmentVariable("RUNNER_TEMP").orNull
        if (!runner.isNullOrBlank() && providers.environmentVariable("GITHUB_ACTIONS").orNull == "true") {
            val root = file("$runner/verified-robolectric")
            val version = "1.0.18"
            val moduleName = "nativeruntime-dist-compat"
            val jar = root.resolve("org/robolectric/$moduleName/$version/$moduleName-$version.jar")
            if (jar.isFile) {
                val digest = MessageDigest.getInstance("SHA-256")
                jar.inputStream().use { input ->
                    input.transferTo(DigestOutputStream(OutputStream.nullOutputStream(), digest))
                }
                check(HexFormat.of().formatHex(digest.digest()) ==
                    "a6c34d92c990754e5aee076032a36f8e38fcacb5eb878ebe0a324509f3864eef"
                ) { "Unexpected mirrored Robolectric native runtime" }
                // A remote POM can otherwise win over the artifact-only mirror and
                // send both staging and the debug test classpath back to the failed URL.
                exclusiveContent {
                    forRepository {
                        maven {
                            url = root.toURI()
                            metadataSources { artifact() }
                        }
                    }
                    filter { includeVersion("org.robolectric", moduleName, version) }
                }
            }
        }
        google()
        mavenCentral()
    }
}

rootProject.name = "HealthAppAndroid"
include(":app")
