#!/usr/bin/env bash
# Fetches the MediaPipe face landmark model (Apache-2.0) into models/.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models
curl -fsSLo models/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
echo "models/face_landmarker.task ready"
