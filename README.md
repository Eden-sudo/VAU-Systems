# VAU-Systems (Visual Anomaly Understanding)

Edge-AI video security system for the **NVIDIA Jetson Orin Nano**: it watches several cameras, detects people and their
poses on the GPU, flags unusual motion or changes in the scene, and asks a small vision-language model to describe each
incident and rate the threat from 1 to 10. Everything runs on the device; a web dashboard shows the cameras and the
reports.

<p align="center">
  <img src="docs/jetson_citep.jpg" alt="The Jetson Orin Nano (8 GB) VAU ran on at CITEP" width="45%">
  &nbsp;
  <img src="docs/dashboard_v2.jpg" alt="v2 dashboard: four cameras, the judge's report and the pipeline log" width="52%">
</p>
<p align="center"><sub>Left: the Jetson Orin Nano (8 GB) at CITEP. Right: the v2 dashboard running on a PC with an
NVIDIA GPU, with a judge report tagged with its camera.</sub></p>

> [!NOTE]
> **Status: concluded proof of concept.** VAU was built by one person (Carlos Duarte) as a research prototype at CITEP,
> a technology research center in Panama, on a Jetson Orin Nano lent by the center. Development ended at this point
> when CITEP closed; the concept was later taken up by a private startup for further research.
> v2 was developed on the Jetson in June 2026 and published in November 2026 from a backup, as it was on the device;
> the [known limitations](#known-limitations) list what was still unfinished.

## Versions

| | Folder | Pipeline |
|---|---|---|
| **v2** (latest, June 2026) | [`v2/`](v2/) | 4 cameras with DeepStream, YOLOv8-pose on TensorRT, ZeroMQ microservices over a shared-memory ring buffer, Moondream2 as the judge, Vue dashboard |
| v1 (May 2026) | [`jetson_VAU_system/`](jetson_VAU_system/), [`training/`](training/), [`export/`](export/) | 1 camera, YOLO-World + BoT-SORT, Qwen2-VL-2B fine-tuned with QLoRA as the judge ([description in Spanish](README_v1.es.md)) |

## v2 architecture

```mermaid
flowchart LR
    V["4 video sources<br/>DeepStream: nvv4l2decoder + nvstreammux"] -->|frames| SHM[("POSIX shared memory<br/>ring buffer 4 x 10 frames")]
    V -->|"frame index (ZeroMQ :5555)"| Y["YOLOv8-pose<br/>TensorRT"]
    V -->|":5555"| Q["Qdrant<br/>scene baseline"]
    Y -->|"skeletons :5556"| S["Motion analysis<br/>(ST-GCN slot)"]
    S -->|"alerts :5557"| J["Judge: Moondream2<br/>via Ollama"]
    Q -->|alerts| J
    SHM -.->|read without copying| Y
    SHM -.-> J
    J -->|"reports :5558"| API["FastAPI + WebSocket"]
    API --> UI["Vue dashboard<br/>(Cloudflare tunnel)"]
```

- **One copy of each frame.** The orchestrator decodes the videos on the Jetson's hardware decoder and writes each frame
  once into a POSIX shared-memory ring buffer (`inference/core/memory_hal.py`). The nodes only pass the frame's index
  over ZeroMQ and read the pixels from that buffer.
- **Microservices.** Each model is its own process (`inference/nodes/`), so a slow model or a crash does not stop the
  video. `vau_launcher.sh` starts them in order and `purge_vau_memory.sh` frees the shared memory and ports.
- **The judge.** On an alert, `node_slm_eval.py` sends the frame to Moondream2 (served by Ollama) with a prompt for that
  kind of alert, and publishes a report with the description, a threat level and the latency, with a 5 s cooldown per
  camera.
- **Dashboard.** `v2/frontend` (Vue 3, Pinia, Tailwind) is built into `v2/backend/api/static` and served by FastAPI,
  with live video, telemetry over WebSocket and the incident history.

## Known limitations

Where v2 stood when development ended:

1. **Motion analysis is a heuristic, not a trained ST-GCN yet.** `node_stgcn.py` scores the mean acceleration of the
   keypoints over a 30-frame window; `models/export_stgcn.py` exports the network's shape (untrained) so the TensorRT
   slot exists. Training it on skeleton data is the next step.
2. **The Qdrant node does not run yet:** it reads the frame through an undefined name (`frame`), maps the shared memory
   with an old shape (`30 x 1080 x 1920`) and binds the alert port (5557) that the motion node already uses.
3. **YOLO's alerts to the judge are not delivered:** its alert socket is a PUB connected to another PUB, a pair ZeroMQ
   does not route; the judge only receives the motion node's alerts.
4. **No NMS and no tracking after YOLO-pose:** one person can appear several times and every person gets `person_id`
   0, so their motion histories are mixed.
5. **The threat level is not reliable.** Moondream2 describes the scene well but does not give a usable 1-10 rating
   (it calls normal scenes "dangerous" too, and returns nothing when asked for only a number), so the level usually
   falls back to 5. It only understands English: the original Spanish prompt returned empty or garbled text and was
   replaced with an English one in November 2026.
## Running v2 (Jetson Orin Nano, JetPack with DeepStream)

Models and data are not in the repository:

- `v2/backend/models/export_yolo.py` exports YOLOv8n-pose to ONNX; build the TensorRT engine on the Jetson
  (`trtexec --onnx=yolov8n-pose.onnx --saveEngine=yolov8n-pose.engine --fp16`), since an engine only runs on the device
  it was built on.
- `ollama pull moondream` for the judge (`models/download_moondream.py` downloads the Hugging Face weights instead).
- Test videos go in `v2/backend/datasets_test/` (`.mp4`, H.264 or H.265). The prototype used clips from the
  [UCF-Crime](https://www.crcv.ucf.edu/projects/real-world/) dataset, which is not redistributed here.

```bash
cd v2/frontend && npm install && npm run build   # then copy dist/ to v2/backend/api/static
cd v2/backend && ./vau_launcher.sh               # paths inside assume /home/nvidia/VAU_systems_2
```

## Running v2 on a PC with an NVIDIA GPU

The same code runs on an x86 PC inside NVIDIA's DeepStream container; `config/vau_constants.py` detects the platform
and switches DeepStream to CUDA unified memory, which `pyds` needs to read frames on a desktop GPU. Tested in November
2026 on an RTX 4000 Ada laptop GPU (YOLOv8n-pose engine: 0.67 ms per inference in FP16). Needs Docker with the
NVIDIA Container Toolkit, and Ollama on the host with `ollama pull moondream`.

```bash
cd v2/backend && ./run_local.sh      # dashboard: http://127.0.0.1:8000  (Ctrl+C to stop)
```

Put `.mp4` clips in `v2/backend/datasets_test/` first (at least four, one per camera); when a clip ends, that camera moves on to the next one
(camera 0 plays clips 0, 4, 8..., camera 1 plays 1, 5, 9...). The script builds the image from
`v2/backend/Dockerfile` (DeepStream 7.1 with pinned Python packages), exports YOLOv8n-pose to ONNX and builds its
TensorRT engine for your GPU the first time, pulls `moondream` into Ollama if it is missing, and starts every node with
the Cloudflare tunnel turned off. The first run downloads about 32 GB (the DeepStream image).

## Author

**Carlos Duarte** ([Eden-sudo](https://github.com/Eden-sudo)), design and code. Research prototype at CITEP, Panama.
License: see [LICENSE](LICENSE).
