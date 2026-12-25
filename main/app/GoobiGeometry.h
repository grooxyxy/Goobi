#pragma once
// One watertight ceramic shell. Coordinates in editor space (Y up).
#include <cmath>
#include <algorithm>
#include <vector>
#include <map>
#include <set>
namespace goobi {
struct V3 { float x,y,z; };
inline V3 operator+(V3 a,V3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline V3 operator-(V3 a,V3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline V3 operator*(V3 a,float s){return {a.x*s,a.y*s,a.z*s};}
inline V3 cross(V3 a,V3 b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
struct Geo {
    std::vector<V3> p,normal;
    std::vector<std::vector<int>> faces;
    int point(V3 v){p.push_back(v);return int(p.size())-1;}
    // Check only after finish() verified indices and non-degenerate polygons.
    bool connected() const {
        std::map<std::pair<int,int>,int> owner;
        std::set<std::vector<int>> unique;
        std::vector<std::vector<int>> graph(faces.size());
        for(int i=0;i<int(faces.size());i++){
            auto f=faces[i];
            for(int k=0;k<int(f.size());k++){
                int a=f[k],b=f[(k+1)%f.size()];
                if(!owner.emplace(std::make_pair(a,b),i).second)return false;
                auto it=owner.find({b,a});if(it!=owner.end()){
                    graph[i].push_back(it->second);graph[it->second].push_back(i);
                }
            }
            std::sort(f.begin(),f.end());if(!unique.insert(f).second)return false;
        }
        std::vector<int> todo={0};std::set<int> seen={0};
        for(size_t i=0;i<todo.size();i++)for(int n:graph[todo[i]])if(seen.insert(n).second)todo.push_back(n);
        return seen.size()==faces.size();
    }
    bool finish(){
        normal.assign(p.size(),V3{});
        for(auto &f:faces){
            for(int i:f)if(i<0 || size_t(i)>=p.size())return false;
            V3 n{};
            for(size_t i=2;i<f.size();i++){
                V3 a=p[f[0]],b=p[f[i-1]],c=p[f[i]];
                V3 t=cross(b-a,c-a); if(!(dot(t,t)>1.e-16f))return false;
                n=n+t;
            }
            float length=sqrtf(dot(n,n)); if(!(length>1.e-8f))return false;
            for(int i:f)normal[i]=normal[i]+n*(1.f/length);
        }
        for(auto &n:normal){float l=sqrtf(dot(n,n));if(!(l>1.e-6f))return false;n=n*(1.f/l);}
        return !faces.empty();
    }
};
inline Geo vessel(int kind){
    const float pi=3.14159265359f;
    constexpr int N=36;
    Geo g;
    std::vector<std::vector<int>> rows;
    // Profile travels from underside through outer wall, rolled lip and inner floor.
    auto row=[&](float r,float y,int cut=0){
        std::vector<int> v;
        if(r==0)v.assign(N,g.point({0,y,0}));
        else for(int i=0;i<N;i++){
            float a=2*pi*i/N;
            if(cut==2 && i==0)v.push_back(-1);
            else v.push_back(g.point({r*cosf(a),y,-r*sinf(a)}));
        }
        if(!rows.empty())for(int i=0;i<N;i++){
            if((cut==2||cut==3) && (i==N-1||i==0))continue;
            const auto& prev=rows.back();int j=(i+1)%N;
            std::vector<int> f={prev[i],prev[j],v[j],v[i]};
            f.erase(std::unique(f.begin(),f.end()),f.end());g.faces.push_back(f);
        }
        rows.push_back(v);
    };
    auto lip=[&](float r,float y){for(int i=0;i<=4;i++){float a=pi*i/4;row(r+.045f*cosf(a),y+.045f*sinf(a));}};
    row(0,.035f);
    if(kind==2){
        row(.36f,.035f);row(.40f,0);row(.48f,0);row(.50f,.06f);row(.65f,.12f);row(.80f,.25f);row(.93f,.46f);
        lip(.955f,.69f);row(.84f,.49f);row(.73f,.31f);row(.60f,.2f);row(.44f,.15f);row(0,.15f);
    }else if(kind==3 || kind==4){
        bool bottle=kind==4;
        row(.6f,.035f);row(.69f,0);row(.76f,0);row(.84f,.07f);row(.93f,.27f);row(1,.67f);row(.98f,1.1f);
        row(bottle?.94f:.80f,1.45f);row(.64f,1.8f);row(.43f,1.99f);row(.38f,2.2f);
        lip(bottle?.353f:.54f,2.55f);row(.29f,2.21f);row(.35f,1.95f);row(.56f,1.75f);
        row(bottle?.85f:.71f,1.4f);row(.89f,1.09f);row(.91f,.67f);row(.84f,.30f);row(.74f,.17f);row(.58f,.14f);row(0,.14f);
    }else{
        const bool mug=kind==0;
        row(.63f,.035f);row(.67f,0);row(.75f,0);row(.79f,.048f);row(.87f,.08f);row(.935f,.16f);
        auto radius=[](float y){return .932f+.035f*y;};
        int start[2]{};
        if(mug)for(int j=0;j<2;j++){
            float h=j?1.56f:.51f; start[j]=int(rows.size());
            for(int k=-2;k<=2;k++){
                float y=h+.083f*k;row(radius(y),y,k==-2?1:k==2?3:2);
            }
        }
        float y=mug?1.955f:2.455f;
        lip(radius(y)-.045f,y);row(.85f,.30f);row(.83f,.23f);row(.76f,.168f);row(.62f,.15f);row(0,.15f);
        if(mug){
            // Two 2x4 patches are absent. Share their 12 boundary vertices with the sweep.
            auto socket=[&](int joint){
                int s=start[joint]+2, sign=joint?1:-1;
                std::vector<int> ring;
                for(int k=0;k<12;k++){
                    int col=k==0||k==6?0:k<6?1:N-1;
                    int dy=k==0?-2:k<=6?k-3:9-k; if(k==6)dy=2;
                    int i=rows[s+sign*dy][col]; ring.push_back(i);
                    float a=k*pi/6, yy=(joint?1.56f:.51f)-sign*.171f*cosf(a),z=-.171f*sinf(a),r=radius(yy);
                    g.p[i]={sqrtf(r*r-z*z),yy,z};
                }return ring;
            };
            auto prev=socket(1);
            auto connect=[&](const std::vector<int>& ring){
                for(int i=0;i<12;i++){int j=(i+1)%12;g.faces.push_back({prev[i],prev[j],ring[j],ring[i]});}prev=ring;
            };
            for(int k=0;k<=20;k++){
                float a=pi*k/20,sa=sinf(a),ca=cosf(a);
                float x=1.037f+.635f*sa+.045f*ca+.075f*sa*ca,yc=1.035f+.525f*ca+.052f*sa*sa;
                float dx=.635f*ca-.045f*sa+.075f*(ca*ca-sa*sa),dy=-.525f*sa+.104f*sa*ca;
                float inv=1.f/sqrtf(dx*dx+dy*dy),r=(k==0||k==20)?.143f:.112f;
                std::vector<int> ring;
                for(int i=0;i<12;i++){float b=pi*i/6,offset=r*cosf(b)*inv;ring.push_back(g.point({x+dy*offset,yc-dx*offset,-.94f*r*sinf(b)}));}
                connect(ring);
            }
            connect(socket(0));
        }
    }
    return g;
}
}
