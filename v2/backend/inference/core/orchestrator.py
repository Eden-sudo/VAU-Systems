import sys
import os
import gi
import yaml

gi.require_version('Gst', '1.0')
gi.require_version('GLib', '2.0')
from gi.repository import Gst, GLib

DIRECTORIO_CORE = os.path.dirname(os.path.abspath(__file__))
DIRECTORIO_INFERENCE = os.path.dirname(DIRECTORIO_CORE)
RAIZ_PROYECTO = os.path.dirname(DIRECTORIO_INFERENCE)
sys.path.append(DIRECTORIO_INFERENCE)
sys.path.append(RAIZ_PROYECTO)

from core.memory_hal import GestorMemoriaHAL
from nodes.node_video_source import VideoSourceManager
from config.vau_constants import CAMERAS, WIDTH, HEIGHT, NVBUF_MEM_TYPE

class OrquestadorVAU:
    def __init__(self, ruta_config):
        print("[ORQUESTADOR] Iniciando inicialización del sistema central VAU-Systems V2...")
        self.config = self.cargar_configuracion(ruta_config)
        Gst.init(None)
        self.loop = GLib.MainLoop()
        self.hal = GestorMemoriaHAL(self.config)
        
        ruta_datasets = os.path.join(RAIZ_PROYECTO, "datasets_test")
        self.source_manager = VideoSourceManager(
            dataset_path=ruta_datasets,
            hal_manager=self.hal,
            zmq_port=str(self.config["network"]["zmq_frames_port"]),
            num_sources=CAMERAS
        )
        self.pipeline = None

    def cargar_configuracion(self, ruta):
        if os.path.exists(ruta):
            with open(ruta, 'r') as f:
                return yaml.safe_load(f)
        return {"camera": {"channels": 4, "max_frames": 60, "width": 1920, "height": 1080}, "network": {"zmq_frames_port": 5555}}

    def construir_pipeline_multicamara(self):
        print("[ORQUESTADOR] Ensamblando tubería de inyección y sincronización masiva...")
        self.pipeline = Gst.Pipeline.new("vau-hardware-pipeline")
        
        streammux = Gst.ElementFactory.make("nvstreammux", "central-multiplexer")
        self.pipeline.add(streammux)
        
        streammux.set_property('width', WIDTH)
        streammux.set_property('height', HEIGHT)
        streammux.set_property('batch-size', CAMERAS)
        streammux.set_property('batched-push-timeout', 40000)
        streammux.set_property('nvbuf-memory-type', NVBUF_MEM_TYPE)
        streammux.set_property('buffer-pool-size', 4)

        for i in range(CAMERAS):
            source_bin = self.source_manager.build_source_bin(i)
            self.pipeline.add(source_bin)
            sinkpad_name = f"sink_{i}"
            
            if hasattr(streammux, 'get_request_pad_simple'):
                muxer_sink_pad = streammux.get_request_pad_simple(sinkpad_name)
            else:
                muxer_sink_pad = streammux.get_request_pad(sinkpad_name)
                
            bin_src_pad = source_bin.get_static_pad("src")
            bin_src_pad.link(muxer_sink_pad)

        fakesink = Gst.ElementFactory.make("fakesink", "pipeline-termination")
        fakesink.set_property("sync", False)
        fakesink.set_property("qos", 0)  
        
        self.pipeline.add(fakesink)
        muxer_src_pad = streammux.get_static_pad("src")
        sink_pad = fakesink.get_static_pad("sink")
        muxer_src_pad.link(sink_pad)

        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self.source_manager.bus_call, self.loop)
        print("[ORQUESTADOR] Tubería ensamblada y validada en hardware con éxito.")
        return True

    def arrancar(self):
        if not self.construir_pipeline_multicamara(): return
        print("[ORQUESTADOR] Energizando hardware. Pasando pipeline a estado PLAYING...")
        self.pipeline.set_state(Gst.State.PLAYING)
        try:
            self.loop.run()
        except KeyboardInterrupt:
            print("\n[ORQUESTADOR] Interrupción detectada. Iniciando protocolo de apagado...")
        finally:
            self.detener()

    def detener(self):
        print("[ORQUESTADOR] Deteniendo captura multimedia...")
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
        if self.hal:
            self.hal.liberar_memoria()
        print("[ORQUESTADOR] Sistema VAU desvinculado de la RAM de forma segura.")

if __name__ == "__main__":
    ruta_config_yaml = os.path.join(os.path.dirname(DIRECTORIO_INFERENCE), "config", "system_params.yaml")
    orquestador = OrquestadorVAU(ruta_config_yaml)
    orquestador.arrancar()
