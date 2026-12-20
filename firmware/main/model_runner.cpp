#include "model_runner.h"
#include "features.h"
#include "esp_timer.h"
#include "generated/norm_constants.h"
#include "generated/v1_fp32.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#if __has_include("tensorflow/lite/micro/schema/schema_generated.h")
#include "tensorflow/lite/micro/schema/schema_generated.h"
#else
#include "tensorflow/lite/schema/schema_generated.h"
#endif
#include <cmath>
#include <cstring>
#include <new>
namespace mct {
namespace {
alignas(16) uint8_t arena[kArenaBytes];
tflite::MicroMutableOpResolver<2> resolver;
tflite::MicroInterpreter* interpreter=nullptr;
alignas(tflite::MicroInterpreter) uint8_t interpreter_storage[sizeof(tflite::MicroInterpreter)];
float feature[17];
}
bool model_init(){
    const auto* model=tflite::GetModel(v1_fp32);
    if(model->version()!=TFLITE_SCHEMA_VERSION)return false;
    if(resolver.AddFullyConnected()!=kTfLiteOk||resolver.AddSoftmax()!=kTfLiteOk)return false;
    interpreter=new(interpreter_storage)tflite::MicroInterpreter(model,resolver,arena,sizeof(arena));
    if(interpreter->AllocateTensors()!=kTfLiteOk)return false;
    const auto* in=interpreter->input(0);const auto* out=interpreter->output(0);
    return in->type==kTfLiteFloat32&&out->type==kTfLiteFloat32&&in->dims->size==2&&in->dims->data[0]==1&&in->dims->data[1]==17&&out->dims->size==2&&out->dims->data[0]==1&&out->dims->data[1]==4;
}
void normalize_features(const float* f,float* z){for(int j=0;j<17;++j)z[j]=(f[j]-norm_mean[j])/norm_std[j];}
bool predict(const float* raw,Prediction& result,float* feature_out){
    if(!interpreter)return false;
    const int64_t t0=esp_timer_get_time();
    if(!features(raw,feature))return false;
    const int64_t t1=esp_timer_get_time();
    float* in=interpreter->input(0)->data.f;normalize_features(feature,in);
    for(int j=0;j<17;++j)if(!std::isfinite(in[j]))return false;
    const int64_t t2=esp_timer_get_time();
    if(interpreter->Invoke()!=kTfLiteOk)return false;
    const int64_t t3=esp_timer_get_time();
    const float* out=interpreter->output(0)->data.f;int best=0;
    for(int j=0;j<4;++j){if(!std::isfinite(out[j]))return false;if(out[j]>out[best])best=j;}
    result={best,out[best],t1-t0,t2-t1,t3-t2};
    if(feature_out)std::memcpy(feature_out,feature,sizeof(feature));
    return result.confidence>=0&&result.confidence<=1;
}
}
