#pragma once
#include <cstddef>
namespace mct {
constexpr size_t kSamples=2048;
constexpr size_t kFeatures=17;
// Same v1 equations as Python. Fixed float FFT workspace, double reductions.
// All samples/features are float32; no per-window allocation.
bool features(const float* samples,float* output);
}
