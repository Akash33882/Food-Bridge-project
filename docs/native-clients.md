# Android and Windows clients

The native apps host the same frontend served by Python. Start the backend before connecting. Production deployments should use a trusted HTTPS certificate. The HTTP examples below use a trusted local development network.

## Android

### Emulator

1. Install the debug APK on the emulator, or run it from Android Studio.
2. Start the backend with `start.bat demo --lan 10.0.2.2`. The listener stays on Windows loopback for this emulator alias.
3. Open Food Bridge. Under **Connection**, use `http://10.0.2.2:8000`. If using `--port 8014`, change the client address to match.
4. Sign in using the local demo credentials. The WebView uses the same account roles and session rules as the browser.

### Physical Android device

Put the PC and phone on the same trusted private Wi-Fi network. Use the computer’s private IPv4 address and run `start.bat demo --lan 192.168.1.20`, replacing the sample IP. In the app enter `http://192.168.1.20:8000`. Use that same origin from any desktop app that should share this server. Windows Firewall must allow access to the application port on the trusted network.

### Build

Open the `android/` directory in Android Studio. Use JDK 17 or later, the Gradle wrapper and Android SDK Platform 35. The debug variant supports private HTTP addresses and uses Android’s debug signing. Release builds require HTTPS and your own signing key.

```bat
cd android
gradlew.bat assembleDebug testDebugUnitTest
```

The build places the APK in `app/build/outputs/apk/debug/`. The app uses Android’s native picker and camera intent where available, native download manager and back navigation. Android 13 or later requires notification permission for foreground local update notices. Some HTTP development origins do not qualify for geolocation in WebView. Use the map or manual address fields in that case. Camera capture through the picker is available on Android 10 or later when a camera handler is installed. Refer to the [Android SDK tool documentation](https://developer.android.com/tools) and the [Android Gradle plugin compatibility documentation](https://developer.android.com/build/releases/about-agp).

## Windows

Install `dist/FoodBridge-1.0.0.msi` if available. Start the backend, then launch **FoodBridge** from the Start menu. The default address is `http://127.0.0.1:8000`. Use **Connection settings** to change it. Use Alt+Left for back, Ctrl+R to reload, and Ctrl+, for connection settings. The app has a native upload chooser and a Save dialog for server-generated downloads.

To build from source, install a Windows x64 JDK 21, Maven, and WiX 3.14.1 for MSI or EXE packaging. Put the tools on PATH. Maven resolves the JavaFX dependencies on the first build.

```bat
cd windows
mvn clean package javafx:jlink
package.bat msi
```

Use `package.bat app-image` for a portable runtime image that does not require WiX. Use `mvn javafx:run` for development. See the [JavaFX 21 documentation](https://docs.oracle.com/en/java/java-components/javafx/21/) and [WiX releases](https://github.com/wixtoolset/wix3/releases/tag/wix3141rtm).

## Network troubleshooting

Use the exact configured origin, including the port. Reopen **Connection** if a prior network has changed. An offline screen can appear if the device cannot reach the local Python server. Online maps and external OpenStreetMap navigation require internet access. The card list, manual locations and other core features continue to use the local backend.
