import sys
import os
import json
import time
import numpy as np
import tensorrt as trt
import pycuda.driver as cuda
import pycuda.autoinit
import zmq
import cv2
from multiprocessing import shared_memory

# --- CORRECCIÓN DE RUTAS ---
DIRECTORIO_NODES = os.path.dirname(os.path.abspath(__file__))
DIRECTORIO_INFERENCE = os.path.dirname(DIRECTORIO_NODES)
RAIZ_PROYECTO = os.path.dirname(DIRECTORIO_INFERENCE)
sys.path.append(RAIZ_PROYECTO)

from config.vau_constants import SHM_NAME, MATRIX_SHAPE, MATRIX_DTYPE, HEIGHT, WIDTH, CHANNELS, YOLO_SIZE, PORT_FRAMES, PORT_ALERTS

class NodoYoloPose:
    def __init__(self, engine_path, zmq_in_port=PORT_FRAMES, zmq_out_port="5556", zmq_alert_port=PORT_ALERTS):
        print("[YOLO-POSE] Inicializando entorno de inferencia optimizado...")
        
        self.context_zmq = zmq.Context()
        self.sub_socket = self.context_zmq.socket(zmq.SUB)
        self.sub_socket.connect(f"tcp://localhost:{zmq_in_port}")
        self.sub_socket.setsockopt_string(zmq.SUBSCRIBE, "vau/frames")
        
        self.pub_socket = self.context_zmq.socket(zmq.PUB)
        self.pub_socket.bind(f"tcp://*:{zmq_out_port}")

        self.alert_socket = self.context_zmq.socket(zmq.PUB)
        self.alert_socket.connect(f"tcp://localhost:{zmq_alert_port}")

        self.logger = trt.Logger(trt.Logger.WARNING)
        with open(engine_path, "rb") as f, trt.Runtime(self.logger) as runtime:
            self.engine = runtime.deserialize_cuda_engine(f.read())
        
        self.context = self.engine.create_execution_context()
        self.input_tensor_name = "images"
        self.output_tensor_name = "output0"
        self.context.set_input_shape(self.input_tensor_name, (1, 3, YOLO_SIZE, YOLO_SIZE))
        self.setup_buffers()
        
        # --- PARCHE ANTI-FUGA DE MEMORIA ---
        print("[YOLO-POSE] Anclando al Bus de Memoria POSIX de forma permanente...")
        self.shm_ia = None
        while self.shm_ia is None:
            try:
                self.shm_ia = shared_memory.SharedMemory(name=SHM_NAME)
                self.matriz_global = np.ndarray(MATRIX_SHAPE, dtype=MATRIX_DTYPE, buffer=self.shm_ia.buf)
                print("[YOLO-POSE] ¡Anclaje a memoria exitoso!")
            except FileNotFoundError:
                time.sleep(1) # Espera a que el Orquestador la cree
        # -----------------------------------
        
        print("[YOLO-POSE] Motor y canales de comunicación enlazados con éxito.")

    def setup_buffers(self):
        input_shape = self.context.get_tensor_shape(self.input_tensor_name)
        self.input_size = trt.volume(input_shape)
        self.input_dtype = trt.nptype(self.engine.get_tensor_dtype(self.input_tensor_name))
        self.h_input = cuda.pagelocked_empty(self.input_size, dtype=self.input_dtype)
        self.d_input = cuda.mem_alloc(self.h_input.nbytes)
        output_shape = self.context.get_tensor_shape(self.output_tensor_name)
        self.output_size = trt.volume(output_shape)
        self.output_dtype = trt.nptype(self.engine.get_tensor_dtype(self.output_tensor_name))
        self.h_output = cuda.pagelocked_empty(self.output_size, dtype=self.output_dtype)
        self.d_output = cuda.mem_alloc(self.h_output.nbytes)
        self.stream = cuda.Stream()

    def post_procesar_poses(self, output_data):
        output = output_data.reshape(56, 8400)
        esqueletos_detectados = []
        umbral_confianza = 0.45
        for i in range(8400):
            score = output[4, i] 
            if score > umbral_confianza:
                cx, cy, w, h = output[0:4, i]
                x1, y1 = int(cx - w / 2), int(cy - h / 2)
                x2, y2 = int(cx + w / 2), int(cy + h / 2)
                keypoints_raw = output[5:, i]
                keypoints = [{"x": float(keypoints_raw[k*3]), "y": float(keypoints_raw[k*3 + 1]), "confidence": float(keypoints_raw[k*3 + 2])} for k in range(17)]
                esqueletos_detectados.append({"bbox": [x1, y1, x2, y2], "score": float(score), "keypoints": keypoints})
        return esqueletos_detectados

    def procesar_loop(self):
        print("[YOLO-POSE] Escuchando bus de datos 24/7...")
        try:
            while True:
                topic, msg_bytes = self.sub_socket.recv_multipart()
                meta_frame = json.loads(msg_bytes.decode('utf-8'))
                
                idx_memoria = meta_frame["ring_buffer_index"]
                camera_id = meta_frame["camera_id"]
                timestamp = meta_frame["timestamp"]

                # --- LECTURA LIMPIA CERO-COPY ---
                frame_real = self.matriz_global[camera_id][idx_memoria]
                frame_aislado = np.copy(frame_real)

                frame_redimensionado = cv2.resize(frame_aislado, (YOLO_SIZE, YOLO_SIZE))
                frame_preprocess = frame_redimensionado.astype(np.float32) / 255.0
                frame_preprocess = np.transpose(frame_preprocess, (2, 0, 1))
                frame_preprocess = np.expand_dims(frame_preprocess, axis=0) 
                frame_preprocess = np.ascontiguousarray(frame_preprocess)
                
                np.copyto(self.h_input, frame_preprocess.ravel())
                cuda.memcpy_htod_async(self.d_input, self.h_input, self.stream)
                self.context.set_tensor_address(self.input_tensor_name, int(self.d_input))
                self.context.set_tensor_address(self.output_tensor_name, int(self.d_output))
                self.context.execute_async_v3(stream_handle=self.stream.handle)
                cuda.memcpy_dtoh_async(self.h_output, self.d_output, self.stream)
                self.stream.synchronize()

                personas = self.post_procesar_poses(self.h_output)

                payload_salida = {"camera_id": camera_id, "timestamp": timestamp, "ring_buffer_index": idx_memoria, "detections": personas}
                self.pub_socket.send_multipart([b"vau/skeletons", json.dumps(payload_salida).encode('utf-8')])

                # DISPARADOR DE PÁNICO A OLLAMA
                if len(personas) > 0:
                    payload_alerta = {
                        "camera_id": camera_id,
                        "timestamp": timestamp,
                        "ring_buffer_index": idx_memoria,
                        "trigger_node": "YOLO-PANIC",
                        "anomaly_type": f"Sujeto detectado en zona crítica ({len(personas)} individuos)."
                    }
                    self.alert_socket.send_multipart([b"vau/alerts", json.dumps(payload_alerta).encode('utf-8')])
                    time.sleep(0.1)

        except KeyboardInterrupt:
            pass
        except Exception as e:
            print(f"\n[!] Error crítico en YOLO: {e}")
        finally:
            self.limpiar_recursos()

    def limpiar_recursos(self):
        try:
            self.d_input.free()
            self.d_output.free()
            self.sub_socket.close()
            self.pub_socket.close()
            self.alert_socket.close()
            self.context_zmq.term()
            if self.shm_ia: self.shm_ia.close() # Cierre limpio al final
            print("[YOLO-POSE] Canales cerrados y VRAM liberada correctamente.")
        except:
            pass

if __name__ == "__main__":
    ruta_motor = os.path.join(RAIZ_PROYECTO, "models", "yolov8n-pose.engine")
    if os.path.exists(ruta_motor):
        nodo = NodoYoloPose(engine_path=ruta_motor)
        nodo.procesar_loop()
    else:
        print(f"[!] Error crítico: No se encontró el motor en {ruta_motor}")
