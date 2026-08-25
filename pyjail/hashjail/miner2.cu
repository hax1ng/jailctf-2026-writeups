#include <cuda_runtime.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXRES 16384
struct Result { uint32_t ctr; uint16_t kind; uint8_t pos; uint8_t aux; };
__device__ Result results[MAXRES];
__device__ unsigned int nresults;

__device__ __forceinline__ uint32_t rotr(uint32_t x, int n){return (x>>n)|(x<<(32-n));}
__device__ __forceinline__ uint8_t hx(uint32_t x){ return x<10 ? ('0'+x) : ('a'+x-10); }

__device__ __forceinline__ uint8_t db(const uint32_t *h,int i){return (uint8_t)(h[i>>2]>>(24-8*(i&3)));}
__device__ __forceinline__ bool aliasch(uint8_t x){return (x>='a'&&x<='z')||(x>='A'&&x<='Z')||(x>='0'&&x<='9')||x=='-'||x=='_'||x=='.';}
__device__ __forceinline__ bool wanted_pair(uint16_t p){
    const uint16_t q[]={0x2820,0x2920,0x2a20,0x2c20,0x2e20,0x3120,0x3320,0x3533,0x3a3d,0x5b20,0x5d20,0x6320,0x6620,0x6720,0x6f20,0x7420};
    #pragma unroll
    for(int i=0;i<16;i++)if(p==q[i])return true;
    return false;
}
__device__ __forceinline__ bool wanted_char(uint8_t c){
    const char *q=" _getaribusclnoymfp-*/";
    #pragma unroll
    for(int i=0;i<23;i++)if(c==(uint8_t)q[i])return true;
    return false;
}
__device__ __forceinline__ void emit(uint32_t ctr,uint16_t kind,uint8_t pos,uint8_t aux){
    unsigned i=atomicAdd(&nresults,1U); if(i<MAXRES) results[i]={ctr,kind,pos,aux};
}

__global__ void mine(uint32_t start,uint32_t count,uint16_t seed){
    uint64_t q=(uint64_t)blockIdx.x*blockDim.x+threadIdx.x;
    if(q>=count)return;
    uint32_t x=start+(uint32_t)q;
    uint32_t w[64];
    w[0]=0x27780000U|((uint32_t)hx((seed>>12)&15)<<8)|hx((seed>>8)&15);
    w[1]=((uint32_t)hx((seed>>4)&15)<<24)|((uint32_t)hx(seed&15)<<16)|((uint32_t)hx((x>>28)&15)<<8)|hx((x>>24)&15);
    w[2]=((uint32_t)hx((x>>20)&15)<<24)|((uint32_t)hx((x>>16)&15)<<16)|((uint32_t)hx((x>>12)&15)<<8)|hx((x>>8)&15);
    w[3]=((uint32_t)hx((x>>4)&15)<<24)|((uint32_t)hx(x&15)<<16)|0x2780U;
    #pragma unroll
    for(int i=4;i<15;i++)w[i]=0;
    w[15]=120;
    #pragma unroll
    for(int i=16;i<64;i++){
        uint32_t a=w[i-15],b=w[i-2];
        uint32_t s0=rotr(a,7)^rotr(a,18)^(a>>3);
        uint32_t s1=rotr(b,17)^rotr(b,19)^(b>>10);
        w[i]=w[i-16]+s0+w[i-7]+s1;
    }
    const uint32_t K[64]={
      0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
      0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
      0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
      0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
      0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
      0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
      0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
      0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
    uint32_t a=0x6a09e667,b=0xbb67ae85,c=0x3c6ef372,d=0xa54ff53a,e=0x510e527f,f=0x9b05688c,g=0x1f83d9ab,h=0x5be0cd19;
    #pragma unroll
    for(int i=0;i<64;i++){
      uint32_t S1=rotr(e,6)^rotr(e,11)^rotr(e,25), ch=(e&f)^(~e&g);
      uint32_t t1=h+S1+ch+K[i]+w[i];
      uint32_t S0=rotr(a,2)^rotr(a,13)^rotr(a,22), maj=(a&b)^(a&c)^(b&c);
      uint32_t t2=S0+maj;
      h=g;g=f;f=e;e=d+t1;d=c;c=b;b=a;a=t1+t2;
    }
    uint32_t z[8]={a+0x6a09e667,b+0xbb67ae85,c+0x3c6ef372,d+0xa54ff53a,e+0x510e527f,f+0x9b05688c,g+0x1f83d9ab,h+0x5be0cd19};
    int lines=0,lpos=-1; bool nul=false;
    #pragma unroll
    for(int i=0;i<32;i++){uint8_t v=db(z,i);nul|=(v==0);if(v==10||v==13){lines++;lpos=i;}}
    // Ordinary <=2-byte lexical fragments, represented as exactly two code bytes before '#'.
    if(!nul && lines==1 && lpos<=28 && db(z,lpos+3)=='#'){
      uint16_t p=((uint16_t)db(z,lpos+1)<<8)|db(z,lpos+2);
      if(wanted_pair(p)) emit(x,3,(uint8_t)lpos,0);
    }
    // One-character complete string token: newline + Q + char + Q + '#'.
    if(!nul && lines==1 && lpos<=27 && db(z,lpos+4)=='#'){
      uint8_t q=db(z,lpos+1), ch=db(z,lpos+2);
      if((q=='\''||q=='"') && db(z,lpos+3)==q && wanted_char(ch)) emit(x,4,(uint8_t)lpos,ch);
    }
    // Two-hash identifier bridges. A ends: newline + prefix. B begins: suffix + '#'.
    if(!nul && lines==1 && lpos==27 && db(z,28)=='_'&&db(z,29)=='_'&&db(z,30)=='n'&&db(z,31)=='e') emit(x,10,27,0); // __ne | w__
    if(!nul && lines==0 && db(z,0)=='w'&&db(z,1)=='_'&&db(z,2)=='_'&&db(z,3)=='#') emit(x,11,0,0);
    if(!nul && lines==1 && lpos==27 && db(z,28)=='_'&&db(z,29)=='_'&&db(z,30)=='s'&&db(z,31)=='e') emit(x,12,27,0); // __se | lf__
    if(!nul && lines==0 && db(z,0)=='l'&&db(z,1)=='f'&&db(z,2)=='_'&&db(z,3)=='_'&&db(z,4)=='#') emit(x,13,0,0);
    if(!nul && lines==1 && lpos==29 && db(z,30)=='m'&&db(z,31)=='r') emit(x,14,29,0); // mr | o
    if(false && !nul && lines==0 && db(z,0)=='o'&&db(z,1)=='#') emit(x,15,0,0);
    if(!nul && lines==1 && lpos==27 && db(z,28)=='_'&&db(z,29)=='_'&&db(z,30)=='d'&&db(z,31)=='i') emit(x,16,27,0); // __di | ct__
    if(!nul && lines==0 && db(z,0)=='c'&&db(z,1)=='t'&&db(z,2)=='_'&&db(z,3)=='_'&&db(z,4)=='#') emit(x,17,0,0);

}

int main(int argc,char **argv){
  unsigned seed=argc>1?strtoul(argv[1],0,0):0;
  uint64_t total=argc>2?strtoull(argv[2],0,0):(1ULL<<32);
  uint32_t batch=1U<<27;
  unsigned zero=0;cudaMemcpyToSymbol(nresults,&zero,sizeof(zero));
  for(uint64_t off=0;off<total;off+=batch){
    uint32_t n=(uint32_t)((total-off<batch)?total-off:batch);
    mine<<<(n+255)/256,256>>>((uint32_t)off,n,(uint16_t)seed);
    cudaError_t er=cudaDeviceSynchronize(); if(er!=cudaSuccess){fprintf(stderr,"cuda: %s\n",cudaGetErrorString(er));return 1;}
    fprintf(stderr,"\rseed=%04x %.1f%%",seed,100.0*(off+n)/total);fflush(stderr);
  }
  fprintf(stderr,"\n");
  unsigned nr=0;cudaMemcpyFromSymbol(&nr,nresults,sizeof(nr));
  if(nr>MAXRES)nr=MAXRES;
  Result *r=(Result*)malloc(nr*sizeof(Result));cudaMemcpyFromSymbol(r,results,nr*sizeof(Result));
  for(unsigned i=0;i<nr;i++)printf("%u %u %u x%04x%08x\n",r[i].kind,r[i].pos,r[i].aux,seed,r[i].ctr);
  fprintf(stderr,"results=%u\n",nr);
}
