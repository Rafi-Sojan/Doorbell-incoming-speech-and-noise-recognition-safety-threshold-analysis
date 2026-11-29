// Small host-side bridge that exercises the exact FeaturePipeline in features.h.
#include <cstdio>
#include <cstdlib>
#include <vector>

// Use a relative include so this folder does not shadow the system <features.h> header on Linux.
#include "../doorbell_board_starter/features.h"

int main(int argc, char **argv) {
  // Exit codes distinguish invalid arguments, configuration failures, and incomplete input.
  // The host harness takes sample rate, frame size, FFT size, mel count, and MFCC count.
  if (argc != 6) return 2;

  // Build the same feature configuration used by the Python comparison test.
  FeatCfg cfg;
  cfg.fs = std::atoi(argv[1]);
  cfg.win = std::atoi(argv[2]);
  cfg.nfft = std::atoi(argv[3]);
  cfg.mels = std::atoi(argv[4]);
  cfg.mfcc = std::atoi(argv[5]);

  // Allocate cached windows, filters, and FFT tables before processing any frames.
  FeaturePipeline pipeline;
  if (!pipeline.begin(cfg)) return 3;

  // Input is a frame count followed by frameCount rows of whitespace-separated samples.
  int frameCount = 0;
  if (std::scanf("%d", &frameCount) != 1 || frameCount < 0) return 4;
  std::vector<float> frame(cfg.win);
  std::vector<float> output(pipeline.outSize());
  for (int index = 0; index < frameCount; ++index) {
    // Read one complete frame, compute its feature vector, and emit one row for Python.
    for (int sample = 0; sample < cfg.win; ++sample) {
      if (std::scanf("%f", &frame[sample]) != 1) return 5;
    }
    pipeline.compute(frame.data(), output.data());
    for (size_t column = 0; column < output.size(); ++column) {
      if (column) std::putchar(' ');
      std::printf("%.9g", output[column]);
    }
    std::putchar('\n');
  }
  // Release the pipeline's allocated working buffers before exiting.
  pipeline.end();
  return 0;
}
