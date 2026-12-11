# Test report

Run the Python checks from the repository root.

```bat
.venv\Scripts\python -m pytest -q
```

The suite exercises authentication, refresh and logout, role authorization, private uploads, request races, matching, expiry, signed agreements, volunteer assignment, OTP handling, safe collection and receipt, analytics, recycling, complaints, backups and WebSocket notification state.

## Presentation test checklist

For an existing donor and verified NGO in the demo database, the operator can add a labeled showcase using `python -m scripts.manage demo-showcase donor@example.test ngo@example.test`. It creates five fictional donations and an approved demo pickup volunteer. Append `--volunteer-login` in a private terminal to display the generated volunteer sign-in. Repeating the seed preserves the same donation records. Use a new listing from the donor panel when you need a fresh pickup window.

| Test | Expected result |
| --- | --- |
| Sign in as the donor, sign out, then sign in as the NGO | Each account opens the correct workspace and sign-out returns to sign-in. |
| Search for **Demo** under **Discover food**. Open **Lemon rice meal boxes**. | The available listing shows quantity and pickup window. The exact address and phone are private at this stage. |
| Send **Accept donation** as the NGO, then approve the request as the donor | The NGO sees a pending request until approval. After approval, the exact pickup address and contact actions appear. The demo phone is a placeholder. Use **Copy phone number** to test the control. |
| Sign the agreement with both roles, schedule pickup, and assign the demo volunteer | Pickup scheduling becomes available after both signatures. The assigned volunteer sees the task. |
| Accept the volunteer task and collect using the donor’s pickup code | A wrong code is rejected. A valid code permits one collection. The volunteer can then record delivery. |
| Open **Demo · Idli and sambar packs** as the NGO and choose **Confirm receipt** | The listing moves from Delivered to Completed. Completed servings and kilograms increase in **Impact analytics**. |
| Try publishing a new donation before accepting the food safety agreement | Publication is blocked. The draft stays available for editing. |
| Open **Donation map** and try **Choose on map** on a donor form | Street tiles display when available. The coordinate grid and manual pickup fields remain usable when tiles fail. |

Run Android tests and assemble the APK from `android/` with `gradlew.bat assembleDebug testDebugUnitTest`. Run the Windows tests from `windows/` with `mvn test`. The optional JavaFX WebView test takes `FB_JAVAFX_TEST_URL`, `FB_JAVAFX_TEST_EMAIL` and `FB_JAVAFX_TEST_PASSWORD` from the environment for a local demo server. The Edge browser check can be run with `python tests/end_to_end/browser_smoke.py http://127.0.0.1:8000` against demo mode.

## Results on 10 December 2026

| Check | Observed result |
| --- | --- |
| Windows setup | setup.bat completed in a fresh virtual environment using Python 3.15 and initialized SQLite. |
| Python | 10 Pytest checks passed, including the unavailable-email response, SMTP authentication and one-time link delivery with a mock transport, password hash persistence, required donor safety agreement, concurrent NGO allocation, full donation completion, private receipts, recycling and notifications. |
| Database restore | The operator command restored a separate test database from a backup and recorded a restoration audit event. |
| Microsoft Edge | All four demo roles signed in and signed out from their panels. Show and Hide toggled the password field, and the recovery screen reported that email was unavailable on the test server. The donation form stayed on Review when the donor skipped the food safety agreement. Navigation, chart rendering, map fallback, themes and all three languages passed. Layout checked at 1440 px and 390 px. |
| JavaFX | 3 JUnit checks passed, including local WebView launch, shared Chart.js and Leaflet loading, sign-in, dashboard, chart rendering and sign-out. |
| Windows package | JPackage generated the MSI with its bundled JavaFX runtime. Administrative extraction recovered FoodBridge.exe and the packaged runtime. |
| Android Gradle | The debug APK assembled and 2 JUnit tests passed. |
| Android API 35 emulator | APK installed, connected over 10.0.2.2, loaded the local frontend, signed in, opened the donation wizard, rendered charts and signed out. |

The package files are in dist/. The Android package uses debug signing, and the MSI is unsigned. Physical-device tests for camera capture, GPS access, media permissions and downloads remain pending. The Python suite produced a Starlette TestClient deprecation warning for its httpx transport. No check failed in the final suite.

The automated browser and WebView smoke tests exercise the shared UI. The Python suite exercises the full workflow, including the multirole handoff and the pickup code.

Verified the operator recovery command against an isolated demo database. A separate Edge test submitted the recovery form, received its email at a local SMTP relay, used the link to set a new password, and signed in. The form also stays available when SMTP is unconfigured and displays the delivery error after submission. Live Gmail delivery requires local sender credentials and remains unverified.

On 11 December 2026, Edge verified that a rejected OpenStreetMap response with an image body switches to a coordinate grid and that the pickup form can still select coordinates. Reopening the map rendered successful tile responses. An isolated receiver test covered pending NGO verification, a verified NGO’s acceptance request, donor approval, and the donor phone appearing after approval. The Android APK and Windows MSI were rebuilt and their native unit tests passed.
