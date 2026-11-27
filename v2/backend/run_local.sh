#!/bin/bash
# Run VAU-Systems v2 on a PC with an NVIDIA GPU, in one command.
# Needs: Docker + NVIDIA Container Toolkit, Ollama on the host, 1-4 .mp4 clips in datasets_test/.
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"
IMAGE=vau-v2:local

ls datasets_test/*.mp4 > /dev/null 2>&1 || { echo "[!] Put .mp4 clips (H.264/H.265) in datasets_test/ first."; exit 1; }
command -v ollama > /dev/null || { echo "[!] Ollama is not installed on the host."; exit 1; }
ollama list | grep -q '^moondream' || ollama pull moondream

docker build -t "$IMAGE" .

if [ ! -f models/yolov8n-pose.onnx ]; then
    echo "[+] Exporting YOLOv8n-pose to ONNX (CPU, one time)..."
    docker run --rm -v "$PWD/models:/m" -w /m python:3.11-slim sh -c \
        "apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0 > /dev/null && \
         pip install -q --extra-index-url https://download.pytorch.org/whl/cpu torch ultralytics onnx onnxslim && \
         yolo export model=yolov8n-pose.pt format=onnx imgsz=640 && rm -f yolov8n-pose.pt"
fi
if [ ! -f models/yolov8n-pose.engine ]; then
    echo "[+] Building the TensorRT engine for this GPU (one time)..."
    docker run --rm --gpus all -v "$PWD:/vau" "$IMAGE" \
        trtexec --onnx=models/yolov8n-pose.onnx --saveEngine=models/yolov8n-pose.engine --fp16 > /dev/null
fi

echo "[+] Starting VAU-Systems. Dashboard: http://127.0.0.1:8000  (Ctrl+C to stop)"
exec docker run --rm $([ -t 0 ] && echo -it) --name vau-v2-run --gpus all --network host --ipc host \
    -e NVIDIA_DRIVER_CAPABILITIES=all -v "$PWD:/vau" "$IMAGE"
