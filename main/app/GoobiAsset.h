#pragma once
// GBA1: data-only scene subset. Parse completely on the receiving thread before
// any editor object exists. No project interpreter, paths, shaders or scripts.
#include <array>
#include <string>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <vector>
#include <map>
#include <tuple>
#include <algorithm>
namespace goobi {
struct Reader {
    const std::vector<unsigned char>& b;
    size_t i=0;
    void check(bool ok) const {if(!ok)throw 1;}
    unsigned u8(){ check(i<b.size());return b[i++]; }
    unsigned u32(){ unsigned v=0;for(int k=0;k<32;k+=8)v|=u8()<<k;return v; }
    float number(float lo=0,float hi=1){ uint32_t t=u32();float x;std::memcpy(&x,&t,4);check(std::isfinite(x)&&x>=lo&&x<=hi);return x; }
    std::string name(){
        unsigned n=u8();check(n>=1&&n<=48);std::string s;
        for(unsigned k=0;k<n;++k){char c=char(u8());check((c>='a'&&c<='z')||(c>='0'&&c<='9')||(c>='A'&&c<='Z')||c=='_'||c=='-'||c==' ');s+=c;}
        check(s.find_first_not_of(' ')!=s.npos);return s;
    }
};
struct Paint {std::string name;bool textured=false;float value[15];};
struct Lamp {std::string name;float value[10];};
using Point=std::array<float,3>;
struct Vertex {Point pos;std::array<int8_t,3> n;std::array<float,2> uv;};
struct Face {int ix[3];int slot;};
struct Part {
    std::string name;bool uv;
    std::vector<unsigned> palette;
    std::vector<Vertex> vertices;
    std::vector<Face> faces;
};
struct Asset {
    // Separate envelope: legacy GBA1 is append-only. A Forge patch never falls back to create.
    bool forge=false, patch=false;
    uint32_t root=0, revision=0;
    std::vector<uint32_t> targets;
    std::string name,texture;
    size_t points=0,triangles=0,png=0;
    std::vector<Paint> materials;
    std::vector<Lamp> lights;
    std::vector<Part> meshes;
};
inline bool decode(const std::vector<unsigned char>& file,Asset& a){
    try{
        Reader r{file};r.check(file.size()<=12582912);
        auto kind=r.u32();a.forge=kind==0x31464247; a.patch=kind==0x31504247;
        r.check(kind==0x31414247||a.forge||a.patch);a.name=r.name();
        unsigned nm=r.u8(),np=r.u8(),nl=r.u8();r.check(nm&&nm<=32&&np&&np<=24&&nl<=4);
        a.png=r.u32();r.check(a.png<=8388608&&a.png<=file.size()-r.i);
        if(a.png){r.check(a.png>=33&&!std::memcmp(&file[r.i],"\x89PNG\r\n\032\n",8));r.i+=a.png;}
        a.materials.resize(nm);a.lights.resize(nl);a.meshes.resize(np);
        bool textured=false;
        for(auto& m:a.materials){
            m.name=r.name();unsigned tex=r.u8();r.check(tex<=1);m.textured=tex; textured|=tex;
            for(int k=0;k<15;k++)m.value[k]=r.number(0,k==12?128:1);
        }
        r.check(textured==(a.png!=0));
        for(auto& p:a.meshes){
            p.name=r.name();unsigned nv=r.u32(),nf=r.u32(),hasUV=r.u8(),ns=r.u8();
            r.check(nv>=3&&nv<=60000-a.points&&nf&&nf<=100000-a.triangles&&hasUV<=1&&ns&&ns<=32);
            a.points+=nv;a.triangles+=nf;p.uv=hasUV;
            for(unsigned i=0;i<ns;i++){unsigned mat=r.u8();r.check(mat<nm && (p.uv||!a.materials[mat].textured));p.palette.push_back(mat);}
            std::vector<Point> pos(nv);std::vector<bool> used(nv,false);
            for(auto& t:pos)for(float& x:t)x=r.number(-1000,1000);
            using Key=std::tuple<unsigned,std::array<int8_t,3>,std::array<float,2>>;
            std::map<Key,int> split;
            p.faces.reserve(nf);p.vertices.reserve(nv);
            for(unsigned i=0;i<nf;i++){
                unsigned v[3];Vertex vert[3]{};Face f{};
                for(unsigned& x:v){x=r.u32();r.check(x<nv);used[x]=true;}
                r.check(v[0]!=v[1]&&v[1]!=v[2]&&v[0]!=v[2]);
                double u[3],w[3],area2=0;
                for(int k=0;k<3;k++){u[k]=pos[v[1]][k]-pos[v[0]][k];w[k]=pos[v[2]][k]-pos[v[0]][k];}
                for(int k=0;k<3;k++){int j=(k+1)%3;double c=u[k]*w[j]-u[j]*w[k];area2+=c*c;}
                r.check(area2>1e-22);f.slot=r.u8();r.check(unsigned(f.slot)<ns);
                for(auto& t:vert){int len=0;for(auto& n:t.n){n=static_cast<int8_t>(r.u8());r.check(n!=-128);len+=n*n;}r.check(len>=124*124 && len<=130*130);}
                if(p.uv)for(auto& t:vert)for(auto& q:t.uv)q=r.number();
                for(int k=0;k<3;k++){
                    auto& t=vert[k];t.pos=pos[v[k]];
                    auto added=split.emplace(Key(v[k],t.n,t.uv),int(p.vertices.size()));
                    if(added.second)p.vertices.push_back(t);
                    f.ix[k]=added.first->second;
                }
                p.faces.push_back(f);
            }
            r.check(std::find(used.begin(),used.end(),false)==used.end());
        }
        for(auto& l:a.lights){l.name=r.name();for(int k=0;k<10;k++)l.value[k]=k<3?r.number(-10000,10000):r.number(0,k==9?10:1);}
        if(a.patch){
            a.root=r.u32();a.revision=r.u32();r.check(a.root&&a.revision&&!nl);
            for(unsigned i=0;i<np;i++){
                auto id=r.u32();r.check(id && id!=a.root && std::find(a.targets.begin(),a.targets.end(),id)==a.targets.end());
                a.targets.push_back(id);
            }
        }
        return r.i==file.size();
    }catch(...){return false;}
}
}
