"""Exercise the native runtime fallback with the cached Gradle wrapper and no Android SDK."""

import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from android_prepare_images import ANDROID, NATIVE_PATH, NATIVE_SHA256, NATIVE_VERSION


def check(root):
    # Use a file repository with metadata but no JAR, like Central after the
    # POM succeeded and the artifact request was rate limited. No network.
    artifact = "nativeruntime-dist-compat"
    module = f"org.robolectric:{artifact}"
    other = "0.0.1"
    for version in (NATIVE_VERSION, other):
        path = root / "central/org/robolectric" / artifact / version
        path.mkdir(parents=True)
        (path / f"{artifact}-{version}.pom").write_text(
            "<project><modelVersion>4.0.0</modelVersion><groupId>org.robolectric</groupId>"
            f"<artifactId>{artifact}</artifactId><version>{version}</version></project>"
        )
        if version == other:
            (path / f"{artifact}-{version}.jar").write_bytes(b"other version")
    mirror = root / "verified-robolectric" / NATIVE_PATH
    mirror.parent.mkdir(parents=True)
    mirror.write_bytes(b"synthetic runtime")
    settings = (ANDROID / "settings.gradle.kts").read_text()
    if settings.count(NATIVE_SHA256) != 1:
        raise ValueError("Expected the pinned native runtime digest in Gradle settings")
    # Change only the disposable project's pin to match our tiny test file.
    (root / "settings.gradle.kts").write_text(
        settings.replace(NATIVE_SHA256, hashlib.sha256(mirror.read_bytes()).hexdigest())
        .replace("mavenCentral()", 'maven { url = file("central").toURI() }')
        .replace("google()", "").replace("gradlePluginPortal()", "")
    )
    (root / "app").mkdir()
    (root / "app/build.gradle").write_text(f"""
configurations {{ testDebugRuntimeClasspath }}
dependencies {{ testDebugRuntimeClasspath "{module}:{NATIVE_VERSION}" }}
def stage = configurations.detachedConfiguration(dependencies.create("{module}:{NATIVE_VERSION}"))
stage.transitive = false
def other = configurations.detachedConfiguration(dependencies.create("{module}:{other}"))
tasks.register("checkRuntime") {{
    doLast {{
        def expected = rootProject.file("verified-robolectric/{NATIVE_PATH}")
        assert stage.singleFile == expected
        assert configurations.testDebugRuntimeClasspath.singleFile == expected
        assert other.singleFile.parentFile.name == "{other}"
    }}
}}
""")

    def run(ci, error=None):
        result = subprocess.run(
            [str(ANDROID / "gradlew"), "--offline", "--console=plain", ":app:checkRuntime"],
            cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180,
            env={**os.environ, "GITHUB_ACTIONS": ci, "RUNNER_TEMP": str(root)},
        )
        if error is None:
            if result.returncode:
                raise AssertionError(result.stdout)
        elif not result.returncode or error not in result.stdout:
            raise AssertionError(f"Expected Gradle to reject the fixture with {error}")

    run("false", f"Could not find {artifact}-{NATIVE_VERSION}.jar")
    run("true")
    mirror.write_bytes(b"changed after staging")
    run("true", "Unexpected mirrored Robolectric native runtime")
    print("Verified CI-only resolution, staging, debug classpath, version isolation and digest rejection.")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp).resolve())
