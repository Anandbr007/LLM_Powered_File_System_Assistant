# LLM-Powered File System Assistant

```
fs_tools.py             Part A - read_file, list_files, write_file, search_in_file
llm_file_assistant.py   Part B - OpenRouter tool-calling loop + CLI
make_sample_resumes.py  Generates the 8 dummy resumes (PDF/DOCX/TXT)
resumes/                Sample data (fictional people)
requirements.txt
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

1. Create a free account and an API key at https://openrouter.ai/settings/keys
2. Export it:
   ```bash
   export OPENROUTER_API_KEY=sk-or-...        # Windows PowerShell: $env:OPENROUTER_API_KEY="sk-or-..."
   ```
3. (Optional) Pin a model. The default `openrouter/free` auto-picks any free model
   that supports tool calling. Free models rotate, so if you want a fixed one:
   ```bash
   export OPENROUTER_MODEL="meta-llama/llama-3.3-70b-instruct:free"
   ```
   Free tier limits: about 20 requests/minute and a daily request cap. The code retries on 429s.

## Usage

Interactive chat:
```bash
python llm_file_assistant.py
```
One-shot:
```bash
python llm_file_assistant.py "Read all resumes in the resumes folder and list each candidate's job title"
python llm_file_assistant.py "Find resumes mentioning Python experience"
python llm_file_assistant.py "Create a summary file for resume_john_doe.pdf"
```
Summaries are written to `summaries/` and each tool call is printed as `[tool] name(args)`.

## Using the tools directly

```python
import fs_tools
fs_tools.list_files("resumes", ".pdf")
fs_tools.read_file("resumes/resume_john_doe.pdf")["content"]
fs_tools.search_in_file("resumes/resume_priya_sharma.docx", "python")
fs_tools.write_file("summaries/x.txt", "hello")
```

| Tool | Returns |
|---|---|
| `read_file(filepath)` | `{success, content, truncated, metadata{name, extension, size_bytes, modified, word_count, ...}}` |
| `list_files(directory, extension=None)` | list of `{name, path, size_bytes, modified}` |
| `write_file(filepath, content)` | `{success, filepath, bytes_written, overwritten}` (creates folders) |
| `search_in_file(filepath, keyword)` | `{success, match_count, matches[{line, position, context}]}` (case-insensitive) |

Every tool returns `{"success": False, "error": "..."}` instead of raising (missing
file, corrupt/encrypted PDF, unsupported type, bad arguments), so the LLM can read the
error and recover.

## Design notes

- **Tool schemas** use the OpenAI function-calling format, which OpenRouter accepts for all models.
- **Dispatch table** (`TOOL_FUNCTIONS`) maps tool names to Python functions; `execute_tool` validates JSON arguments and catches every exception.
- **Safety limits**: max 12 tool rounds per query, tool output truncated to protect the context window, `write_file` refuses `.pdf`/`.docx` (text only).
- The HTTP call uses `requests` directly, so no vendor SDK is needed.


