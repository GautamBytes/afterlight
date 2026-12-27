"""Optional offline semantic ranking. Model files are pinned, decisions remain deterministic."""
from functools import lru_cache
from pathlib import Path
import hashlib
import urllib.request

MODELS=Path(__file__).parent/'models'
ARTIFACTS={'minilm.onnx':('onnx/model_quantized.onnx','afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1'),
           'tokenizer.json':('tokenizer.json','da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0')}

def install():
    MODELS.mkdir(exist_ok=True)
    for name,(rel,sha) in ARTIFACTS.items():
        target=MODELS/name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==sha:
            continue
        with urllib.request.urlopen('https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/'+rel,timeout=60) as response:
            data=response.read(30_000_000)
        if hashlib.sha256(data).hexdigest()!=sha:
            raise ValueError('Model file differs from pinned download')
        target.write_bytes(data)

@lru_cache(maxsize=1)
def load():
    if not all((MODELS/name).is_file() for name in ARTIFACTS):
        return None
    for name,(_,sha) in ARTIFACTS.items():
        if hashlib.sha256((MODELS/name).read_bytes()).hexdigest()!=sha:
            raise ValueError('Model integrity check failed')
    import onnxruntime as ort
    from tokenizers import Tokenizer
    ort.disable_telemetry_events()
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=1
    return (Tokenizer.from_file(str(MODELS/'tokenizer.json')).compile(),
            ort.InferenceSession(str(MODELS/'minilm.onnx'),opt,providers=['CPUExecutionProvider']))

def rank(text,record):
    if not text.strip() or not load():
        return []
    import numpy as np
    tok,model=load()
    def vec(sentence):
        entry=tok.encode(sentence)
        ids=np.array([entry.ids[:sum(entry.attention_mask)]],dtype=np.int64)
        v=model.run(None,dict(input_ids=ids,attention_mask=np.ones_like(ids),token_type_ids=np.zeros_like(ids)))[0][0].mean(axis=0)
        return v/max(1e-8,np.linalg.norm(v))
    q=vec(text)
    scores=[(i,round(float(q@vec(s.get('caption',s['title']))),3)) for i,s in enumerate(record)]
    return sorted(scores,key=lambda x:-x[1])

if __name__=='__main__':
    install()
