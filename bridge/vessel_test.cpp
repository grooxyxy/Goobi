#include <iostream>
#include <cassert>
#include <set>
#include <map>
#include <fstream>
#include "../main/app/GoobiGeometry.h"
using namespace goobi;
int main(int argc,char**argv){
 Geo m; m.p={{0,0,0},{1,0,0},{0,1,0},{1,1,0}};m.faces={{0,1,2},{2,1,3}};
 assert(m.finish() && m.connected());m.faces[1]={1,2,3};assert(!m.connected());
 m.p.push_back({2,2,2});m.p.push_back({3,2,2});m.p.push_back({3,3,2});m.faces={{0,1,2},{2,1,3},{4,5,6}};assert(!m.connected());
 m.faces={{0,0,1}};assert(!m.finish());m.faces={{0,1,12}};assert(!m.finish());
 for(int k=0;k<5;k++){
    Geo g=vessel(k);assert(g.finish());
    std::set<std::pair<int,int>> edges; std::map<int,std::set<int>> links;
    double vol=0; int tris=0;
    for(auto &f:g.faces){
      assert(f.size()==3 || f.size()==4);
      for(size_t i=0;i<f.size();++i){int a=f[i],b=f[(i+1)%f.size()];assert(edges.emplace(a,b).second);links[a].insert(b);}
      for(size_t i=2;i<f.size();++i){auto a=g.p[f[0]],b=g.p[f[i-1]],c=g.p[f[i]];auto n=cross(b-a,c-a);assert(dot(n,n)>1e-12);vol+=dot(a,n)/6.;++tris;}
    }
    for(auto e:edges)assert(edges.count({e.second,e.first}));
    std::set<int> seen={0};std::vector<int> todo={0};for(size_t i=0;i<todo.size();i++)for(int n:links[todo[i]])if(seen.insert(n).second)todo.push_back(n);
    assert(seen.size()==g.p.size());assert(int(g.p.size()+g.faces.size())-int(edges.size()/2)==(k==0?0:2));
    assert(vol>0 && tris<=2400 && g.p.size()<=1200);
    for(auto n:g.normal)assert(std::abs(dot(n,n)-1)<.0001);
    for(auto v:g.p)assert(v.y>=0 && !(v.y>.3 && v.x*v.x+v.z*v.z<.04));
    std::cout<<k<<": connected, closed, open mouth; pts="<<g.p.size()<<" faces="<<g.faces.size()<<" triangles="<<tris<<" volume="<<vol<<std::endl;
    if(k==0 && argc>1){std::ofstream o(argv[1]);o.precision(9);o<<"o Mug\n";for(auto a:g.p)o<<"v "<<a.x<<' '<<a.y<<' '<<a.z<<'\n';for(auto n:g.normal)o<<"vn "<<n.x<<' '<<n.y<<' '<<n.z<<'\n';o<<"s 1\n";for(auto f:g.faces){o<<"f";for(int i:f)o<<' '<<i+1<<"//"<<i+1;o<<'\n';}}
 }
}
