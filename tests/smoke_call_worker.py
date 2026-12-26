"""Start/ping/stop the real voice-call brain with account config and dispatch disabled."""
import asyncio
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from jarvis_call_bridge import BrainWorkerClient


async def main():
    with tempfile.TemporaryDirectory() as directory:
        wrapper = Path(directory) / "offline_worker.py"
        wrapper.write_text(
            "import sys\n"
            f"sys.path.insert(0, {str(ROOT)!r})\n"
            "from unittest.mock import patch\n"
            "from memory import config_manager\n"
            "with patch.object(config_manager, 'load_api_keys', return_value={}), "
            "patch.object(config_manager, 'get_plugin_config', return_value={}), "
            "patch.object(config_manager, 'get_plugin_enabled', return_value=True), "
            "patch('core.intent_dispatcher.get_intent_dispatcher', return_value=None), "
            "patch.dict('os.environ', {'GROQ_API_KEY': ''}):\n"
            "    import jarvis_brain_worker as worker\n"
            "    worker.main()\n", encoding="utf-8")
        client = BrainWorkerClient(sys.executable, wrapper)
        try:
            ready = await client.start()
            assert ready["event"] == "ready", ready
            assert ready["plugins_count"] >= 92, ready
            assert await client.ping()
            reply = await client.request({"cmd": "text", "text": "hello jarvis"})
            assert reply["ok"] and reply["reply"], reply
            assert reply["tool"] == "instant_fast_path", reply
        finally:
            await client.close()
        assert client.proc.returncode == 0, client.proc.returncode
        print("CALL_WORKER_SMOKE_OK: real worker start/ping/local reply/shutdown; no accounts or calls.")


if __name__ == "__main__":
    asyncio.run(main())
