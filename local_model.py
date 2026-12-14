"""Local, greedy generation. No model downloads, network clients or remote Python."""
import os
from pathlib import Path

NAME = "Qwen3-0.6B-4bit"
ROUTE = ("Route the request to a tool. NEXT for departures. FARE for ticket prices. "
         "Return only the tool name and the uppercase station name.")
EXAMPLES = ("What is the fare at Park?", "FARE PARK", "Next train from Station Square?", "NEXT SQUARE")
SELECT = ("Extract the first word of the first line. Train departures are sorted by time. "
          "Output just that first train code, or NONE for no service.")


class LocalModel:
    def __init__(self, directory):
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        from mlx_lm import load
        location = Path(directory).resolve(strict=True)
        if not location.is_dir():
            raise ValueError("Pass a local directory of verified weights")
        self.model, self.tok = load(str(location), tokenizer_config={"trust_remote_code": False})

    def chat(self, system, messages):
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler
        ids = self.tok.apply_chat_template(
            [{"role": "system", "content": system}, *messages],
            tokenize=True, add_generation_prompt=True, enable_thinking=False, return_dict=False,
        )
        chunks = []
        for event in stream_generate(self.model, self.tok, ids, max_tokens=10,
                                     sampler=make_sampler(temp=0)):
            chunks.append(event.text)
        return dict(text="".join(chunks).strip(), input=event.prompt_tokens,
                    output=event.generation_tokens, finish=event.finish_reason)
