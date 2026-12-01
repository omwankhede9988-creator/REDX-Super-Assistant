name: Build REDX APK

on:
  push:
    branches: [ main ]
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-22.04

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: 'temurin'
          java-version: '17'

      - name: Install system dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y git zip unzip python3-pip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev

      - name: Install Buildozer and Cython
        run: |
          pip install --upgrade pip
          pip install buildozer cython==0.29.36 setuptools wheel

      - name: Build Android APK
        run: |
          set +e
          rm -rf .buildozer/android/platform/build-arm64-v8a
          buildozer android debug > buildozer_full.log 2>&1
          EXIT_CODE=$?
          echo "=== BUILD EXIT CODE: $EXIT_CODE ==="
          grep -iE "error|exception|failed|no such file|not found|permission denied|clang:|ld:|caused by" buildozer_full.log | tail -n 35
          exit $EXIT_CODE

      - name: Upload APK artifact
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: REDX-Super-Assistant-APK
          path: bin/*.apk

      - name: Upload build log on failure
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: buildozer-failure-log
          path: buildozer_full.log
