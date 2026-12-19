"""Explicit first-run model acquisition, not required by the cloud profile."""
import subprocess
from faster_whisper import WhisperModel
from fastembed import TextEmbedding
subprocess.run(['ollama','pull','qwen3-vl:2b-instruct'],check=True)
WhisperModel('base',device='cpu',compute_type='int8',cpu_threads=2)
TextEmbedding(model_name='BAAI/bge-small-en-v1.5',threads=2)
print('Model downloads completed. Run local inference checks before demonstration.')
