
"""Gemma slot extraction; no backend access and no authority to confirm writes."""

import json
import re
import os
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Slots:
    intent: str = 'unknown'
    rx: str | None = None
    method: str | None = None


IDS = re.compile(r'\bRX[\s-]?(\d{4})\b', re.I)

METHODS = {
    'pickup': r'\b(?:pick\s*up|collect|collection|counter)\b',
    'delivery': r'\b(?:deliver(?:y|ed)?|ship(?:ping)?|send\s+(?:it\s+)?(?:to\s+)?(?:my\s+)?(?:home|house))\b'
}


def literals(text):
    """Extract only explicit RX IDs and fulfillment methods from this message."""
    ids = list(dict.fromkeys('RX' + x for x in IDS.findall(text)))
    methods = [m for m, p in METHODS.items() if re.search(p, text, re.I)]
    return ids, methods


class RuleNLU:
    """Explicit offline baseline, used for deterministic tests (not Gemma evidence)."""

    name = 'rules'

    def parse(self, text, state):
        ids, methods = literals(text)

        if re.search(
            r'\b(?:dose|dosage|diagnose|diagnosis|weather|side effects|symptoms|price|cost)\b',
            text,
            re.I
        ):
            return Slots('out_of_scope')

        intent = (
            'refill'
            if ids or methods or re.search(
                r'\b(?:refill|prescription|stock|remaining|medicine)\b',
                text,
                re.I
            )
            else 'unknown'
        )

        return Slots(
            intent,
            ids[0] if len(ids) == 1 else None,
            methods[0] if len(methods) == 1 else None
        )


PROMPT = '''You classify messages for a fictional pharmacy refill assistant.

Return exactly one JSON object with these fields:
{"intent":"refill|out_of_scope|unknown","rx":null,"method":null}

Rules:
1. Allowed intents are only refill, out_of_scope, and unknown.
2. A refill request, prescription correction, or fulfillment choice is refill.
3. Medication advice, dosage questions, diagnosis requests, and unrelated requests are out_of_scope.
4. Extract an RX identifier only when it is explicitly written in the current message.
5. Extract method only when the current message explicitly says pickup or delivery.
6. Never invent an RX identifier or fulfillment method.
7. Never copy information from previous messages or context into the current message's slots.
8. If the intent is unclear, use unknown.
9. Use null for any missing or ambiguous slot.
10. Return JSON only. Do not include explanations, Markdown, or actions.

Examples:

Message: "Refill RX1001 and I'll collect it"
{"intent":"refill","rx":"RX1001","method":"pickup"}

Message: "Could you send it to my house instead?"
{"intent":"refill","rx":null,"method":"delivery"}

Message: "I need a refill"
{"intent":"refill","rx":null,"method":null}

Message: "Pickup"
{"intent":"refill","rx":null,"method":"pickup"}

Message: "What dose should I take?"
{"intent":"out_of_scope","rx":null,"method":null}

Message: "Hello, how is the weather?"
{"intent":"out_of_scope","rx":null,"method":null}
'''





def decode(raw, text):
    """Validate Gemma JSON and reject invented or mismatched slots."""

    ids, methods = literals(text)

    if not isinstance(raw, str):
        raise ValueError("Model output must be text")

    cleaned = raw.strip()
    cleaned = re.sub(
        r'^```(?:json)?\s*|\s*```$',
        '',
        cleaned,
        flags=re.I
    ).strip()

    try:
        obj = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("Invalid model JSON")

    if not isinstance(obj, dict):
        raise ValueError("Model output must be a JSON object")

    if not all(key in obj for key in ("intent", "rx", "method")):
        raise ValueError("Missing required model fields")

    intent = obj["intent"]
    model_rx = obj["rx"]
    model_method = obj["method"]

    if intent not in ("refill", "out_of_scope", "unknown"):
        raise ValueError("Invalid intent")

    # Reject an RX ID that does not appear in the current message.
    if model_rx is not None:
        if not isinstance(model_rx, str):
            raise ValueError("Invalid prescription ID")

        if not re.fullmatch(r"RX\d{4}", model_rx, re.I):
            raise ValueError("Invalid prescription ID format")

        if len(ids) != 1 or model_rx.upper() != ids[0]:
            raise ValueError("Prescription ID mismatch")

    # Reject an invented or mismatched fulfillment method.
    if model_method is not None:
        if not isinstance(model_method, str):
            raise ValueError("Invalid fulfillment method")

        model_method = model_method.lower()

        if model_method not in ("pickup", "delivery"):
            raise ValueError("Invalid fulfillment method")

        if len(methods) != 1 or model_method != methods[0]:
            raise ValueError("Fulfillment method mismatch")

    # Extract slots only from the user's actual message.
    rx = ids[0] if len(ids) == 1 else None
    method = methods[0] if len(methods) == 1 else None

    return Slots(intent, rx, method)





class GemmaNLU:
    name = 'gemma'

    def __init__(self):
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM

        self.torch = torch
        self.model_id = os.getenv(
            'GEMMA_MODEL',
            'google/gemma-3-1b-it'
        )
        self.revision = os.getenv('GEMMA_REVISION', 'main')

        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'

        self.dtype = (
            torch.bfloat16
            if self.device == 'cuda' and torch.cuda.is_bf16_supported()
            else (
                torch.float16
                if self.device == 'cuda'
                else torch.float32
            )
        )

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_id,
            revision=self.revision
        )

        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            revision=self.revision,
            dtype=self.dtype
        ).to(self.device).eval()

        self.last_seconds = None
        self.last_raw = None

    def parse(self, text, state):
        # Step 1: Handle clear messages using deterministic rules.
        rule_slots = RuleNLU().parse(text, state)

        # Clear refill requests and out-of-scope requests
        # do not need Gemma to interpret them.
        if rule_slots.intent in ('refill', 'out_of_scope'):
            return rule_slots

        # Step 2: Use Gemma for messages needing interpretation.
        prompt = (
            PROMPT
            + '\nContext (read only): '
            + json.dumps(state)
            + '\nCurrent message: '
            + json.dumps(text)
            + '\nJSON:'
        )

        try:
            inputs = self.tokenizer.apply_chat_template(
                [{'role': 'user', 'content': prompt}],
                add_generation_prompt=True,
                tokenize=True,
                return_dict=True,
                return_tensors='pt'
            ).to(self.device)

            start = time.perf_counter()

            with self.torch.inference_mode():
                output = self.model.generate(
                    **inputs,
                    max_new_tokens=96,
                    do_sample=False,
                    pad_token_id=self.tokenizer.eos_token_id
                )

            self.last_seconds = time.perf_counter() - start

            self.last_raw = self.tokenizer.decode(
                output[0, inputs['input_ids'].shape[1]:],
                skip_special_tokens=True
            )

            # Validate Gemma's output.
            return decode(self.last_raw, text)

        except (ValueError, TypeError, json.JSONDecodeError):
            # Conservative fallback: never invent prescription IDs,
            # fulfillment methods, or authorize a backend write.
            return rule_slots
