@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (set "FB_PACKAGE_TYPE=exe") else (set "FB_PACKAGE_TYPE=%~1")
call mvn clean package javafx:jlink
if errorlevel 1 exit /b 1
if not exist "..\dist" mkdir "..\dist"
if /i "%FB_PACKAGE_TYPE%"=="app-image" (
  jpackage --type app-image --name FoodBridge --dest "..\dist" --module org.foodbridge.desktop/org.foodbridge.desktop.FoodBridge --runtime-image "target\foodbridge-runtime" --icon "src\main\resources\foodbridge.ico" --app-version 1.0.0
) else (
  jpackage --type "%FB_PACKAGE_TYPE%" --name FoodBridge --dest "..\dist" --module org.foodbridge.desktop/org.foodbridge.desktop.FoodBridge --runtime-image "target\foodbridge-runtime" --icon "src\main\resources\foodbridge.ico" --app-version 1.0.0 --win-shortcut --win-menu --win-per-user-install
)
exit /b %errorlevel%
