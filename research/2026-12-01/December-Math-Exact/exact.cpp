// Inverters and constants are free. Topological enumeration of single-output AIGs.
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <vector>
struct Witness { unsigned size, depth; uint64_t gates; };
unsigned n, limit;
uint32_t mask, f[10];
unsigned d[10];
uint64_t visits[7]{};
std::map<uint32_t,Witness> best;
void rec(unsigned k, uint64_t code) {
    unsigned j=n+k-1;
    for(unsigned b=1;b<j;b++) for(unsigned a=0;a<b;a++)
    for(unsigned p=0;p<2;p++) for(unsigned q=0;q<2;q++){
        ++visits[k];
        uint32_t t=(f[a]^(p?mask:0)) & (f[b]^(q?mask:0));
        uint32_t h=(t&1)?(t^mask):t;
        if(!h) continue;
        bool redundant=false;
        for(unsigned i=0;i<j;i++) if(h==f[i] || h==(f[i]^mask)){ redundant=true;break;}
        if(redundant) continue;
        unsigned dep=1+(d[a]>d[b]?d[a]:d[b]);
        // 5 bits per literal, including the sign and constant-offset.
        uint64_t c=code | (uint64_t((2*(a+1)+p)|((2*(b+1)+q)<<5))<<(10*(k-1)));
        if(auto it=best.find(h);it==best.end() || k<it->second.size || (k==it->second.size && dep<it->second.depth))
            best[h]={k,dep,c | (uint64_t(t&1)<<63)};
        if(k<limit){f[j]=t;d[j]=dep;rec(k+1,c);}
    }
}
int main(int argc,char**argv){
    if(argc!=3) return 2;
    n=std::atoi(argv[1]);limit=std::atoi(argv[2]);
    if(n<2 || n>5 || limit<1 || limit>5 || n+limit>9) return 2;
    mask=n==5 ? UINT32_MAX : ((1u<<(1u<<n))-1);
    best[0]={0,0,0};
    for(unsigned i=0;i<n;i++){
        unsigned t=0;
        for(unsigned j=0;j<(1u<<n);j++)t|=((j>>i)&1u)<<j;
        f[i]=t;best[t]={0,0,i+1};
    }
    rec(1,0);
    for(auto [t,w]:best)std::printf("%08x %u %u %016llx\n",t,w.size,w.depth,(unsigned long long)w.gates);
    for(unsigned k=1;k<=limit;k++)std::fprintf(stderr,"layer=%u attempted=%llu\n",k,(unsigned long long)visits[k]);
}
