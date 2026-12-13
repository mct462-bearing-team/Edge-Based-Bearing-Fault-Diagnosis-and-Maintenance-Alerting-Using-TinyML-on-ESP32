// Native-host verification of the exact portable firmware feature/parser code.
// No outputs from this executable are labelled ESP32 evidence.
#include "main/features.h"
#include "main/protocol.h"
#include <fstream>
#include <iostream>
#include <vector>
#include <cstring>
int main(int argc,char** argv) {
    if(argc!=4)return 2;
    std::ifstream input(argv[2],std::ios::binary);std::ofstream output(argv[3],std::ios::binary);
    if(!input||!output)return 3;
    if(!std::strcmp(argv[1],"features")) {
        float raw[2048],features[17];
        while(input.read(reinterpret_cast<char*>(raw),sizeof(raw))) {
            if(!mct::features(raw,features))return 4;
            output.write(reinterpret_cast<char*>(features),sizeof(features));
        }
        if(input.gcount()!=0)return 5;
    } else if(!std::strcmp(argv[1],"packets")) {
        uint32_t n;std::vector<uint8_t> bytes;float raw[2048];mct::Identity id{};
        while(input.read(reinterpret_cast<char*>(&n),4)) {
            if(n>20000)return 6;bytes.resize(n);
            if(!input.read(reinterpret_cast<char*>(bytes.data()),n))return 7;
            uint32_t status=static_cast<uint32_t>(mct::decode(bytes.data(),bytes.size(),id,raw));
            output.write(reinterpret_cast<char*>(&status),4);
        }
        const uint32_t check=mct::crc32(reinterpret_cast<const uint8_t*>("123456789"),9)^0xffffffffu;
        if(check!=0xcbf43926u)return 8;
    } else return 9;
    return 0;
}
