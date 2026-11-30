"""Stand-in for the vLLM server used only to test the pipeline plumbing on a CPU node (never for results).

Scripted behaviour: the generator explores the API docs once, then completes the task with a wrong answer (so the failure,
reflection and curation paths run); reflector and curator return valid JSON. Optional env STUB_BAD_CURATOR=1 makes every
second curator reply invalid, to exercise the rejected-update logging.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8125
counter = {"curator": 0}


def reply(prompt, messages, params):
    if "master curator of knowledge" in prompt:
        counter["curator"] += 1
        if os.environ.get("STUB_BAD_CURATOR") and counter["curator"] % 2 == 0:
            return "I think we should add a rule about pagination."
        return json.dumps({"reasoning": "r", "operations": [
            {"type": "ADD", "section": "strategies_and_hard_rules", "content": f"Stub rule {counter['curator']}."},
            {"type": "ADD", "section": "not_a_real_section", "content": "dropped by upstream whitelist"}]})
    if "expert AppWorld coding agent and educator" in prompt:
        return json.dumps({"reasoning": "r", "error_identification": "e", "root_cause_analysis": "c",
                           "correct_approach": "a", "key_insight": "k",
                           "bullet_tags": [{"id": "shr-00001", "tag": "helpful"}]})
    n_assistant = sum(m["role"] == "assistant" for m in messages)
    if n_assistant < 6 or "Output:" not in messages[-1]["content"]:           # demos contain 5 assistant turns
        return "Let me look at the apps.\n\n```python\nprint(apis.api_docs.show_app_descriptions())\n```"
    return "Done.\n\n```python\napis.supervisor.complete_task(answer='stub answer')\n```"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = body["messages"]
        prompt = "\n".join(m["content"] for m in messages)
        out = reply(prompt, messages, body)
        data = json.dumps({"id": "1", "object": "chat.completion", "created": 0, "model": body["model"],
                           "choices": [{"index": 0, "finish_reason": "stop",
                                        "message": {"role": "assistant", "content": out}}],
                           "usage": {"prompt_tokens": len(prompt) // 4, "completion_tokens": len(out) // 4,
                                     "total_tokens": 0}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
