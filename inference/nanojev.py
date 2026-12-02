"""Small, offline-only NanoJev runtime with shared-prefix candidate evaluation.

Loads the actual community NanoJev checkpoint, including its trained decision
head. No language generation, network access, or substitute model is used.
Qwen3 mathematical layout follows Qwen/Hugging Face (Apache-2.0); the decision
head follows TianyuCodings/NanoJev (MIT). See bundled third-party notices.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import load_file
from safetensors import safe_open
from tokenizers import Tokenizer


class RMSNorm(nn.Module):
    def __init__(self, width: int, eps: float):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(width))
        self.eps = eps

    def forward(self, x):
        y = x.float()
        y = y * torch.rsqrt(y.pow(2).mean(-1, keepdim=True) + self.eps)
        return self.weight * y.to(x.dtype)


def rotate_half(x):
    a, b = x.chunk(2, dim=-1)
    return torch.cat((-b, a), dim=-1)


class Attention(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.head_dim = c["head_dim"]
        self.heads = c["num_attention_heads"]
        self.kv_heads = c["num_key_value_heads"]
        self.groups = self.heads // self.kv_heads
        width = c["hidden_size"]
        self.q_proj = nn.Linear(width, self.heads * self.head_dim, bias=False)
        self.k_proj = nn.Linear(width, self.kv_heads * self.head_dim, bias=False)
        self.v_proj = nn.Linear(width, self.kv_heads * self.head_dim, bias=False)
        self.o_proj = nn.Linear(self.heads * self.head_dim, width, bias=False)
        self.q_norm = RMSNorm(self.head_dim, c["rms_norm_eps"])
        self.k_norm = RMSNorm(self.head_dim, c["rms_norm_eps"])

    def forward(self, x, cos, sin, mask, cache=None):
        b, t, _ = x.shape
        q = self.q_norm(self.q_proj(x).view(b, t, self.heads, self.head_dim)).transpose(1, 2)
        k = self.k_norm(self.k_proj(x).view(b, t, self.kv_heads, self.head_dim)).transpose(1, 2)
        v = self.v_proj(x).view(b, t, self.kv_heads, self.head_dim).transpose(1, 2)
        q = q * cos + rotate_half(q) * sin
        k = k * cos + rotate_half(k) * sin
        if cache is not None:
            k = torch.cat((cache[0].expand(b, -1, -1, -1), k), dim=2)
            v = torch.cat((cache[1].expand(b, -1, -1, -1), v), dim=2)
        next_cache = (k, v)
        if self.groups != 1:
            k = k.repeat_interleave(self.groups, dim=1)
            v = v.repeat_interleave(self.groups, dim=1)
        y = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, dropout_p=0.0,
                                           is_causal=mask is None)
        return self.o_proj(y.transpose(1, 2).reshape(b, t, -1)), next_cache


class MLP(nn.Module):
    def __init__(self, c):
        super().__init__()
        h, m = c["hidden_size"], c["intermediate_size"]
        self.gate_proj = nn.Linear(h, m, bias=False)
        self.up_proj = nn.Linear(h, m, bias=False)
        self.down_proj = nn.Linear(m, h, bias=False)

    def forward(self, x):
        return self.down_proj(F.silu(self.gate_proj(x)) * self.up_proj(x))


class Layer(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.input_layernorm = RMSNorm(c["hidden_size"], c["rms_norm_eps"])
        self.post_attention_layernorm = RMSNorm(c["hidden_size"], c["rms_norm_eps"])
        self.self_attn = Attention(c)
        self.mlp = MLP(c)

    def forward(self, x, cos, sin, mask, cache=None):
        a, updated = self.self_attn(self.input_layernorm(x), cos, sin, mask, cache)
        x = x + a
        return x + self.mlp(self.post_attention_layernorm(x)), updated


class Backbone(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.config = c
        self.embed_tokens = nn.Embedding(c["vocab_size"], c["hidden_size"])
        self.layers = nn.ModuleList([Layer(c) for _ in range(c["num_hidden_layers"])])
        self.norm = RMSNorm(c["hidden_size"], c["rms_norm_eps"])
        self.theta = c.get("rope_parameters", {}).get("rope_theta", c.get("rope_theta", 1000000))
        self.head_dim = c["head_dim"]

    def forward(self, ids, caches=None, offset=0, collect_cache=False):
        # Lookup storage can retain the checkpoint dtype; every layer still
        # receives the requested compute dtype, with no rounding of FP32 math.
        x = self.embed_tokens(ids).to(dtype=self.norm.weight.dtype)
        t = ids.shape[1]
        inv = 1.0 / (self.theta ** (torch.arange(0, self.head_dim, 2, device=x.device).float() / self.head_dim))
        positions = torch.arange(offset, offset + t, device=x.device).float()
        angles = torch.outer(positions, inv)
        angles = torch.cat((angles, angles), dim=-1)
        cos, sin = angles.cos().to(x.dtype)[None, None], angles.sin().to(x.dtype)[None, None]
        mask = None
        if offset:
            mask = (torch.arange(offset + t, device=x.device)[None, :] <=
                    torch.arange(offset, offset + t, device=x.device)[:, None])[None, None]
        collected = []
        for i, layer in enumerate(self.layers):
            x, cache = layer(x, cos, sin, mask, None if caches is None else caches[i])
            if collect_cache:
                collected.append(cache)
        return self.norm(x), collected


class DecisionNetwork(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.backbone = Backbone(c)
        h = c["hidden_size"]
        self.norm = nn.LayerNorm(h)
        self.scalar = nn.Linear(h, 1)
        self.set_project = nn.Linear(h + 1, 128)
        self.set_attention = nn.MultiheadAttention(128, 4, dropout=0, batch_first=True)
        self.set_output = nn.Linear(128, 1)

    def head(self, hidden):
        h = self.norm(hidden)[None]
        log_k = h.new_full((1, h.shape[1], 1), math.log(h.shape[1]))
        u = self.set_project(torch.cat((h, log_k), dim=-1))
        mixed, _ = self.set_attention(u, u, u, need_weights=False)
        return (self.scalar(h) + self.set_output(torch.tanh(u + mixed))).squeeze(0).squeeze(-1).float()


class NanoJev:
    def __init__(self, checkpoint: str | Path, *, threads=4, device="cpu", storage_compute="fp32", adapter_path=None,
                 embedding_storage="compute"):
        self.path = Path(checkpoint)
        self.adapter_path = Path(adapter_path) if adapter_path is not None else self.path
        self.device = device
        self.storage_compute = storage_compute
        if embedding_storage not in {"compute", "source"}:
            raise ValueError("Embedding storage must be compute or source")
        self.embedding_storage = embedding_storage
        self.calls = 0
        self.loaded = False
        self.network = None
        self.tokenizer = None
        self.threads = max(1, min(12, threads))
        self.load_seconds = 0.0

    def load(self):
        if self.loaded:
            return
        started = time.perf_counter()
        torch.set_num_threads(self.threads)
        try:
            from torch._native import triton_utils
            triton_utils.deregister_op_overrides()
        except (ImportError, AttributeError):
            pass
        cfg = json.loads((self.path / "config.json").read_text(encoding="utf-8"))
        if cfg.get("set_head") != "attention" or cfg.get("schema_version") != "nanojev-unified-games-v1":
            raise ValueError("Unsupported NanoJev checkpoint identity or decision head")
        c = json.loads((self.path / "backbone_config/config.json").read_text(encoding="utf-8"))
        if c.get("model_type") != "qwen3" or c.get("hidden_act") != "silu" or c.get("use_sliding_window"):
            raise ValueError("Unsupported NanoJev backbone configuration")
        self.max_tokens = min(8192, cfg.get("max_length", 8192))
        self.tokenizer = Tokenizer.from_file(str(self.path / "tokenizer/tokenizer.json"))
        self.eos_id = self.tokenizer.token_to_id("<|im_end|>")
        self.pad_id = self.tokenizer.token_to_id("<|endoftext|>")
        if self.eos_id is None or self.pad_id is None:
            raise ValueError("Incomplete local tokenizer")
        with torch.device("meta"):
            network = DecisionNetwork(c)
        adapter = self.adapter_path / 'town-head.safetensors'
        self.adapted = adapter.exists()
        checkpoint = self.path / 'best.safetensors'
        expected = dict(network.named_parameters())
        with safe_open(str(checkpoint), framework='pt', device='cpu', backend='pread') as source:
            if set(source.keys()) != set(expected):
                raise ValueError('Incomplete or unexpected NanoJev checkpoint weights')
        head_keys = {key for key in expected if not key.startswith('backbone.')}
        if self.adapted:
            with safe_open(str(adapter), framework='pt', device='cpu', backend='pread') as source:
                if set(source.keys()) != head_keys:
                    raise ValueError('Incomplete or unexpected town decision-head weights')
        dtype = {"fp32": torch.float32, "fp16": torch.float16, "bf16": torch.bfloat16}[self.storage_compute]
        # Direct reads avoid reserving a whole copy-on-write file mapping on
        # Windows. Only one source tensor overlaps with the final FP32 weights.
        for key, parameter in expected.items():
            source_path = adapter if self.adapted and key in head_keys else checkpoint
            with safe_open(str(source_path), framework='pt', device='cpu', backend='pread') as source:
                tensor = source.get_tensor(key)
                if tensor.shape != parameter.shape:
                    raise ValueError('Invalid NanoJev tensor shape: ' + key)
                keep_source = (self.embedding_storage == "source" and self.device == "cpu"
                               and key == "backbone.embed_tokens.weight" and dtype == torch.float32
                               and tensor.dtype in {torch.float16, torch.bfloat16})
                converted = tensor.to(device=self.device, dtype=tensor.dtype if keep_source else dtype, copy=True)
                del tensor
            module_name, name = key.rsplit('.', 1)
            network.get_submodule(module_name).register_parameter(name, nn.Parameter(converted, requires_grad=False))
            del converted
        self.network = network.eval()
        lora_path = self.adapter_path / 'town-lora.safetensors'
        if lora_path.exists():
            updates = load_file(str(lora_path), device='cpu')
            with torch.no_grad():
                for key, a in updates.items():
                    if not key.endswith('.lora_A'):continue
                    base=key[:-7]
                    b=updates[base+'.lora_B']
                    module=self.network.get_submodule(base)
                    delta=(b.float()@a.float()).to(device=self.device,dtype=dtype)
                    module.weight.add_(delta)
            self.adapted=True
        self.loaded = True
        self.load_seconds = time.perf_counter() - started

    def tokenize(self, state: str, question: str, candidates: list[dict]):
        if not 2 <= len(candidates) <= 12:
            raise ValueError("NanoJev choice needs 2 to 12 distinct legal candidates")
        keys = [str(c["id"]) for c in candidates]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate candidate IDs")
        encode = lambda s: self.tokenizer.encode(s, add_special_tokens=False).ids
        prefix = encode("State:\n" + state + "\n") + encode("Question type: choice\nQuestion:\n" + question + "\n")
        suffixes = [encode("Candidate:\n" + str(c["id"]) + ": " + str(c["text"]) + "\nDecision:") + [self.eos_id]
                    for c in candidates]
        if len(prefix) + max(map(len, suffixes)) > self.max_tokens:
            raise ValueError("NanoJev context limit exceeded; no candidate was silently truncated")
        return prefix, suffixes

    @torch.inference_mode()
    def features(self, state: str, candidates: list[dict], question="Which feasible action should this person take next?",
                 *, shared_prefix=True):
        self.load()
        prefix, suffixes = self.tokenize(state, question, candidates)
        if shared_prefix:
            p = torch.tensor([prefix], device=self.device, dtype=torch.long)
            _, caches = self.network.backbone(p, collect_cache=True)
            sequences = suffixes
            offset = len(prefix)
        else:
            sequences = [prefix + s for s in suffixes]
            caches, offset = None, 0
        width = max(map(len, sequences))
        # Bound candidate KV expansion for long input without truncating facts or
        # candidates. The set-attention head still compares all pooled candidates.
        batch_size = max(1, min(len(sequences), 12288 // max(1, offset + width)))
        pooled = []
        for start in range(0, len(sequences), batch_size):
            batch = sequences[start:start + batch_size]
            ids = torch.full((len(batch), width), self.pad_id, device=self.device, dtype=torch.long)
            for i, s in enumerate(batch):
                ids[i, :len(s)] = torch.tensor(s, device=self.device, dtype=torch.long)
            hidden, _ = self.network.backbone(ids, caches=caches, offset=offset)
            last = torch.tensor([len(s) - 1 for s in batch], device=self.device)
            pooled.append(hidden[torch.arange(len(batch), device=self.device), last])
            del hidden
        return torch.cat(pooled), len(prefix), [len(s) for s in suffixes]

    @torch.inference_mode()
    def choose(self, state: str, candidates: list[dict], question="Which feasible action should this person take next?",
               *, shared_prefix=True):
        started = time.perf_counter()
        pooled, prefix_tokens, candidate_tokens = self.features(state, candidates, question, shared_prefix=shared_prefix)
        logits = self.network.head(pooled)
        if not torch.isfinite(logits).all():
            raise ValueError("NanoJev returned non-finite logits")
        probabilities = logits.softmax(-1).cpu().tolist()
        picked = max(range(len(candidates)), key=probabilities.__getitem__)
        self.calls += 1
        return {"id": candidates[picked]["id"], "probabilities": probabilities, "logits": logits.cpu().tolist(),
                "candidate_ids": [c["id"] for c in candidates], "source": "model", "provider": "local-nanojev",
                "seconds": time.perf_counter() - started, "prefix_tokens": prefix_tokens,
                "candidate_tokens": candidate_tokens, "device": self.device,
                "precision": self.storage_compute, "calls": self.calls}

    def status(self) -> dict[str, Any]:
        return {"loaded": self.loaded, "device": self.device, "precision": self.storage_compute,
                "embedding_storage": str(self.network.backbone.embed_tokens.weight.dtype).removeprefix("torch.") if self.loaded else None,
                "calls": self.calls, "load_seconds": self.load_seconds,
                "provider": "local-nanojev", "model": "C-Tianyu/NanoJev", "offline": True,
                "town_adaptation": getattr(self, 'adapted', False)}
