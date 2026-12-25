"""Loads Patram 1.5 and asks it one question about one page. Keeps the log-probability of every token it writes."""
import os, time
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import torch
from transformers import AutoModelForImageTextToText, AutoProcessor, LogitsProcessor, LogitsProcessorList


class Keep(LogitsProcessor):
    def __init__(self): self.lp = []
    def __call__(self, ids, scores): self.lp.append(torch.log_softmax(scores[0].float(), -1).max().item()); return scores


class Patram:
    def __init__(self, where="bharatgenai/Patram1.5-7B"):
        self.proc = AutoProcessor.from_pretrained(where, trust_remote_code=True); n = torch.cuda.device_count()
        kw = dict(max_memory={i: "12GiB" for i in range(n)}) if n > 1 else {}
        self.model = AutoModelForImageTextToText.from_pretrained(where, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="auto" if n else "cpu", **kw).eval()
        if n and "T4" in torch.cuda.get_device_name(0):      # T4 has no fast bfloat16. Loading straight into float16 is not the same thing; convert after loading.
            for q in self.model.parameters(): q.data = q.data.to(torch.float16)
            self.model.config.dtype = torch.float16
        self.dev = "cuda:0" if n else "cpu"; self.seen = {}
        core = next(m for m in self.model.modules() if hasattr(m, "get_visual_features")); plain = core.get_visual_features
        def once(patches, pooling):      # one page, two questions: its picture is encoded once
            if "f" not in self.seen: self.seen["f"] = plain(patches, pooling)
            return self.seen["f"]
        core.get_visual_features = once

    def new_page(self): self.seen.clear()

    def ask(self, image, prompt, max_new=1500):
        text = self.proc.tokenizer.apply_chat_template([{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}], tokenize=False, add_generation_prompt=True)
        x = self.proc(text=text, images=[image], return_tensors="pt").to(self.dev); keep = Keep(); t = time.time()
        with torch.inference_mode(): out = self.model.generate(**x, max_new_tokens=max_new, do_sample=False, logits_processor=LogitsProcessorList([keep]))
        ids = out[0, x["input_ids"].shape[1]:].tolist()
        return dict(prompt=prompt, text=self.proc.tokenizer.decode(ids, skip_special_tokens=True).strip(), tokens=[self.proc.tokenizer.decode([i]) for i in ids], lp=[round(v, 4) for v in keep.lp[:len(ids)]], sec=round(time.time() - t, 2))
