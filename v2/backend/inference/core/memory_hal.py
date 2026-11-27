import sys
import numpy as np
from multiprocessing import shared_memory
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.vau_constants import CAMERAS, FRAMES, WIDTH, HEIGHT, CHANNELS, SHM_NAME, MATRIX_SHAPE, MATRIX_BYTES

class GestorMemoriaHAL:
    def __init__(self, config):
        print("\n[BUS-MEMORIA] ----------------------------------------------------")
        print(f"[BUS-MEMORIA] Solicitando reserva POSIX UMA para {CAMERAS} cámaras.")
        print(f"[BUS-MEMORIA] Topología: {FRAMES} frames cíclicos | Res: {WIDTH}x{HEIGHT}")
        
        self.num_cameras = CAMERAS
        self.num_frames = FRAMES
        self.width = WIDTH
        self.height = HEIGHT
        self.channels = CHANNELS
        
        try:
            try:
                zombie = shared_memory.SharedMemory(name=SHM_NAME)
                zombie.unlink()
                print(f"[BUS-MEMORIA] Advertencia: Bloque anterior {SHM_NAME} destruido.")
            except FileNotFoundError:
                pass
                
            self.shm = shared_memory.SharedMemory(create=True, size=MATRIX_BYTES, name=SHM_NAME)
            self.buffer_matrix = np.ndarray(MATRIX_SHAPE, dtype=np.uint8, buffer=self.shm.buf)
            self.buffer_matrix.fill(0) 
            
            self.cpu_buffers = self.buffer_matrix
            print(f"[BUS-MEMORIA] ÉXITO: Bloque maestro montado en RAM física ({MATRIX_BYTES / (1024**2):.1f} MB).")
            print("[BUS-MEMORIA] ----------------------------------------------------\n")
            
        except Exception as e:
            print(f"[!] Error crítico al inicializar el Bus de Memoria: {e}")
            sys.exit(1)

    def liberar_memoria(self):
        print("\n[BUS-MEMORIA] Iniciando protocolo de desmontaje POSIX...")
        try:
            self.shm.close()
            self.shm.unlink()
            print(f"[BUS-MEMORIA] Bloque '{SHM_NAME}' destruido. VRAM devuelta al OS.")
        except Exception as e:
            print(f"[BUS-MEMORIA] Ignorando fallo de desmontaje: {e}")
