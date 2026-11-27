# /home/nvidia/VAU_systems_2/config/vau_constants.py
import numpy as np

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
