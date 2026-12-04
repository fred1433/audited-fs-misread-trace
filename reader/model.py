"""Local model through an Ollama server on 127.0.0.1 (no remote service). Picks a concept id, nothing else."""
import json
import os
import urllib.request

HOST = os.environ.get("READER_OLLAMA", "http://127.0.0.1:11435")
MODEL = os.environ.get("READER_MODEL", "qwen2.5:3b")

PROMPT = """You map one line of a Malaysian audited financial statement to an SSM XBRL taxonomy concept.
Statement: {statement}
Section heading above the line: {section}
Line label as printed: {label}

Choose exactly one concept id from this list, or null if none fits:
{choices}

Answer with JSON only: {{"concept": "<id>"}} or {{"concept": null}}"""


class LocalModel:
    def __init__(self, host=HOST, model=MODEL):
        self.host, self.model, self.calls = host, model, []

    def pick_concept(self, statement, section, label, allowed):
        choices = "\n".join(f"- {cid}: {lab}" for cid, lab in allowed)
        prompt = PROMPT.format(statement={"sofp": "statement of financial position", "pl": "statement of profit or loss"}[statement],
                               section=section or "(none)", label=label, choices=choices)
        body = json.dumps({"model": self.model, "prompt": prompt, "stream": False, "format": "json",
                           "options": {"temperature": 0, "seed": 7, "num_ctx": 4096}}).encode()
        req = urllib.request.Request(f"{self.host}/api/generate", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            raw = json.loads(r.read())["response"]
        try:
            pick = json.loads(raw).get("concept")
        except (ValueError, AttributeError):
            pick = None
        self.calls.append({"statement": statement, "section": section, "label": label, "answer": raw, "pick": pick})
        return pick

    def info(self):
        req = urllib.request.Request(f"{self.host}/api/show", data=json.dumps({"model": self.model}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
        det = d.get("details", {})
        return {"name": self.model, "parameter_size": det.get("parameter_size"),
                "quantization": det.get("quantization_level"), "family": det.get("family"), "num_ctx": 4096}
