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

    def chat(self, system, messages, *, allowed=None, observe_first=None):
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler
        context = [{"role": "system", "content": system}] if system else []
        ids = self.tok.apply_chat_template(
            [*context, *messages],
            tokenize=True, add_generation_prompt=True, enable_thinking=False, return_dict=False,
        )
        sampler = make_sampler(temp=0) if allowed is None else menu_sampler(self.tok, allowed, observe_first)
        chunks = []
        for event in stream_generate(self.model, self.tok, ids, max_tokens=10,
                                     sampler=sampler):
            chunks.append(event.text)
        text = "".join(chunks).strip()
        if allowed is not None and text not in allowed:
            raise ValueError("Generated text left the tool menu")
        return dict(text=text, input=event.prompt_tokens,
                    output=event.generation_tokens, finish=event.finish_reason)


def token_menu(tok, allowed):
    """Map each reachable token prefix to the legal next token IDs."""
    if not allowed:
        raise ValueError("An empty offer means ask, not sample")
    choices = {}
    for option in allowed:
        tokens = tuple(tok.encode(option, add_special_tokens=False))
        if not tokens or len(tokens) >= 10 or tok.eos_token_id in tokens:
            raise ValueError("Invalid code for the ten-token budget")
        for pos, token in enumerate((*tokens, tok.eos_token_id)):
            choices.setdefault(tokens[:pos], set()).add(token)
    return {prefix: sorted(next_ids) for prefix, next_ids in choices.items()}


def menu_sampler(tok, allowed, observe_first=None):
    """Greedy token choice over an explicit finite menu for one MLX stream."""
    import mlx.core as mx

    menu = token_menu(tok, allowed)
    prefix = []

    def sample(logprobs):
        # MLX may sample one step ahead of consuming EOS.
        if prefix and prefix[-1] == tok.eos_token_id:
            return mx.array([tok.eos_token_id], dtype=mx.uint32)
        if not prefix and observe_first is not None:
            observe_first(logprobs)
        ids = menu[tuple(prefix)]
        index = 0 if len(ids) == 1 else mx.argmax(logprobs[:, ids], axis=-1).item()
        prefix.append(ids[index])
        return mx.array([ids[index]], dtype=mx.uint32)

    return sample
