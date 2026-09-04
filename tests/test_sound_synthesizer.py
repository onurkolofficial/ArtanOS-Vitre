import sys
import unittest
import os
import io
import wave
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.services.sound_synthesizer import SoundSynthesizer, sound_synthesizer
from src.vitre_shell.services.audio import audio_service
from src.vitre_shell.bridge import ServiceBridge


class TestSoundSynthesizer(unittest.TestCase):
    def setUp(self):
        self.synth = SoundSynthesizer()

    def test_synthesize_wav_headers(self):
        """Verifies that all 8 sound types generate valid 16-bit PCM WAV buffers."""
        sound_types = ["test", "chime", "startup", "notification", "click", "alert", "trash", "device", "app"]
        for st in sound_types:
            wav_bytes = self.synth.synthesize(st)
            self.assertGreater(len(wav_bytes), 100, f"Synthesized {st} is too small")

            # Parse WAV
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1, f"{st} should be mono")
                self.assertEqual(wf.getsampwidth(), 2, f"{st} should be 16-bit")
                self.assertEqual(wf.getframerate(), 44100, f"{st} should be 44.1kHz")
                n_frames = wf.getnframes()
                self.assertGreater(n_frames, 0, f"{st} has 0 frames")
                raw = wf.readframes(n_frames)
                self.assertEqual(len(raw), n_frames * 2)

    def test_cache_and_file_generation(self):
        """Verifies that sound files are properly saved and cached to disk."""
        path = self.synth.get_wav_path("notification")
        self.assertTrue(os.path.exists(path))
        self.assertTrue(path.endswith(".wav"))

        # Second call returns identical path
        path2 = self.synth.get_wav_path("notification")
        self.assertEqual(path, path2)

    def test_audio_service_integration(self):
        """Tests AudioService.play_sound, test_sound, and play_sound_file."""
        # Active volume
        audio_service.set_volume(75)
        self.assertFalse(audio_service.is_muted)

        res = audio_service.play_sound("test")
        self.assertTrue(res)

        res_chime = audio_service.play_sound("chime")
        self.assertTrue(res_chime)

        # Muted volume should not play
        audio_service.toggle_mute(show_osd=False)
        self.assertTrue(audio_service.is_muted)
        self.assertFalse(audio_service.play_sound("test"))
        audio_service.toggle_mute(show_osd=False)

        # File mapping
        audio_service.play_sound_file("desktop-login.oga")
        audio_service.play_sound_file("message-new-instant.oga")
        audio_service.play_sound_file("dialog-warning.oga")

    def test_bridge_play_sound(self):
        """Tests Bridge.play_sound wrapper."""
        bridge = ServiceBridge(poll_ms=10000)
        played = bridge.play_sound("notification")
        self.assertTrue(played)


if __name__ == "__main__":
    unittest.main()
