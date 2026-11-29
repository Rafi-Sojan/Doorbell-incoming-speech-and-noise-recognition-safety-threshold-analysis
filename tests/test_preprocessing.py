"""Audio framing and windowing used by the Mission 3 feature pipeline."""

from __future__ import annotations

import unittest

import numpy as np


def frame_signal(samples: np.ndarray, win: int, hop: int) -> np.ndarray:
    """Return complete, overlapping frames starting at k * hop."""
    # Convert array-like inputs once so shape checks and returned dtype are predictable.
    signal = np.asarray(samples)
    if signal.ndim != 1:
        raise ValueError("samples must be a one-dimensional mono signal")
    if win < 2 or hop < 1:
        raise ValueError("win must be at least 2 and hop must be positive")
    if signal.size < win:
        # Preserve the input dtype while representing the absence of complete frames.
        return np.empty((0, win), dtype=signal.dtype)

    # sliding_window_view creates each complete window; the stride selects hop-spaced starts.
    windows = np.lib.stride_tricks.sliding_window_view(signal, win)
    return np.ascontiguousarray(windows[::hop])


def window_frames(frames: np.ndarray) -> np.ndarray:
    """Apply the symmetric Hann window used by numpy.hanning and the board."""
    frame_array = np.asarray(frames)
    if frame_array.ndim != 2 or frame_array.shape[1] < 2:
        raise ValueError("frames must be a 2D array with at least two samples per frame")
    # Broadcasting applies the same symmetric window independently to every row.
    return frame_array * np.hanning(frame_array.shape[1])


def preprocess_signal(samples: np.ndarray, win: int, hop: int) -> np.ndarray:
    """Frame a mono signal and apply the Hann window to each complete frame."""
    return window_frames(frame_signal(samples, win=win, hop=hop))


class FramingTests(unittest.TestCase):
    """Verify hop spacing, tail handling, empty inputs, and Hann coefficients."""

    def test_whole_frames_use_hop_spaced_starts(self) -> None:
        """Check that complete windows begin at successive hop offsets."""
        # A hop of three should produce starts at 0, 3, and 6 for four-sample frames.
        samples = np.arange(11, dtype=np.float32)

        frames = frame_signal(samples, win=4, hop=3)

        np.testing.assert_array_equal(
            frames,
            np.array([[0, 1, 2, 3], [3, 4, 5, 6], [6, 7, 8, 9]], dtype=np.float32),
        )

    def test_incomplete_tail_is_discarded(self) -> None:
        """Check that a final partial window is omitted."""
        # The final two samples cannot form a complete four-sample frame.
        frames = frame_signal(np.arange(6), win=4, hop=4)

        self.assertEqual(frames.shape, (1, 4))
        np.testing.assert_array_equal(frames[0], np.arange(4))

    def test_short_signal_produces_no_frames(self) -> None:
        """Check that input shorter than one window returns no frames."""
        # A signal shorter than one window returns a correctly shaped empty result.
        self.assertEqual(frame_signal(np.arange(3), win=4, hop=2).shape, (0, 4))

    def test_hann_window_matches_numpy_definition(self) -> None:
        """Compare windowed unit frames directly with NumPy's symmetric Hann."""
        # Unit-valued frames make the output directly equal to the Hann coefficients.
        frames = np.ones((2, 8), dtype=np.float32)

        windowed = window_frames(frames)

        np.testing.assert_allclose(windowed, np.tile(np.hanning(8), (2, 1)), atol=1e-7)
        self.assertAlmostEqual(float(windowed[0, 0]), 0.0, places=7)
        self.assertAlmostEqual(float(windowed[0, -1]), 0.0, places=7)


if __name__ == "__main__":
    unittest.main()
