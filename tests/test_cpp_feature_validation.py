"""Compare the optimized C++ feature pipeline against the NumPy reference."""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from test_feature_extraction import features


ROOT = Path(__file__).resolve().parents[1]
HARNESS = Path(__file__).with_name("feature_harness.cpp")
RESULTS_CSV = ROOT / "docs" / "mission3" / "data" / "feature_validation.csv"


class CppFeatureValidationTests(unittest.TestCase):
    """Compile the firmware feature header and compare it with the NumPy reference."""

    @classmethod
    def setUpClass(cls) -> None:
        """Find a host C++ compiler and build the feature harness once per class."""
        # Honor an explicit compiler choice, then fall back to common desktop compilers.
        requested = os.environ.get("CXX", "")
        compiler = shutil.which(requested) if requested else None
        compiler = compiler or shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            raise unittest.SkipTest("a C++ compiler is required for features.h validation")

        cls.temp_dir = tempfile.TemporaryDirectory(prefix="mission3-feature-")
        cls.executable = Path(cls.temp_dir.name) / ("feature_harness.exe" if os.name == "nt" else "feature_harness")
        # Compile the same header used by firmware; its relative include avoids shadowing
        # the system <features.h> header that glibc loads through its math headers.
        command = [
            compiler,
            "-std=c++11",
            "-O2",
            str(HARNESS),
            "-o",
            str(cls.executable),
        ]
        built = subprocess.run(command, capture_output=True, text=True, check=False)
        if built.returncode:
            raise RuntimeError(f"Could not compile feature harness:\n{built.stderr}")

    @classmethod
    def tearDownClass(cls) -> None:
        """Remove the temporary executable produced during class setup."""
        if hasattr(cls, "temp_dir"):
            cls.temp_dir.cleanup()

    def _compare(self, win: int, hop: int, mels: int, mfcc: int) -> None:
        """Compare representative quantised frames and persist their error metrics."""
        # Seed by configuration so failures are repeatable but the two modes use distinct noise.
        rng = np.random.default_rng(12_345 + win + mfcc)
        time = np.arange(win, dtype=np.float64) / 16_000
        # Exercise edge cases as well as broadband data, quantised exactly as i16.
        impulse = np.zeros((3, win), dtype=np.float64)
        impulse[:, win // 2] = 1.0
        raw_frames = {
            "silence": np.zeros((3, win), dtype=np.float64),
            "impulse": impulse,
            "tone_1khz": np.tile(np.sin(2.0 * np.pi * 1_000 * time), (3, 1)),
            "random_i16": rng.uniform(-0.8, 0.8, size=(9, win)),
        }
        # Reconstruct the exact signed-int16 samples the board receives.
        quantised_frames = {
            name: (np.rint(frames * 32767.0).astype("<i2").astype(np.float64) / 32767.0)
            for name, frames in raw_frames.items()
        }
        measurements: list[dict[str, str | int | float]] = []
        for signal_name, frames in quantised_frames.items():
            # Hop=win keeps the supplied independent frames as-is for this kernel test.
            reference = features(
                frames.ravel(), fs=16_000, win=win, hop=win,
                nfft=512, mels=mels, mfcc=mfcc,
            )
            input_text = str(len(frames)) + "\n" + "\n".join(
                " ".join(format(float(value), ".9g") for value in frame)
                for frame in frames
            )
            # Send the exact frame count and decimal samples expected by feature_harness.cpp.
            args = [
                str(self.executable), "16000", str(win), "512", str(mels), str(mfcc)
            ]
            result = subprocess.run(
                args, input=input_text, capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            # The C++ harness prints one space-separated feature row per input frame.
            measured = np.fromstring(result.stdout, sep=" ").reshape(reference.shape)
            maximum_error = float(np.max(np.abs(measured - reference)))
            measurements.append({
                "configuration": "25ms_13mfcc" if mfcc else "30ms_40mel",
                "signal": signal_name,
                "frames": len(frames),
                "outputs_per_frame": reference.shape[1],
                "max_abs_error": f"{maximum_error:.9g}",
            })
            self.assertLessEqual(
                maximum_error, 0.05,
                f"{signal_name}: maximum absolute error {maximum_error:.6f}",
            )

        # Keep numeric validation evidence in the Mission 3 data folder.
        RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
        existing_rows: list[dict[str, str]] = []
        if RESULTS_CSV.is_file():
            with RESULTS_CSV.open(newline="", encoding="utf-8") as source:
                existing_rows = [
                    row for row in csv.DictReader(source)
                    if row["configuration"] != measurements[0]["configuration"]
                ]
        with RESULTS_CSV.open("w", newline="", encoding="utf-8") as destination:
            fieldnames = ["configuration", "signal", "frames", "outputs_per_frame", "max_abs_error"]
            writer = csv.DictWriter(destination, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(existing_rows)
            writer.writerows(measurements)

    def test_default_log_mel_is_within_005_db(self) -> None:
        """Validate the documented default log-mel configuration against NumPy."""
        # Validate the README/default 30 ms framing and 40-band log-mel output.
        self._compare(win=480, hop=320, mels=40, mfcc=0)

    def test_25ms_window_and_13_mfcc_are_within_005_db(self) -> None:
        """Validate the optional shorter-window MFCC configuration against NumPy."""
        # Validate the shorter-window optional MFCC configuration independently.
        self._compare(win=400, hop=160, mels=40, mfcc=13)


if __name__ == "__main__":
    unittest.main()
