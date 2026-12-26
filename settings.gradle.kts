pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    // The website's build adds places of its own to get Node and other tools from, so projects have to be allowed to.
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "hearthsounds"
include(":app", ":shared", ":web")
