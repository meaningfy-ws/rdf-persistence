"""Answer like the model's service, at no cost (developer-trial-pilot, "Algorithm" steps 2 to 4).

Usage: python3 stub_model.py <output tokens of each answer> <command>...

Listens on port 8080, behind the gateway. It asks the command line to run the commands, one in each
answer, and then says that it is done. Which one is next follows from the results in the request, so
a request that is sent again gets the same answer. At an empty command the answer stops in the middle.
A command `Read <path>` asks for the tool of this name, and any other for the shell.
"""

import json
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

PORT = 8080
TOOL_RESULT = "tool_result"
INPUT_TOKENS = 1_000
READ = "Read "


def results(request: dict[str, Any]) -> int:
    """How many commands have been run so far."""
    return sum(
        block["type"] == TOOL_RESULT
        for message in request["messages"]
        if isinstance(message["content"], list)
        for block in message["content"]
    )


def answer(
    request: dict[str, Any], output_tokens: int, commands: list[str]
) -> Iterator[dict[str, Any]]:
    """The events of one answer: the next command, or a last word."""
    usage = {"input_tokens": INPUT_TOKENS, "output_tokens": output_tokens}
    done = results(request)
    if done < len(commands):
        tool, asked = "Bash", {"command": commands[done], "description": "Try it"}
        if commands[done].startswith(READ):
            tool, asked = "Read", {"file_path": commands[done].removeprefix(READ)}
        block = {"type": "tool_use", "id": f"toolu_{done}", "name": tool, "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(asked)}
        reason = "tool_use"
    else:
        block = {"type": "text", "text": ""}
        delta = {"type": "text_delta", "text": "I am done."}
        reason = "end_turn"
    message = {
        "id": f"msg_{done}",
        "type": "message",
        "role": "assistant",
        "model": request["model"],
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": usage,
    }
    yield {"type": "message_start", "message": message}
    if done < len(commands) and not commands[done]:
        threading.Event().wait()  # until the container is removed
    yield {"type": "content_block_start", "index": 0, "content_block": block}
    yield {"type": "content_block_delta", "index": 0, "delta": delta}
    yield {"type": "content_block_stop", "index": 0}
    ending = {"stop_reason": reason, "stop_sequence": None}
    yield {"type": "message_delta", "delta": ending, "usage": usage}
    yield {"type": "message_stop"}


class Model(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for event in answer(request, int(sys.argv[1]), sys.argv[2:]):
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("", PORT), Model).serve_forever()
