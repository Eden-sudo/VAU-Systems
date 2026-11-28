import os
import random
import time
import json
import zmq
import cv2  
import numpy as np
import threading  
import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst, GObject, GLib
import pyds 
from multiprocessing import resource_tracker

import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.vau_constants import WIDTH, HEIGHT, NVBUF_MEM_TYPE

class VideoSourceManager:
    def __init__(self, dataset_path, hal_manager, zmq_port="5555", num_sources=4):
        self.dataset_path = dataset_path
        self.num_sources = num_sources
        self.video_files = sorted(os.path.join(dataset_path, f) for f in os.listdir(dataset_path) if f.endswith('.mp4'))
        self.hal = hal_manager
        self.ring_indexes = {i: 0 for i in range(num_sources)} 
        self.lock = threading.Lock()
        self.last_frame_time = {}
        self.frames_procesados = {i: 0 for i in range(num_sources)} 
        
        self.sources = {}                                # index -> (bin, filesrc)
        self.clip_index = {i: i for i in range(num_sources)}  # camera i plays clips i, i+N, i+2N...
        self.reusable_rgba = {i: np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8) for i in range(num_sources)}
        
        try:
            resource_tracker.unregister(self.hal.shm._name, "shared_memory")
        except:
            pass

        self.context_zmq = zmq.Context()
        self.pub_socket = self.context_zmq.socket(zmq.PUB)
        self.pub_socket.bind(f"tcp://*:{zmq_port}")
        print(f"[BUS-VIDEO] Socket ZeroMQ inicializado en puerto {zmq_port}...")

    def get_random_video(self, index=None):
        # Un video distinto por cámara mientras alcancen; al azar si no se indica la cámara
        video = self.video_files[index % len(self.video_files)] if index is not None else random.choice(self.video_files)
        print(f"[BUS-VIDEO] Cargando fuente multimedia: {os.path.basename(video)}")
        return video

    def bus_call(self, bus, message, loop):
        t = message.type
        if t == Gst.MessageType.EOS:
            src = message.src
            if type(src).__name__ == 'Pipeline': pipeline = src
            elif hasattr(src, 'get_ancestor'): pipeline = src.get_ancestor(Gst.Pipeline)
            else: pipeline = src

            if pipeline and hasattr(pipeline, 'seek_simple'):
                pipeline.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT, 0)

    def eos_probe(self, pad, info, camera_index):
        # When one camera's clip ends, keep its EOS away from nvstreammux and load the next clip
        if info.get_event().type == Gst.EventType.EOS:
            GLib.idle_add(self.next_clip, camera_index)
            return Gst.PadProbeReturn.DROP
        return Gst.PadProbeReturn.OK

    def next_clip(self, camera_index):
        bin, filesrc = self.sources[camera_index]
        bin.set_state(Gst.State.NULL)
        self.clip_index[camera_index] += self.num_sources
        filesrc.set_property('location', self.get_random_video(self.clip_index[camera_index]))
        bin.sync_state_with_parent()
        return False

    def frame_extraction_probe(self, pad, info, camera_index):
        gst_buffer = info.get_buffer()
        if not gst_buffer: return Gst.PadProbeReturn.OK

        try:
            ahora = time.time()
            fps_objetivo = 15.0
            intervalo_minimo = 1.0 / fps_objetivo
            
            if camera_index not in self.last_frame_time:
                self.last_frame_time[camera_index] = ahora
            else:
                tiempo_transcurrido = ahora - self.last_frame_time[camera_index]
                tiempo_espera = intervalo_minimo - tiempo_transcurrido
                if tiempo_espera > 0: time.sleep(tiempo_espera)
                self.last_frame_time[camera_index] = time.time()

            frame_data = pyds.get_nvds_buf_surface(hash(gst_buffer), 0)
            np.copyto(self.reusable_rgba[camera_index], frame_data)
            
            # --- PARCHE DE FUGA DE MEMORIA: DEEPSTREAM PYTHON BINDING ---
            del frame_data
            
            pyds.unmap_nvds_buf_surface(hash(gst_buffer), 0)

            with self.lock:
                idx_actual = self.ring_indexes[camera_index]
                
                cv2.cvtColor(
                    self.reusable_rgba[camera_index], 
                    cv2.COLOR_RGBA2RGB, 
                    dst=self.hal.buffer_matrix[camera_index][idx_actual]
                )
                
                self.ring_indexes[camera_index] = (idx_actual + 1) % self.hal.num_frames

                payload = {
                    "camera_id": camera_index,
                    "timestamp": time.time(),
                    "ring_buffer_index": idx_actual
                }
                
                self.pub_socket.send_multipart([b"vau/frames", json.dumps(payload).encode('utf-8')])
                
                self.frames_procesados[camera_index] += 1
                if self.frames_procesados[camera_index] % 15 == 0:
                    print(f"[BUS-SYNC] CAM-{camera_index:02d} | Frame depositado index: [{idx_actual}] | Dispatch ZMQ OK")

        except Exception as e:
            if not getattr(self, "_probe_error_reported", False):
                print(f"[BUS-VIDEO] Error leyendo el frame de CAM-{camera_index:02d}: {e!r}")
                self._probe_error_reported = True
        return Gst.PadProbeReturn.OK

    def build_source_bin(self, index):
        bin = Gst.Bin.new(f"source-bin-{index}")
        filesrc = Gst.ElementFactory.make("filesrc", f"file-source-{index}")
        filesrc.set_property('location', self.get_random_video(index))
        self.sources[index] = (bin, filesrc)
        
        qtdemux = Gst.ElementFactory.make("qtdemux", f"demux-{index}")
        h264parse = Gst.ElementFactory.make("h264parse", f"parse264-{index}")
        h265parse = Gst.ElementFactory.make("h265parse", f"parse265-{index}")
        nvv4l2decoder = Gst.ElementFactory.make("nvv4l2decoder", f"decoder-{index}")
        nvvidconv = Gst.ElementFactory.make("nvvideoconvert", f"converter-{index}")
        
        nvv4l2decoder.set_property("num-extra-surfaces", 1)
        nvvidconv.set_property("nvbuf-memory-type", NVBUF_MEM_TYPE)
        
        capsfilter = Gst.ElementFactory.make("capsfilter", f"caps-{index}")
        caps = Gst.Caps.from_string(f"video/x-raw(memory:NVMM), format=RGBA, width={WIDTH}, height={HEIGHT}")
        capsfilter.set_property("caps", caps)
        
        bin.add(filesrc)
        bin.add(qtdemux)
        bin.add(h264parse)
        bin.add(h265parse)
        bin.add(nvv4l2decoder)
        bin.add(nvvidconv)
        bin.add(capsfilter)
        
        filesrc.link(qtdemux)
        
        def on_pad_added(element, pad):
            caps = pad.get_current_caps()
            if not caps: return
            caps_str = caps.to_string()
            if "video/x-h264" in caps_str:
                pad.link(h264parse.get_static_pad("sink"))
                h264parse.link(nvv4l2decoder)
            elif "video/x-h265" in caps_str:
                pad.link(h265parse.get_static_pad("sink"))
                h265parse.link(nvv4l2decoder)
        
        qtdemux.connect("pad-added", on_pad_added)
        nvv4l2decoder.link(nvvidconv)
        nvvidconv.link(capsfilter)
        
        src_pad = capsfilter.get_static_pad("src")
        src_pad.add_probe(Gst.PadProbeType.BUFFER, self.frame_extraction_probe, index)
        src_pad.add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, self.eos_probe, index)
        bin.add_pad(Gst.GhostPad.new("src", src_pad))
        
        return bin
