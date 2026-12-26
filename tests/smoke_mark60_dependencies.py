"""Run with python tests/smoke_mark60_dependencies.py. Uses synthetic speech only."""
import hashlib
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_yara():
    from plugins import yara_scanner as y
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d) / "Thư mục thử"
        folder.mkdir()
        file = folder / "kiểm tra.txt"
        file.write_text("Jarvis test", encoding="utf-8")
        for profile in ["quick", "email", "maldocs", "malware", "full"]:
            result = y.handler({"action": "scan_file", "file_path": str(file), "profile": profile})
            assert result["status"] == "ok", result["spoken_summary"]
            data = result["data"]
            assert data["sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()
            assert data["verdict"] == "CLEAN"
            print("YARA", profile, data["verdict"], "skipped rules", data["skipped_rules"])
        with (folder / "large.txt").open("wb") as f:
            f.truncate(36 * 1024 * 1024)
        result = y.handler({"action": "scan_folder", "folder_path": str(folder)})
        print(result["spoken_summary"])
        assert result["status"] == "partial" and result["data"]["files_scanned"] == 1


def test_voice():
    import subprocess
    import os
    import time
    from unittest.mock import patch
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    from resemblyzer import VoiceEncoder, preprocess_wav
    from core.voice_lock_vad import VoiceLockVAD
    from core.live_mic_gate import LiveMicGate
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        sample = root / "test.wav"
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", """
            $ErrorActionPreference = 'Stop'
            Add-Type -AssemblyName System.Speech
            $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
            $s.SetOutputToWaveFile($env:JARVIS_SAMPLE_FILE)
            $s.Speak('Jarvis, show my study notes for tomorrow. Open the network radar.')
            $s.Dispose()
        """], env={**os.environ, "JARVIS_SAMPLE_FILE": str(sample)}, check=True, timeout=20)
        sr, pcm = wavfile.read(sample)
        audio = resample_poly(pcm.astype(np.float32) / 32768, 16000, sr)
        audio = audio.astype(np.float32)
        owner = root / "test_owner.npy"
        cfg = root / "settings.json"
        cfg.write_text('{"enable_voice_lock": true}')
        embedding = VoiceEncoder("cpu").embed_utterance(preprocess_wav(audio, source_sr=16000))
        assert embedding.shape == (256,)
        np.save(owner, embedding)
        gate = VoiceLockVAD(voiceprint_path=owner)
        result = gate.check_audio(audio, config_path=cfg)
        print("Speech", result)
        assert gate._vad_model is not None and result.allowed and result.similarity > .95
        assert not gate.has_speech(np.zeros_like(audio))
        assert not gate.has_speech(np.random.default_rng(1).normal(0, .05, audio.size).astype(np.float32))
        other = root / "test_other.npy"
        np.save(other, -embedding)
        result = VoiceLockVAD(voiceprint_path=other).check_audio(audio, config_path=cfg)
        print("Mismatch", result)
        assert not result.allowed
        np.save(other, np.zeros(8, dtype=np.float32))
        assert not VoiceLockVAD(voiceprint_path=other).check_audio(audio, config_path=cfg).allowed
        with patch("core.live_mic_gate.is_voice_lock_enabled", return_value=True), \
             patch("core.voice_lock_vad.is_voice_lock_enabled", return_value=True):
            live = LiveMicGate(voiceprint_path=owner, check_interval_s=.15)
            try:
                start = time.monotonic()
                pcm = (np.clip(audio, -1, .999) * 32768).astype(np.int16)
                for offset in range(0, len(pcm), 1024):
                    if live.should_stream(pcm[offset:offset+1024, None]):
                        print("Live voice gate opened after", round(time.monotonic()-start,2), "seconds")
                        break
                    time.sleep(1024/16000)
                else:
                    raise AssertionError("Live voice gate did not open")
            finally:
                live.stop()
                live._worker.join(timeout=5)
                assert not live._worker.is_alive()


if __name__ == "__main__":
    test_yara()
    test_voice()
