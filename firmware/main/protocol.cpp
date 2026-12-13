#include "protocol.h"
#include <cmath>
#include <cstdio>
#include <cstring>
namespace mct {
namespace {
uint16_t u16(const uint8_t* p){return p[0]|(uint16_t(p[1])<<8);}
uint32_t u32(const uint8_t* p){return p[0]|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
int hex(char c){if(c>='0'&&c<='9')return c-'0';if(c>='a'&&c<='f')return c-'a'+10;if(c>='A'&&c<='F')return c-'A'+10;return -1;}
}
uint32_t crc32(const uint8_t* p,size_t n,uint32_t c){for(size_t i=0;i<n;++i){c^=p[i];for(int b=0;b<8;++b)c=(c>>1)^((c&1)?0xedb88320u:0);}return c;}
bool uuid_valid(const uint8_t* p){return(p[6]&0xf0)==0x40&&(p[8]&0xc0)==0x80;}
bool uuid_parse(const char* s,uint8_t* out){
    if(!s||std::strlen(s)!=36)return false;
    size_t j=0;
    for(size_t i=0;i<36;){if(i==8||i==13||i==18||i==23){if(s[i++]!='-')return false;continue;}
        const int a=hex(s[i++]),b=hex(s[i++]);if(a<0||b<0||j>=16)return false;out[j++]=uint8_t(a*16+b);}
    return j==16&&uuid_valid(out);
}
void uuid_text(const uint8_t* p,char* out){std::snprintf(out,37,"%02x%02x%02x%02x-%02x%02x-%02x%02x-%02x%02x-%02x%02x%02x%02x%02x%02x",p[0],p[1],p[2],p[3],p[4],p[5],p[6],p[7],p[8],p[9],p[10],p[11],p[12],p[13],p[14],p[15]);}
bool identity(const uint8_t* p,size_t n,Identity& out){if(n<64)return false;std::memcpy(out.run,p+8,16);std::memcpy(out.window,p+24,16);out.seq=u32(p+40);return uuid_valid(out.run)&&uuid_valid(out.window);}
PacketStatus decode(const uint8_t* p,size_t n,Identity& ids,float* samples){
    if(n!=kPacketBytes)return n<kPacketBytes?PacketStatus::incomplete:PacketStatus::corrupted;
    float scale;uint32_t bits=u32(p+60);std::memcpy(&scale,&bits,4);
    if(std::memcmp(p,"MCT2",4)||p[4]!=2||p[5]||u16(p+6)!=64||u16(p+44)!=2048||p[46]!=1||p[47]||u32(p+48)!=12000||u32(p+52)!=8192||scale!=1.0f)return PacketStatus::corrupted;
    uint32_t c=crc32(p,56);c=crc32(p+60,n-60,c)^0xffffffffu;
    if(c!=u32(p+56)||!identity(p,n,ids))return PacketStatus::corrupted;
    for(size_t i=0;i<2048;++i){bits=u32(p+64+i*4);std::memcpy(samples+i,&bits,4);if(!std::isfinite(samples[i]))return PacketStatus::corrupted;}
    return PacketStatus::ok;
}
}
