// features.h -- optimized board feature pipeline (Mission 3)
// It follows the definition in your handout exactly:
//   frame -> Hann (symmetric, numpy.hanning) -> zero-pad to nfft -> |FFT|^2 / nfft
//   -> HTK mel triangles, 20 Hz .. fs/2 -> 10*log10(max(m,1e-10)) -> optional DCT-II (ortho)
// Pure C++, no Arduino calls, so it also compiles on a laptop for testing.
//
// The original starter used a direct DFT. Mission 3 uses a radix-2 FFT and cached
// twiddles to reduce per-frame work while preserving the documented feature recipe.
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static const double FEATURE_PI = 3.14159265358979323846;

struct FeatCfg {
  // Defaults match the documented 16 kHz, 30 ms frame, 20 ms hop, 512-point FFT, 40-mel mode.
  int fs = 16000, win = 480, hop = 320, nfft = 512, mels = 40, mfcc = 0;
};

class FeaturePipeline {
 public:
  FeatCfg c;
  bool ok = false;

  // Validate the settings, allocate working arrays, and cache reusable transforms.
  bool begin(const FeatCfg &cfg) {
    // Reinitialization is safe: discard prior buffers before accepting a new configuration.
    end();
    c = cfg;
    // Reject unsupported dimensions before calculating sizes or allocating working memory.
    if (c.nfft < 16 || c.nfft > 2048 || (c.nfft & (c.nfft - 1)) || c.win > c.nfft || c.win < 2 ||
        c.hop < 1 || c.mels < 1 || c.mels > 128 || c.mfcc < 0 || c.mfcc > c.mels) return false;
    // A real-valued frame has this many unique nonnegative-frequency bins.
    nb = c.nfft / 2 + 1;
    window = alloc(c.win); re = alloc(c.nfft); im = alloc(c.nfft); pw = alloc(nb);
    twiddleRe = alloc(c.nfft / 2); twiddleIm = alloc(c.nfft / 2);
    melw = alloc((size_t)c.mels * nb); melv = alloc(c.mels);

    if (c.mfcc) dct = alloc((size_t)c.mfcc * c.mels);
    if (!window || !re || !im || !pw || !twiddleRe || !twiddleIm || !melw || !melv ||
        (c.mfcc && !dct)) { end(); return false; }
    // Precompute one symmetric Hann coefficient per sample for reuse on every frame.
    for (int n = 0; n < c.win; n++)
      window[n] = 0.5f - 0.5f * cosf(2.0f * (float)FEATURE_PI * n / (c.win - 1));
    // HTK mel filterbank
    auto hz2mel = [](double f) { return 2595.0 * log10(1.0 + f / 700.0); };
    auto mel2hz = [](double m) { return 700.0 * (pow(10.0, m / 2595.0) - 1.0); };
    double m0 = hz2mel(20.0), m1 = hz2mel(c.fs / 2.0);
    double *edge = (double *)malloc(sizeof(double) * (c.mels + 2));
    if (!edge) { end(); return false; }
    for (int i = 0; i < c.mels + 2; i++) edge[i] = mel2hz(m0 + (m1 - m0) * i / (c.mels + 1));
    // Sample each triangular filter at FFT-bin frequencies and cache its weights.
    for (int m = 0; m < c.mels; m++)
      for (int k = 0; k < nb; k++) {
        double f = (double)k * c.fs / c.nfft, lo = edge[m], ce = edge[m + 1], hi = edge[m + 2], w = 0;
        if (f > lo && f <= ce) w = (f - lo) / (ce - lo);
        else if (f > ce && f < hi) w = (hi - f) / (hi - ce);
        melw[(size_t)m * nb + k] = (float)w;
      }
    free(edge);
    // Cache one full set of negative-angle twiddles; compute() reuses them for every frame.
    for (int k = 0; k < c.nfft / 2; k++) {
      float a = -2.0f * (float)FEATURE_PI * k / c.nfft;
      twiddleRe[k] = cosf(a);
      twiddleIm[k] = sinf(a);
    }
    // Cache the orthonormal DCT-II matrix only when MFCC output is requested.
    for (int q = 0; q < c.mfcc; q++)
      for (int m = 0; m < c.mels; m++)
        dct[(size_t)q * c.mels + m] = (float)((q == 0 ? sqrt(1.0 / c.mels) : sqrt(2.0 / c.mels)) *
                                              cos(FEATURE_PI * q * (2 * m + 1) / (2.0 * c.mels)));
    ok = true;
    return true;
  }

  // Report the number of values emitted for the selected log-mel or MFCC mode.
  int outSize() const { return c.mfcc ? c.mfcc : c.mels; }

  // frame: c.win float samples (already dequantised). out: outSize() floats.
  // Apply the shared feature recipe to one frame and write the selected output vector.
  void compute(const float *frame, float *out) {
    if (!ok || !frame || !out) return;
    // Apply the cached window and zero-pad the frame to the configured FFT length.
    for (int n = 0; n < c.win; n++) { re[n] = frame[n] * window[n]; im[n] = 0; }
    for (int n = c.win; n < c.nfft; n++) { re[n] = 0; im[n] = 0; }
    fft();
    // Convert FFT bins to normalized power before integrating mel-band energy.
    for (int k = 0; k < nb; k++) pw[k] = (re[k] * re[k] + im[k] * im[k]) / c.nfft;
    for (int m = 0; m < c.mels; m++) {
      const float *w = melw + (size_t)m * nb; float s = 0;
      for (int k = 0; k < nb; k++) s += w[k] * pw[k];
      melv[m] = 10.0f * log10f(s > 1e-10f ? s : 1e-10f);
    }
    // Log-mel values are returned directly unless MFCC coefficients were requested.
    if (!c.mfcc) { memcpy(out, melv, sizeof(float) * c.mels); return; }
    // Project the log-mel vector through each cached DCT row to produce MFCCs.
    for (int q = 0; q < c.mfcc; q++) {
      const float *d = dct + (size_t)q * c.mels; float s = 0;
      for (int m = 0; m < c.mels; m++) s += d[m] * melv[m];
      out[q] = s;
    }
  }

  // Free cached and working arrays; safe to call after partial initialization.
  void end() {
    // free() accepts null pointers, so this also cleans up a partial allocation failure.
    float **ps[] = {&window, &re, &im, &pw, &twiddleRe, &twiddleIm, &melw, &melv, &dct};
    for (auto p : ps) { free(*p); *p = nullptr; }
    nb = 0;
    ok = false;
  }
  ~FeaturePipeline() { end(); }

 private:
  int nb = 0;
  float *window = nullptr, *re = nullptr, *im = nullptr, *pw = nullptr,
        *twiddleRe = nullptr, *twiddleIm = nullptr, *melw = nullptr, *melv = nullptr,
        *dct = nullptr;

  // Allocate one zero-unspecified float workspace of the requested element count.
  static float *alloc(size_t n) { return (float *)malloc(sizeof(float) * n); }

  // In-place radix-2 decimation-in-time FFT. Bit reversal puts inputs in the
  // order needed by the butterfly stages; cached twiddles avoid trig per frame.
  void fft() {
    const int n = c.nfft;
    int j = 0;
    for (int i = 1; i < n; i++) {
      int bit = n >> 1;
      while (j & bit) { j ^= bit; bit >>= 1; }
      j ^= bit;
      if (i < j) {
        float temp = re[i]; re[i] = re[j]; re[j] = temp;
        temp = im[i]; im[i] = im[j]; im[j] = temp;
      }
    }

    for (int len = 2; len <= n; len <<= 1) {
      const int half = len >> 1;
      const int twiddleStep = n / len;
      for (int base = 0; base < n; base += len) {
        for (int k = 0; k < half; k++) {
          const int even = base + k;
          const int odd = even + half;
          const int twiddle = k * twiddleStep;
          const float wr = twiddleRe[twiddle], wi = twiddleIm[twiddle];
          const float tr = wr * re[odd] - wi * im[odd];
          const float ti = wr * im[odd] + wi * re[odd];
          const float er = re[even], ei = im[even];
          re[even] = er + tr; im[even] = ei + ti;
          re[odd] = er - tr; im[odd] = ei - ti;
        }
      }
    }
  }
};
