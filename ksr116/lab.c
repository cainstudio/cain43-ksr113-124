/* random expressions over vectors mod 2^31-1.  alg 0: Dirichlet convolution (index 1..N); alg 1: Cauchy product (index 0..N-1); alg 2: unitary convolution (coprime splits).  every sample is a pure function of (seed, index) */
#include <stdint.h>
#include <string.h>
#define N 48
#define P 2147483647ULL
typedef uint64_t u64; typedef uint32_t u32;
static u64 rn(u64*s){u64 z=(*s+=0x9E3779B97F4A7C15ULL);z=(z^(z>>30))*0xBF58476D1CE4E5B9ULL;z=(z^(z>>27))*0x94D049BB133111EBULL;return z^(z>>31);}
static u64 pw(u64 a,u64 e){u64 r=1;for(;e;e>>=1,a=a*a%P)if(e&1)r=r*a%P;return r;}
static int cp(int a,int b){while(b){int t=a%b;a=b;b=t;}return a==1;}
static unsigned char CP[N+1][N+1];__attribute__((constructor))static void ini(){for(int i=1;i<=N;i++)for(int j=1;j<=N;j++)CP[i][j]=cp(i,j);}
static void conv(int g,const u32*a,const u32*b,u32*o){u64 t[N]={0};
  if(g==1)for(int i=0;i<N;i++){u64 s=0;for(int j=0;j<=i;j++){s+=(u64)a[j]*b[i-j];s=(s&P)+(s>>31);}t[i]=s%P;}
  else for(int i=1;i<=N;i++)for(int j=1;i*j<=N;j++)if(!g||CP[i][j])t[i*j-1]=(t[i*j-1]+(u64)a[i-1]*b[j-1])%P;
  for(int i=0;i<N;i++)o[i]=t[i];}
static int inv(int g,const u32*a,u32*o){if(!a[0])return 0;u64 k=pw(a[0],P-2);u64 t[N]={0};u32 r[N];
  if(g==1)for(int i=0;i<N;i++){u64 s=i==0;for(int j=1;j<=i;j++)s=(s+(P-a[j])%P*r[i-j])%P;r[i]=s*k%P;}
  else for(int i=1;i<=N;i++){r[i-1]=((i==1)+P-t[i-1])%P*k%P;for(int j=2;i*j<=N;j++)if(!g||CP[i][j])t[i*j-1]=(t[i*j-1]+(u64)r[i-1]*a[j-1])%P;}
  memcpy(o,r,sizeof r);return 1;}
typedef struct{u64 s,h;int g,nl,sz,ok;const u32*L;char*o;}C;
static void gen(C*c,int d,u32*v){                         /* leaves: L[0]=one, L[1]=n, L[2..]=inherited concepts */
  if(d==0||rn(&c->s)%100<30){int k=c->nl>2&&rn(&c->s)%2?2+rn(&c->s)%(c->nl-2):rn(&c->s)%2;memcpy(v,c->L+k*N,4*N);c->sz++;c->h=(c->h^(k+11))*0x100000001b3ULL;if(c->o)*c->o++='a'+k;return;}
  int op=rn(&c->s)%6;op=op==5?0:op;u32 b[N];c->sz++;c->h=(c->h^(op+97))*0x100000001b3ULL;if(c->o)*c->o++="*I.+-"[op];gen(c,d-1,v);
  if(op==1){if(c->ok&&!inv(c->g,v,v))c->ok=0;return;}
  gen(c,d-1,b);if(!c->ok)return;
  if(op==0)conv(c->g,v,b,v);else for(int i=0;i<N;i++)v[i]=op==2?(u64)v[i]*b[i]%P:op==3?((u64)v[i]+b[i])%P:((u64)v[i]+P-b[i])%P;}
static u64 hv(const u32*v,int n){u64 h=1469598103934665603ULL;for(int i=0;i<n;i++)h=(h^v[i])*0x100000001b3ULL,h^=h>>29;return h;}
u64 vhash(const u32*v,int n){return hv(v,n);}
int one(u64 seed,u64 i,int g,const u32*L,int nl,char*o,u32*v){u64 z=seed^(i*0xD1342543DE82EF95ULL);rn(&z);C c={rn(&z),7,g,nl,0,1,L,o};gen(&c,4,v);if(c.o)*c.o=0;return c.ok?c.sz:0;}
/* out rows: prefix hash, full hash, structure hash, size */
void scan(u64 seed,u64 from,u64 n,int g,int dep,const u32*L,int nl,u64*out){for(u64 i=0;i<n;i++){u64 z=seed^((from+i)*0xD1342543DE82EF95ULL);rn(&z);C c={rn(&z),7,g,nl,0,1,L,0};u32 v[N];gen(&c,dep,v);u64*r=out+4*i;r[0]=hv(v,8);r[1]=hv(v,N);r[2]=c.h;r[3]=c.ok?c.sz:0;}}
/* first sample matching each target hash, or -1 */
void solve(u64 seed,u64 n,int g,const u32*L,int nl,const u64*T,int nt,int64_t*hit){int left=nt;for(int t=0;t<nt;t++)hit[t]=-1;
  for(u64 i=0;i<n&&left;i++){u64 z=seed^(i*0xD1342543DE82EF95ULL);rn(&z);C c={rn(&z),7,g,nl,0,1,L,0};u32 v[N];gen(&c,4,v);if(!c.ok)continue;u64 h=hv(v,N);for(int t=0;t<nt;t++)if(T[t]==h&&hit[t]<0)hit[t]=i,left--;}}
