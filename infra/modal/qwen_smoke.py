"""Opt-in GPU smoke test for the pinned Qwen + TRL environment."""

from __future__ import annotations

import modal

app = modal.App("researchgym-qwen-smoke")
cache = modal.Volume.from_name("researchgym-hf-cache", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "torch==2.13.0",
    "transformers==5.14.1",
    "trl==1.9.2",
)


@app.function(
    image=image,
    gpu="T4",
    timeout=20 * 60,
    volumes={"/cache": cache},
    env={"HF_HOME": "/cache/huggingface"},
)
def check_qwen_stack() -> dict[str, str]:
    import torch
    import transformers
    import trl
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model_id = "Qwen/Qwen3-0.6B"
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        dtype=torch.float16,
    ).to("cuda")
    inputs = tokenizer("Write a two-word greeting.", return_tensors="pt").to(model.device)
    output = model.generate(**inputs, max_new_tokens=16)
    return {
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "trl": trl.__version__,
        "device": str(model.device),
        "output": tokenizer.decode(output[0], skip_special_tokens=True),
    }


@app.local_entrypoint()
def main() -> None:
    print(check_qwen_stack.remote())
