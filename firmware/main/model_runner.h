#pragma once
#include <cstddef>
#include <cstdint>
namespace mct {
constexpr size_t kArenaBytes=32768;
struct Prediction{int class_index;float confidence;int64_t feature_us,normalize_us,inference_us;};
bool model_init();
bool predict(const float* raw,Prediction& result,float* feature_out=nullptr);
void normalize_features(const float* feature,float* normalized);
}
