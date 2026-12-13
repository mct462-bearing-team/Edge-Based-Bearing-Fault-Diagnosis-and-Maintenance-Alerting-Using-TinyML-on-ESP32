#pragma once
#include <cstddef>
#include <cstdint>
namespace mct {
constexpr size_t kPacketBytes=8256;
enum class PacketStatus{ok,incomplete,corrupted};
struct Identity{uint8_t run[16],window[16];uint32_t seq;};
uint32_t crc32(const uint8_t* data,size_t size,uint32_t state=0xffffffffu);
bool uuid_valid(const uint8_t* bytes);
bool uuid_parse(const char* text,uint8_t* out);
void uuid_text(const uint8_t* bytes,char* out);
bool identity(const uint8_t* packet,size_t size,Identity& out);
PacketStatus decode(const uint8_t* packet,size_t size,Identity& ids,float* samples);
}
