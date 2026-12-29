// SurfacePack, version 1. MIT license. Fixed 128^3 byte label blocks in ZYX order.
// The stream stores a 3-value palette, raw block CRC, and two binary decisions
// per non-default voxel, conditioned on already decoded 3D neighborhoods.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <vector>
#include <zlib.h>
using Byte=uint8_t;
using Bytes=std::vector<Byte>;
constexpr int W=128, S=W*W, N=S*W;
struct Count {
  uint32_t n[2]={1,1};
  void see(int bit) {
    n[bit]+=2;
    if(n[0]+n[1]>32768) for(auto &x:n) x=(x+1)/2;
  }
};
struct Coder {
  bool read;
  Bytes &buf;
  uint32_t lo=0,hi=~0u,code=0,waiting=0;
  size_t pos=0;
  int input(){
    if(pos/8>=buf.size()) throw std::runtime_error("short payload");
    int b=(buf[pos/8]>>(7-pos%8))&1; ++pos; return b;
  }
  void output(int b){
    if(pos%8==0) buf.push_back(0);
    buf.back()|=b<<(7-pos%8); ++pos;
  }
  void put(int b){
    output(b);
    while(waiting){output(1-b);--waiting;}
  }
  Coder(bool r,Bytes &v):read(r),buf(v){
    if(r) for(int i=0;i<32;++i) code=2*code+input();
  }
  int bin(Count &m,int b){
    constexpr uint32_t H=1u<<31,Q=H/2;
    uint32_t mid=lo+uint32_t((uint64_t(hi)-lo+1)*m.n[0]/(m.n[0]+m.n[1]))-1;
    if(read) b=code>mid;
    if(b) lo=mid+1; else hi=mid;
    m.see(b);
    for(;;){
      if((lo^hi)<H){if(!read) put(lo>=H);}
      else if(lo>=Q && hi<3*Q){lo-=Q; hi-=Q; code-=Q; ++waiting;}
      else break;
      lo*=2;hi=hi*2+1;
      if(read) code=code*2+input();
    }
    return b;
  }
  void end(){
    if(!read){++waiting; put(lo>=(1u<<30)); for(int i=0;i<32;++i)output(0);}
  }
};
// Models see only causal neighbors. Two separate bitplanes distinguish the
// dominant class, next most common class and remaining class without binarizing.
void plane(Coder &ac, Bytes &a,Byte level){
  constexpr int P=W+2, D=P*P;
  Bytes mask(D*(W+1));
  std::array<Count,4096> freq{};
  Count skip[4];
  int prior=0;
  for(int z=0;z<W;++z)for(int y=0;y<W;++y){
    int off=z*S+y*W;
    auto p=mask.data()+(z+1)*D+(y+1)*P+1;
    int empty=!ac.read && std::none_of(&a[off],&a[off]+W,[level](Byte x){return x==level;});
    int zero=ac.bin(skip[prior],empty);
    prior=(2*prior+zero)&3;
    if(zero)continue;
    for(int x=0;x<W;++x,++p){
      if(level==2 && a[off+x]==1)continue;
      int c=p[-1] | p[-P]<<1 | p[-D]<<2 | p[-P-1]<<3 | p[1-P]<<4 |
            p[-D-1]<<5 | p[1-D]<<6 | p[-D-P]<<7 | p[P-D]<<8 |
            p[-D-P-1]<<9 | p[-D-P+1]<<10 | p[P-D-1]<<11;
      *p=ac.bin(freq[c],a[off+x]==level);
      if(ac.read && *p)a[off+x]=level;
    }
  }
}
int main(int argc,char**argv)try{
  if(argc!=2 || (std::strcmp(argv[1],"pack") && std::strcmp(argv[1],"unpack")))
    throw std::runtime_error("use surfacepack pack|unpack < in > out");
  bool read=argv[1][0]=='u';
  Bytes input(N*2+1);
  std::cin.read(reinterpret_cast<char*>(input.data()),input.size());
  input.resize(std::cin.gcount());
  if(input.size()>N*2) throw std::runtime_error("oversized input");
  Bytes labels(N), payload, header={'S','P','K','1',0,0,0,0,0,0,0};
  if(read){
    if(input.size()<15||std::memcmp(input.data(),"SPK1",4))throw std::runtime_error("bad header");
    std::copy_n(input.begin(),11,header.begin());
    payload.assign(input.begin()+11,input.end());
  }else{
    if(input.size()!=N)throw std::runtime_error("need one uint8 128^3 cube");
    std::array<int,256> hist{},lut{};
    for(auto b:input)++hist[b];
    for(int k=0;k<3;++k){
      int j=std::max_element(hist.begin(),hist.end())-hist.begin();
      if(!hist[j])break;
      header[4+k]=j;hist[j]=0;lut[j]=k;
    }
    if(*std::max_element(hist.begin(),hist.end()))throw std::runtime_error("more than three classes");
    auto crc=crc32(0,input.data(),N);
    for(int i=0;i<4;++i)header[7+i]=crc>>(8*i);
    for(int i=0;i<N;++i)labels[i]=lut[input[i]];
  }
  Coder ac(read,payload);
  plane(ac,labels,1); plane(ac,labels,2); ac.end();
  if(read){
    for(auto &b:labels)b=header[b+4];
    auto crc=crc32(0,labels.data(),N);
    for(int i=0;i<4;++i)if(header[i+7]!=Byte(crc>>(8*i)))throw std::runtime_error("CRC mismatch");
    std::cout.write(reinterpret_cast<char*>(labels.data()),N);
  }else{
    std::cout.write(reinterpret_cast<char*>(header.data()),header.size());
    std::cout.write(reinterpret_cast<char*>(payload.data()),payload.size());
  }
  return std::cout.good()?0:1;
}catch(const std::exception &e){std::cerr<<e.what()<<"\n";return 1;}
