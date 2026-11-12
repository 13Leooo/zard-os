import java.security.KeyStore
import java.security.MessageDigest

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
val fixedStorePath = providers.environmentVariable("ZARD_KEYSTORE_PATH").orNull
val fixedStorePassword = providers.environmentVariable("ZARD_KEYSTORE_PASSWORD").orNull
val expectedSigner = providers.environmentVariable("ZARD_SIGNER_SHA256").orNull
    ?.trim()?.replace(":", "")?.lowercase()
val suppliedVersionCode = providers.environmentVariable("ZARD_VERSION_CODE").orNull
val buildVersionCode = suppliedVersionCode?.toIntOrNull() ?: 2

val validateFixedSigning = tasks.register("validateFixedSigning") {
    doLast {
        val keyPath = fixedStorePath ?: error("ZARD_KEYSTORE_PATH is required. Automatic debug signing is disabled.")
        val password = fixedStorePassword ?: error("ZARD_KEYSTORE_PASSWORD is required.")
        val expected = expectedSigner ?: error("ZARD_SIGNER_SHA256 is required.")
        check(keyPath.isNotBlank() && file(keyPath).isFile) { "Fixed signing key file is missing." }
        check(password.isNotEmpty()) { "ZARD_KEYSTORE_PASSWORD is required." }
        check(expected.matches(Regex("[0-9a-f]{64}"))) {
            "ZARD_SIGNER_SHA256 must be a pinned certificate SHA-256."
        }
        check((suppliedVersionCode?.toIntOrNull() ?: 0) in 2..2_100_000_000) {
            "ZARD_VERSION_CODE must be an explicit integer from 2 to 2100000000."
        }
        val certificate = try {
            val store = KeyStore.getInstance("PKCS12")
            file(keyPath).inputStream().use { store.load(it, password.toCharArray()) }
            check(store.isKeyEntry("zard-dev"))
            store.getCertificate("zard-dev").encoded
        } catch (_: Exception) {
            throw GradleException("Cannot read fixed signing key; check the password and zard-dev alias.")
        }
        val actual = MessageDigest.getInstance("SHA-256").digest(certificate)
            .joinToString("") { "%02x".format(it.toInt() and 0xff) }
        check(actual == expected) { "Fixed signing certificate does not match ZARD_SIGNER_SHA256." }
    }
}

android {
    namespace = "dev.zard.home"
    compileSdk = 35
    defaultConfig {
        applicationId = "dev.zard.home"
        minSdk = 26
        targetSdk = 35
        versionCode = buildVersionCode
        versionName = "1.1.0"
        testInstrumentationRunner = "android.test.InstrumentationTestRunner"
    }
    signingConfigs {
        create("fixedDebug") {
            storeFile = file(fixedStorePath ?: "${layout.buildDirectory.get()}/missing-fixed-key.p12")
            storeType = "PKCS12"
            storePassword = fixedStorePassword
            keyAlias = "zard-dev"
            keyPassword = fixedStorePassword
        }
    }
    buildTypes {
        getByName("debug") { signingConfig = signingConfigs.getByName("fixedDebug") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
dependencies {
    implementation("androidx.webkit:webkit:1.12.1")
    testImplementation("junit:junit:4.13.2")
}

// Guard both the early build and AGP's signing task; never fall back to a generated key.
tasks.configureEach {
    if (name == "preDebugBuild" || name == "validateSigningDebug") {
        dependsOn(validateFixedSigning)
    }
}
