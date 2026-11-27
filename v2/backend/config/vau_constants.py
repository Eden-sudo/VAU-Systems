# config/vau_constants.py
import os
import numpy as np

# 0. Plataforma: Jetson (memoria unificada) o PC con GPU NVIDIA (dGPU)
IS_JETSON = os.path.exists("/etc/nv_tegra_release")
# En dGPU, pyds.get_nvds_buf_surface solo puede leer buffers en memoria CUDA unificada (3);
# en Jetson se conserva el valor por defecto (0).
NVBUF_MEM_TYPE = 0 if IS_JETSON else 3

# ==========================================
#  FUENTE ÚNICA DE VERDAD (SINGLE SOURCE)
# ==========================================

# 1. Dimensiones Físicas del Hardware y Video
CAMERAS = 4
FRAMES = 10
WIDTH = 960  # qHD - Reducido para salvar VRAM
HEIGHT = 540 # qHD
CHANNELS = 3

# 2. Requisitos estrictos de IA
YOLO_SIZE = 640 # YOLOv8 exige tensores cuadrados

# 3. Memoria Compartida POSIX (HAL)
SHM_NAME = "vau_ring_buffer"
MATRIX_SHAPE = (CAMERAS, FRAMES, HEIGHT, WIDTH, CHANNELS)
MATRIX_DTYPE = np.uint8
MATRIX_BYTES = int(np.prod(MATRIX_SHAPE))

# 4. Puertos de Comunicación ZeroMQ
PORT_FRAMES = "5555"
PORT_ALERTS = "5557"
PORT_REPORTS = "5558"
