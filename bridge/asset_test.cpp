#include "../main/app/GoobiAsset.h"
#include <cassert>
#include <iostream>
#include <fstream>
using namespace goobi;
int main(int argc, char** argv){
    std::vector<unsigned char> b={'G','B','A','1',1,'A',1,1,0,0,0,0,0,1,'M',0};
    auto scalar=[&](float v){auto p=(unsigned char*)&v;b.insert(b.end(),p,p+4);};
    for(int i=0;i<15;i++)scalar(i<3?1:0);
    b.insert(b.end(),{1,'V',3,0,0,0,1,0,0,0,1,1,0});
    for(int i=0;i<9;i++)scalar(i==3||i==7?1:0);
    auto ix=b.size(); b.insert(b.end(),{0,0,0,0,1,0,0,0,2,0,0,0,0,0,0,127,0,0,127,0,0,127});
    for(int i=0;i<6;i++)scalar(i==2||i==5?1:0);
    auto valid=[](const std::vector<unsigned char>& data){Asset a;return decode(data,a);};
    assert(valid(b));for(size_t i=0;i<b.size();++i)assert(!valid({b.begin(),b.begin()+i}));
    auto broken=b;broken[5]='/';assert(!valid(broken));broken=b;broken[ix+8]=3;assert(!valid(broken));
    broken=b;broken[ix+8]=1;assert(!valid(broken));broken=b;broken[ix+12]=1;assert(!valid(broken));
    broken=b;broken.push_back(0);assert(!valid(broken));broken=b;broken[6]=33;assert(!valid(broken));
    broken=b;broken[19]=255;assert(!valid(broken));broken=b;broken.back()=127;assert(!valid(broken));
    auto forge=b;forge[2]='F';assert(valid(forge));
    forge[2]='P';assert(!valid(forge));
    forge.insert(forge.end(),{7,0,0,0, 1,0,0,0, 13,0,0,0});
    assert(valid(forge));forge.back()=0;forge[forge.size()-4]=0;assert(!valid(forge));
    forge[forge.size()-4]=13;forge[forge.size()-8]=0;assert(!valid(forge));
    forge.pop_back();assert(!valid(forge));
    std::cout<<"PASS GBF1 create + GBP1 strict target header and truncation\n";
    for(int i=1;i<argc;i++){
        std::ifstream input(argv[i],std::ios::binary);std::vector<unsigned char> file((std::istreambuf_iterator<char>(input)),{});
        Asset a;assert(decode(file,a));std::cout<<a.name<<": "<<a.points<<" points "<<a.triangles<<" tris "<<a.meshes.size()<<" meshes "<<a.materials.size()<<" materials "<<a.lights.size()<<" lights "<<a.png<<" PNG bytes\n";
    }
    std::cout<<"PASS GBA1 limits, triangle references, color, UV, paths, truncation\n";
}