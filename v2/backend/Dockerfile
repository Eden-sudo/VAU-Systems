# VAU-Systems v2 on an x86 PC with an NVIDIA GPU (DeepStream dGPU).
# On the Jetson the same code runs natively with JetPack 6 / DeepStream 7.x.
FROM nvcr.io/nvidia/deepstream:7.1-triton-multiarch

# Versions tested in November 2026 (TensorRT bindings must match the container's TensorRT 10.3).
RUN pip install --no-cache-dir \
      pyzmq==27.3.0 numpy==2.2.6 opencv-python-headless==5.1.0.95 fastapi==0.162.5 uvicorn==0.54.0 websockets==16.1.1 \
      requests==2.34.2 PyYAML==6.0.2 pycuda==2026.1 tensorrt-cu12==10.3.0 \
      https://github.com/NVIDIA-AI-IOT/deepstream_python_apps/releases/download/v1.2.0/pyds-1.2.0-cp310-cp310-linux_x86_64.whl

WORKDIR /vau
ENV VAU_NO_TUNNEL=1 TERM=xterm
CMD ["./vau_launcher.sh"]
