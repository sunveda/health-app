// Robolectric 4.16.1 DefaultSdkProvider uses the API 35 preinstrumented image
// for these @Config tests and the highest supported image for compile resources.
// Keep them in a separate configuration, never on an app or test classpath.
fun androidImage(version: String) = configurations.detachedConfiguration(
    dependencies.create("org.robolectric:android-all-instrumented:$version@jar")
).apply {
    isTransitive = false
}

// Resolve each version separately so conflict resolution keeps both on JDK 21+.
val testImage = androidImage("15-robolectric-13954326-i7")
val compileImage = if (JavaVersion.current().isCompatibleWith(JavaVersion.VERSION_21)) {
    androidImage("16-robolectric-13921718-i7")
} else null

val imageDirectory = layout.buildDirectory.dir("robolectric-images")
val prepareRobolectricImages = tasks.register<Sync>("prepareRobolectricImages") {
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
