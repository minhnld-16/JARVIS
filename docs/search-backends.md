# Web search backends

Answer modes (`search`, `news`, `research`, `price`, `compare`) try:

1. Antigravity CLI (`agy`), using the Google account already signed in there.
2. Gemini API with Google Search grounding, using the existing Jarvis API key.
3. DuckDuckGo, keeping the existing search/news implementations.

The structured `search_results`, `news_results`, and image helpers still use
DDG: their callers expect result rows rather than a generated answer.

The CLI is discovered on PATH or at `~/.gemini/bin/agy.exe` (Windows) /
`~/.gemini/bin/agy` (other platforms). No token or key is copied into Jarvis.
If needed, sign in once by running `agy` interactively. Jarvis uses its cached
login in headless mode, with API-key authentication disabled for that child
process only. The installed CLI must support the flags listed by `agy --help`.

CLI calls run with a 30-second deadline and a three-second process shutdown
margin. Concurrent CLI searches fall through to the API rather than queueing.
Unavailable CLI, expired login, timeout, failed status, missing web-search tool
activity, or missing source URL all fall through to the existing backends.
The account's own quota still applies. Startup news waits up to 45 seconds
asynchronously so the old eight-second wait doesn't discard CLI answers.

Each CLI call gets an empty temporary workspace and session-only permissions
for reading web pages. Local file reads/writes, terminal commands, browser
control and MCP calls are denied. Persistent CLI and Jarvis settings are not
rewritten. A completed `search_web` event and a source URL are required; this
does not independently verify every claim in the generated answer.

Implementation: `core/antigravity_search.py`, exposed via
`core.gemini.search_cli`, and routed by `actions/web_search.py`.

CLI protocol documentation: <https://antigravity.google/docs/cli/headless/>.

Run routing/authentication/timeout regression checks with:

```powershell
python -m unittest discover -s tests -p test_antigravity_search.py -v
```
