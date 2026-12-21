[app]
# Nom affiché sous l'icône du téléphone: modifiez la ligne suivante
title = Prediction foot
package.name = predictionfoot
package.domain = org.prediction
source.dir = .
source.include_exts = py,png
source.exclude_patterns = test_*.py
version = 0.1
requirements = python3,kivy==2.3.0,openssl,certifi
orientation = portrait
icon.filename = %(source.dir)s/icon.png
fullscreen = 0
android.permissions = INTERNET
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
