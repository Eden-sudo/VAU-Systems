import os
from huggingface_hub import snapshot_download

def descargar_lector_semantico():
    print("[SLM-LOADER] Iniciando descarga segura de Moondream2 (Modo Anti-OOM)...")
    
    model_id = "vikhyatk/moondream2"
    revision = "2025-01-09"
    
    ruta_destino = os.path.dirname(os.path.abspath(__file__))
    carpeta_modelo = os.path.join(ruta_destino, "slm_quantized")

    print(f"[SLM-LOADER] Descargando pesos estáticos directamente a disco en: {carpeta_modelo}")
    
    # Descarga los archivos físicos directamente sin subirlos a la RAM
    snapshot_download(
        repo_id=model_id,
        revision=revision,
        local_dir=carpeta_modelo,
        local_dir_use_symlinks=False, # Guarda los archivos reales, no accesos directos
        ignore_patterns=["*.pt", "*.bin"] # Solo descargamos los .safetensors modernos
    )
    
    print("[SLM-LOADER] Descarga completada. El Juez está listo para la integración offline.")

if __name__ == "__main__":
    descargar_lector_semantico()
