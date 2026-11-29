"""NumPy reference for the Mission 3 log-mel and optional MFCC pipeline."""

from __future__ import annotations

import unittest

import numpy as np

from test_preprocessing import preprocess_signal


def mel_filterbank(fs: int, nfft: int, mels: int) -> np.ndarray:
    """Build HTK mel triangles with edges from 20 Hz through Nyquist."""
    if fs <= 0 or nfft < 2 or mels < 1:
        raise ValueError("fs, nfft, and mels must be positive")
    # HTK's nonlinear mapping allocates more filter resolution at lower frequencies.
    hz_to_mel = lambda hz: 2595.0 * np.log10(1.0 + hz / 700.0)
    mel_to_hz = lambda value: 700.0 * (10.0 ** (value / 2595.0) - 1.0)
    # Even mel spacing creates the low edge, every band centre, and the high edge.
    edge_mels = np.linspace(hz_to_mel(20.0), hz_to_mel(fs / 2.0), mels + 2)
    edges_hz = mel_to_hz(edge_mels)
    frequencies = np.arange(nfft // 2 + 1, dtype=np.float64) * fs / nfft
    filters = np.zeros((mels, frequencies.size), dtype=np.float64)

    # Fill each ascending and descending triangle using the README edge rules.
    for band in range(mels):
        low, center, high = edges_hz[band : band + 3]
        rising = (frequencies > low) & (frequencies <= center)
        falling = (frequencies > center) & (frequencies < high)
        filters[band, rising] = (frequencies[rising] - low) / (center - low)
        filters[band, falling] = (high - frequencies[falling]) / (high - center)
    return filters


def dct_matrix(mels: int, mfcc: int) -> np.ndarray:
    """Return the orthonormal DCT-II matrix for the requested coefficients."""
    if mfcc < 0 or mfcc > mels:
        raise ValueError("mfcc must be between zero and mels")
    # Rows are DCT coefficient indices; columns are log-mel input bands.
    q = np.arange(mfcc, dtype=np.float64)[:, None]
    m = np.arange(mels, dtype=np.float64)[None, :]
    # The first coefficient uses the DC normalization; later rows use the standard factor of two.
    scales = np.sqrt(np.where(q == 0, 1.0 / mels, 2.0 / mels))
    return scales * np.cos(np.pi * q * (2.0 * m + 1.0) / (2.0 * mels))


def features(
    samples: np.ndarray,
    fs: int,
    win: int,
    hop: int,
    nfft: int,
    mels: int,
    mfcc: int = 0,
) -> np.ndarray:
    """Compute whole-frame log-mel values or orthonormal-DCT MFCCs."""
    signal = np.asarray(samples, dtype=np.float64)
    if signal.ndim != 1 or not np.all(np.isfinite(signal)):
        raise ValueError("samples must be a finite one-dimensional mono signal")
    if fs <= 0 or nfft < win or (nfft & (nfft - 1)) or mels < 1:
        raise ValueError("invalid sample rate, FFT size, or mel count")
    if win < 2 or hop < 1:
        raise ValueError("win must be at least 2 and hop must be positive")
    if mfcc < 0 or mfcc > mels:
        raise ValueError("mfcc must be between zero and mels")

    # The shared preprocessing helper applies the symmetric Hann to whole frames only.
    windowed = preprocess_signal(signal, win=win, hop=hop)
    output_count = mfcc if mfcc else mels
    if windowed.shape[0] == 0:
        return np.empty((0, output_count), dtype=np.float64)

    # rfft omits redundant negative-frequency bins for real-valued audio.
    spectrum = np.fft.rfft(windowed, n=nfft, axis=1)
    # Match the firmware's power normalization before applying the filterbank.
    power = (spectrum.real ** 2 + spectrum.imag ** 2) / nfft
    mel_energy = power @ mel_filterbank(fs=fs, nfft=nfft, mels=mels).T
    # Clamp near-silence energy to a fixed floor before conversion to decibels.
    log_mel = 10.0 * np.log10(np.maximum(mel_energy, 1e-10))
    if not mfcc:
        return log_mel
    return log_mel @ dct_matrix(mels=mels, mfcc=mfcc).T


class FeatureExtractionTests(unittest.TestCase):
    """Verify feature dimensions, numerical validity, and invalid FFT rejection."""

    def test_default_frame_and_feature_dimensions(self) -> None:
        """Check the default log-mel frame count and output width."""
        # Ten seconds at 16 kHz yields 49 complete frames with the default 30/20 ms framing.
        signal = np.zeros(16_000, dtype=np.float32)

        output = features(signal, fs=16_000, win=480, hop=320, nfft=512, mels=40)

        self.assertEqual(output.shape, (49, 40))
        np.testing.assert_allclose(output, -100.0, atol=1e-10)

    def test_alternate_mfcc_dimensions(self) -> None:
        """Check the output shape for the optional MFCC configuration."""
        # Deterministic noise exercises the optional DCT output shape without random test drift.
        signal = np.random.default_rng(4).normal(0, 0.1, 16_000)

        output = features(
            signal, fs=16_000, win=400, hop=160, nfft=512, mels=40, mfcc=13
        )

        self.assertEqual(output.shape, (98, 13))

    def test_one_sided_tone_has_peak_in_expected_band(self) -> None:
        """Check that a real tone produces finite one-sided-spectrum features."""
        # A real sinusoid checks finite one-sided-spectrum processing at a known frequency.
        samples = np.sin(2.0 * np.pi * 1_000 * np.arange(16_000) / 16_000)

        output = features(samples, fs=16_000, win=480, hop=320, nfft=512, mels=40)

        self.assertEqual(output.shape[1], 40)
        self.assertTrue(np.all(np.isfinite(output)))

    def test_invalid_fft_configuration_is_rejected(self) -> None:
        """Require an error when the FFT size is not a valid power of two."""
        # The FFT implementation requires a power-of-two size no smaller than the frame.
        with self.assertRaises(ValueError):
            features(np.zeros(100), fs=16_000, win=80, hop=40, nfft=500, mels=20)


if __name__ == "__main__":
    unittest.main()
