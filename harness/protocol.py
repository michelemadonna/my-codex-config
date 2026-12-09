"""Small stdio protocol client for local diagnostics and smoke tests."""
import json
import queue
import subprocess
import threading
from contextlib import contextmanager


class ProtocolError(RuntimeError):
    pass


class Stdio:
    def __init__(self, process):
        self.process = process
        self.responses = queue.Queue()
        self.next_id = 0
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in self.process.stdout:
            try:
                self.responses.put(json.loads(line))
            except ValueError:
                continue
        self.responses.put(None)

    def send(self, method, params=None, request=True, timeout=30):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if request:
            self.next_id += 1
            message["id"] = self.next_id
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()
        if not request:
            return None
        try:
            while True:
                result = self.responses.get(timeout=timeout)
                if result is None:
                    raise ProtocolError(f"{method}: server closed connection")
                if result.get("id") != self.next_id:
                    continue
                if "error" in result:
                    raise ProtocolError(f"{method}: {result['error']}")
                return result.get("result")
        except queue.Empty as error:
            raise ProtocolError(f"{method}: timeout") from error

    def initialize_mcp(self):
        result = self.send("initialize", {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "ai-harness", "version": "1"},
        })
        self.send("notifications/initialized", request=False)
        return result

    def tool(self, name, arguments, timeout=45):
        result = self.send("tools/call", {"name": name, "arguments": arguments}, timeout=timeout)
        if result.get("isError"):
            raise ProtocolError(f"{name}: {result.get('content')}")
        return result


@contextmanager
def connect(command, cwd=None, env=None, stderr=subprocess.DEVNULL):
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=stderr, text=True) as process:
        try:
            yield Stdio(process)
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
