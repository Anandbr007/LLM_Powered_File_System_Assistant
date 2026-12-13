"""llm_file_assistant.py - Natural-language file assistant using LLM tool calling.

Uses OpenRouter (OpenAI-compatible chat completions API), which offers free
models. The loop:  user query -> LLM -> (tool calls -> run fs_tools -> results
back to LLM)* -> final answer.

Usage:
    export OPENROUTER_API_KEY=sk-or-...
    python llm_file_assistant.py                      # interactive chat
    python llm_file_assistant.py "Find resumes mentioning Python"   # one-shot
"""

from __future__ import annotations

import json
import os
import sys
import time

import requests

import fs_tools

API_URL = "https://openrouter.ai/api/v1/chat/completions"
# "openrouter/free" routes to any currently-available free model that supports
# the features requested (including tool calling). Override with OPENROUTER_MODEL
# to pin a specific model, e.g. "meta-llama/llama-3.3-70b-instruct:free".
DEFAULT_MODEL = "openrouter/free"
MAX_TOOL_ROUNDS = 12          # safety cap on tool-call iterations per query
TOOL_RESULT_CHAR_LIMIT = 12_000

SYSTEM_PROMPT = (
    "You are a file system assistant for managing resumes. Use the provided "
    "tools to list, read, search and write files; never guess file contents. "
    "Resumes live in the 'resumes' folder unless the user says otherwise. "
    "To find resumes mentioning a skill, list the folder and call "
    "search_in_file on each resume. Write summaries to the 'summaries' folder "
    "as .txt or .md files. Report tool errors honestly and answer concisely."
)

# --- Tool schemas (OpenAI function-calling format) -------------------------- #
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a resume file (PDF, TXT, DOCX) and return its text and metadata.",
            "parameters": {
                "type": "object",
                "properties": {"filepath": {"type": "string", "description": "Path to the file."}},
                "required": ["filepath"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in a directory with name, size and modified date. Optionally filter by extension.",
            "parameters": {
                "type": "object",
                "properties": {
                    "directory": {"type": "string", "description": "Directory path, e.g. 'resumes'."},
                    "extension": {"type": "string", "description": "Optional extension filter, e.g. '.pdf'."},
                },
                "required": ["directory"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text content to a file (.txt/.md), creating directories if needed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Destination path."},
                    "content": {"type": "string", "description": "Text to write."},
                },
                "required": ["filepath", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_in_file",
            "description": "Case-insensitive keyword search in a file; returns matches with surrounding context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "File to search."},
                    "keyword": {"type": "string", "description": "Keyword or phrase."},
                },
                "required": ["filepath", "keyword"],
            },
        },
    },
]

# Dispatch table: tool name -> python function
TOOL_FUNCTIONS = {
    "read_file": fs_tools.read_file,
    "list_files": fs_tools.list_files,
    "write_file": fs_tools.write_file,
    "search_in_file": fs_tools.search_in_file,
}


def execute_tool(name: str, arguments: str | dict) -> str:
    """Run one tool call safely and return a JSON string for the LLM."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return json.dumps({"success": False, "error": f"Unknown tool '{name}'"})
    try:
        args = json.loads(arguments) if isinstance(arguments, str) and arguments.strip() else (arguments or {})
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
        result = func(**args)
    except TypeError as exc:      # wrong / missing argument names
        result = {"success": False, "error": f"Bad arguments for {name}: {exc}"}
    except Exception as exc:      # never let a tool crash the loop
        result = {"success": False, "error": f"{type(exc).__name__}: {exc}"}
    text = json.dumps(result, ensure_ascii=False)
    if len(text) > TOOL_RESULT_CHAR_LIMIT:
        text = text[:TOOL_RESULT_CHAR_LIMIT] + '... [truncated]"}'
    return text


class FileAssistant:
    def __init__(self, api_key: str | None = None, model: str | None = None, verbose: bool = True):
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY")
        if not self.api_key:
            raise RuntimeError("Set the OPENROUTER_API_KEY environment variable (see README).")
        self.model = model or os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL)
        self.verbose = verbose
        self.messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _call_llm(self) -> dict:
        payload = {"model": self.model, "messages": self.messages, "tools": TOOLS, "tool_choice": "auto"}
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        last_error = ""
        for attempt in range(3):  # free models are rate limited; retry briefly
            resp = requests.post(API_URL, headers=headers, json=payload, timeout=120)
            if resp.status_code in (429, 502, 503):
                last_error = f"HTTP {resp.status_code}"
                time.sleep(2 * (attempt + 1))
                continue
            if resp.status_code != 200:
                raise RuntimeError(f"OpenRouter error {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            if "choices" not in data:  # OpenRouter sometimes returns {"error": ...} with 200
                last_error = str(data.get("error", data))[:300]
                time.sleep(2 * (attempt + 1))
                continue
            return data["choices"][0]["message"]
        raise RuntimeError(f"LLM request failed after retries ({last_error})")

    def ask(self, query: str) -> str:
        """Send a user query; run tool calls until the LLM gives a final answer."""
        self.messages.append({"role": "user", "content": query})
        for _ in range(MAX_TOOL_ROUNDS):
            message = self._call_llm()
            tool_calls = message.get("tool_calls") or []
            self.messages.append(
                {k: v for k, v in message.items() if k in ("role", "content", "tool_calls") and v is not None}
                | {"role": "assistant", "content": message.get("content") or ""}
            )
            if not tool_calls:
                return message.get("content") or "(no response)"
            for call in tool_calls:
                fn = call["function"]
                if self.verbose:
                    print(f"  [tool] {fn['name']}({fn.get('arguments', '')})")
                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": execute_tool(fn["name"], fn.get("arguments", "{}")),
                    }
                )
        return "Stopped: too many tool-call rounds without a final answer."


def main(argv: list[str]) -> int:
    try:
        assistant = FileAssistant()
    except RuntimeError as exc:
        print(f"Error: {exc}")
        return 1
    if len(argv) > 1:  # one-shot mode
        print(assistant.ask(" ".join(argv[1:])))
        return 0
    print(f"File assistant ready (model: {assistant.model}). Type 'exit' to quit.")
    while True:
        try:
            query = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if query.lower() in ("exit", "quit", "q"):
            return 0
        if not query:
            continue
        try:
            print(f"\nAssistant: {assistant.ask(query)}")
        except Exception as exc:
            print(f"\nError: {exc}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
