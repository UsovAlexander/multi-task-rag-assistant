"""Download public weights only; corporate records are never sent to model hosts."""
import os
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'output' / 'translation_model'
os.environ['HF_HOME'] = str(BASE / 'output' / 'hf_cache')
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

if __name__ == '__main__':
    from ctranslate2.converters import TransformersConverter
    from transformers import AutoTokenizer
    model = 'Helsinki-NLP/opus-mt-ru-en'
    ROOT.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(str(ROOT/'tokenizer'),local_files_only=True) if (ROOT/'tokenizer'/'tokenizer_config.json').exists() else AutoTokenizer.from_pretrained(model)
    tokenizer.save_pretrained(str(ROOT / 'tokenizer'))
    if not (ROOT / 'ct2' / 'model.bin').exists():
        TransformersConverter(model).convert(str(ROOT / 'ct2'), quantization='int8')
    revision=BASE/'output'/'hf_cache'/'hub'/'models--Helsinki-NLP--opus-mt-ru-en'/'refs'/'main'
    manifest={'model':model,'revision':revision.read_text().strip() if revision.exists() else None,
              'ct2_model_sha256':hashlib.sha256((ROOT/'ct2'/'model.bin').read_bytes()).hexdigest(),
              'python':platform.python_version(),
              'packages':{p:importlib.metadata.version(p) for p in ['ctranslate2','transformers','torch','sentencepiece']}}
    (ROOT/'model_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('Local RU→EN model prepared.', flush=True)
