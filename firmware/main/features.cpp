#include "features.h"
#include <algorithm>
#include <cmath>

namespace mct {
namespace {
constexpr double kPi=3.1415926535897932384626433832795;
constexpr double kEps=1e-12;
// Called by one worker/parity task only. Never place these arrays on task stack.
alignas(16) float re[kSamples],im[kSamples];
double power[kSamples/2];
float hann[kSamples],twiddle_re[kSamples/2],twiddle_im[kSamples/2];
bool initialized=false;
void initialize() {
    if(initialized)return;
    for(size_t i=0;i<kSamples;++i)hann[i]=static_cast<float>(.5*(1-std::cos(2*kPi*i/(kSamples-1))));
    for(size_t i=0;i<kSamples/2;++i){twiddle_re[i]=static_cast<float>(std::cos(-2*kPi*i/kSamples));twiddle_im[i]=static_cast<float>(std::sin(-2*kPi*i/kSamples));}
    initialized=true;
}
void fft() {
    for (size_t i=1,j=0;i<kSamples;++i) {
        size_t bit=kSamples>>1;
        for (;j&bit;bit>>=1)j^=bit;
        j^=bit;
        if(i<j){std::swap(re[i],re[j]);std::swap(im[i],im[j]);}
    }
    for(size_t len=2;len<=kSamples;len<<=1) {
        for(size_t start=0;start<kSamples;start+=len) {
            for(size_t j=0;j<len/2;++j) {
                const size_t twiddle=j*kSamples/len;
                const float wr=twiddle_re[twiddle],wi=twiddle_im[twiddle];
                const size_t a=start+j,b=a+len/2;
                const float tr=wr*re[b]-wi*im[b],ti=wr*im[b]+wi*re[b];
                const float ar=re[a],ai=im[a];
                re[a]=ar+tr;im[a]=ai+ti;re[b]=ar-tr;im[b]=ai-ti;
            }
        }
    }
}
double constant_hann_power(double amplitude,size_t k) {
    // Exact DFT of a constant times the symmetric Hann. This avoids making
    // near-zero spectral spread depend on float FFT roundoff for DC fixtures.
    // It evaluates the same mathematical v1 spectrum, not a zero override.
    const double omega=2*kPi*k/kSamples,window_omega=2*kPi/(kSamples-1);
    double real=0,imag=0;
    for(double w:{omega-window_omega,omega+window_omega}) {
        const double magnitude=std::sin(kSamples*w/2)/std::sin(w/2);
        const double phase=-static_cast<double>(kSamples-1)*w/2;
        real+=magnitude*std::cos(phase);imag+=magnitude*std::sin(phase);
    }
    const double scale=amplitude*amplitude/16;
    return scale*(real*real+imag*imag);
}
}

bool features(const float* x,float* out) {
    initialize();
    double mu=0,square=0,abs_sum=0,peak=0;
    float lo=x[0],hi=x[0];
    for(size_t i=0;i<kSamples;++i) {
        if(!std::isfinite(x[i]))return false;
        mu+=x[i];square+=static_cast<double>(x[i])*x[i];
        abs_sum+=std::fabs(x[i]);peak=std::max(peak,static_cast<double>(std::fabs(x[i])));
        lo=std::min(lo,x[i]);hi=std::max(hi,x[i]);
        re[i]=x[i]*hann[i];im[i]=0;
    }
    mu/=kSamples;double m2=0,m3=0,m4=0;
    for(size_t i=0;i<kSamples;++i){const double d=x[i]-mu;const double d2=d*d;m2+=d2;m3+=d2*d;m4+=d2*d2;}
    m2/=kSamples;m3/=kSamples;m4/=kSamples;
    const double rms=std::sqrt(square/kSamples),avg_abs=abs_sum/kSamples;
    const bool constant=(lo==hi);
    if(!constant)fft();
    double total=0,weighted=0,bands[3]={0,0,0},greatest=-1;size_t dominant=0;
    for(size_t k=1;k<=kSamples/2;++k) {
        const double p=constant?constant_hann_power(mu,k):static_cast<double>(re[k])*re[k]+static_cast<double>(im[k])*im[k];
        const double f=k*12000.0/kSamples;power[k-1]=p;total+=p;weighted+=f*p;
        bands[f<1000?0:(f<3000?1:2)]+=p;
        if(p>greatest){greatest=p;dominant=k;}
    }
    double centroid=0,spread=0,entropy=0;
    if(total>kEps) {
        centroid=weighted/total;
        for(size_t k=1;k<=kSamples/2;++k) {
            const double p=power[k-1]/total,delta=k*12000.0/kSamples-centroid;
            spread+=delta*delta*p;if(p>0)entropy-=p*std::log(p);
        }
        spread=std::sqrt(spread);entropy/=std::log(kSamples/2.0);
    }
    const double values[kFeatures]={mu,std::sqrt(m2),rms,peak,static_cast<double>(hi)-lo,
        m2>kEps?m3/std::pow(m2,1.5):0,m2>kEps?m4/(m2*m2)-3:0,
        peak/std::max(rms,kEps),rms/std::max(avg_abs,kEps),peak/std::max(avg_abs,kEps),
        centroid,spread,entropy,total>kEps?dominant*12000.0/kSamples:0,bands[0],bands[1],bands[2]};
    for(size_t j=0;j<kFeatures;++j){out[j]=static_cast<float>(values[j]);if(!std::isfinite(out[j]))return false;}
    return true;
}
}
