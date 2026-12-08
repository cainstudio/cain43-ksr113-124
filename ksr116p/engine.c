// KSR-114 engine. One tree language edits task programs AND editors, so an editor can be applied to itself.
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define MX 64
typedef uint8_t u8; typedef uint64_t u64;
typedef struct { u8 n, op[MX]; } Tree;
static __thread u64 S0, S1;
static u64 sm(u64 *x){u64 z=(*x+=0x9E3779B97F4A7C15ull);z=(z^(z>>30))*0xBF58476D1CE4E5B9ull;z=(z^(z>>27))*0x94D049BB133111EBull;return z^(z>>31);}
static void seed(u64 s){S0=sm(&s);S1=sm(&s);}
static u64 rn(void){u64 a=S0,b=S1,r=a+b;b^=a;S0=((a<<24)|(a>>40))^b^(b<<16);S1=(b<<37)|(b>>27);return r;}
static double uf(void){return (rn()>>11)*(1.0/9007199254740992.0);}
static int ri(int n){return (int)(uf()*n);}
// ---- grammars: type 0 everywhere for task domains; editors use T=0 (tree) and N=1 (number)
typedef struct { int nop; u8 ar[24], ty[24], at[24][3]; unsigned off; int maxn; } Gram;
enum {E_P,E_M,E_B,E_R,E_MEM,E_SUB,E_PUT,E_PT,E_IF,N_U,N_C0,N_C1,N_C2,N_C3,N_BLAME,N_STALL,N_SIZE,N_LT,E_NOP};
static Gram GE={E_NOP,{0,0,0,0,0,2,3,2,3,0,0,0,0,0,1,0,1,2},{0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1},
 {{0},{0},{0},{0},{0},{0,1},{0,1,0},{0,1},{1,0,0},{0},{0},{0},{0},{0},{0},{0},{0},{1,1}},0,40};
static Gram GD[4]={ // leaves first
 {10,{0,0,0,0,0,0,0,2,2,1},{0},{{0}},0,48},   // BOOL 7 inputs: and or not
 {8,{0,0,0,0,0,2,2,2},{0},{{0}},0,48},        // ARITH mod 251: x y 1 2 3 + - *
 {6,{0,0,0,0,2,1},{0},{{0}},0,48},            // PERM S16: four generators, compose, inverse
 {8,{0,0,0,2,2,2,1,1},{0},{{0}},0,48}};       // BITS 16 bytes: x y z xor and add rotl not
static int end(const Gram*g,const Tree*t,int i){int k=1;while(k){k+=g->ar[t->op[i]]-1;i++;}return i;}
static int typ(const Gram*g,const Tree*t,int i){return g->ty[t->op[i]];}
static void grow(const Gram*g,Tree*t,int ty,int d){
  int c[24],n=0;for(int o=0;o<g->nop;o++)if(g->ty[o]==ty&&!((g->off>>o)&1)&&(d>0||g->ar[o]==0)&&(d<=0||g->ar[o]||uf()<.4))c[n++]=o;
  if(!n)for(int o=0;o<g->nop;o++)if(g->ty[o]==ty&&!((g->off>>o)&1)&&g->ar[o]==0)c[n++]=o;
  int o=c[ri(n)];if(t->n>=MX-1)return;t->op[t->n++]=o;for(int a=0;a<g->ar[o];a++)grow(g,t,g->at[o][a],d-1);}
static Tree rnd(const Gram*g,int ty,int d){Tree t;do{t.n=0;grow(g,&t,ty,d);}while(t.n>=MX-2);return t;}
static Tree sub(const Gram*g,const Tree*t,int i){Tree s;int e=end(g,t,i);s.n=e-i;memcpy(s.op,t->op+i,s.n);return s;}
static Tree put(const Gram*g,const Tree*t,int i,const Tree*s0){
  Tree s=*s0,r;int ty=typ(g,t,i);
  if(typ(g,&s,0)!=ty){int c[MX],n=0;for(int j=0;j<s.n;j++)if(typ(g,&s,j)==ty)c[n++]=j;s=n?sub(g,s0,c[ri(n)]):rnd(g,ty,1);}
  int e=end(g,t,i),m=t->n-(e-i)+s.n;if(m>g->maxn)return *t;
  r.n=m;memcpy(r.op,t->op,i);memcpy(r.op+i,s.op,s.n);memcpy(r.op+i+s.n,t->op+e,t->n-e);return r;}
// ---- running an editor
typedef struct Ctx Ctx; struct Ctx{const Gram*g;const Tree*P,*M,*B;Tree mem[32];int nm;double stall,fp;double(*ev)(Ctx*,const Tree*);int used,bud;void*u;Tree ins;int hasins;int steps;};
typedef struct{Tree t;double v;}Val;
static Val ex(const Tree*e,int*i,Ctx*c){
  Val r;r.v=0;r.t.n=0;int o=e->op[(*i)++];Val a,b,d;if(++c->steps>400){r.t=*c->P;return r;}
  #define POS(T_,x) ((int)((x)<0?0:(x)>=1?(T_).n-1:(x)*(T_).n))
  switch(o){
   case E_P:r.t=*c->P;break;case E_M:r.t=*c->M;break;case E_B:r.t=*c->B;break;
   case E_R:r.t=rnd(c->g,0,1+ri(3));break;
   case E_MEM:r.t=c->nm?c->mem[ri(c->nm)]:rnd(c->g,0,2);break;
   case E_SUB:a=ex(e,i,c);b=ex(e,i,c);r.t=sub(c->g,&a.t,POS(a.t,b.v));break;
   case E_PUT:a=ex(e,i,c);b=ex(e,i,c);d=ex(e,i,c);r.t=put(c->g,&a.t,POS(a.t,b.v),&d.t);c->ins=d.t;c->hasins=1;break;
   case E_PT:a=ex(e,i,c);b=ex(e,i,c);{int p=POS(a.t,b.v),q=a.t.op[p],k[24],n=0;for(int z=0;z<c->g->nop;z++)if(z!=q&&c->g->ar[z]==c->g->ar[q]&&c->g->ty[z]==c->g->ty[q]&&!memcmp(c->g->at[z],c->g->at[q],3)&&!((c->g->off>>z)&1))k[n++]=z;if(n)a.t.op[p]=k[ri(n)];r.t=a.t;}break;
   case E_IF:a=ex(e,i,c);{if(a.v<.5){r=ex(e,i,c);*i=end(&GE,e,*i);}else{*i=end(&GE,e,*i);r=ex(e,i,c);}}break;
   case N_U:r.v=uf();break;case N_C0:r.v=0;break;case N_C1:r.v=.25;break;case N_C2:r.v=.5;break;case N_C3:r.v=.75;break;
   case N_BLAME:a=ex(e,i,c);{double best=-9;int bp=0;for(int k=0;k<3&&c->used<c->bud;k++){int p=ri(a.t.n);Tree l=rnd(c->g,typ(c->g,&a.t,p),0);Tree x=put(c->g,&a.t,p,&l);double f=c->ev(c,&x);if(f>best){best=f;bp=p;}}r.v=(bp+.5)/a.t.n;}break; // causal probe: which node is least useful; every probe is charged
   case N_STALL:r.v=c->stall;break;case N_SIZE:a=ex(e,i,c);r.v=a.t.n/(double)c->g->maxn;break;
   case N_LT:a=ex(e,i,c);b=ex(e,i,c);r.v=a.v<b.v?0:1;break;}
  return r;}
static Tree edit(const Tree*e,Ctx*c){int i=0;c->hasins=0;c->steps=0;Val v=ex(e,&i,c);return v.t.n?v.t:*c->P;}
static void remember(Ctx*c){if(!c->hasins)return;if(c->nm<32)c->mem[c->nm++]=c->ins;else c->mem[ri(32)]=c->ins;}
// ---- task domains
typedef union{u64 w[2];u8 b[16];}V; typedef struct{int d;V leaf[8],tgt;}Task;
static V run(const Task*k,const Tree*t){static __thread V s[MX];int n=0;
  for(int i=t->n-1;i>=0;i--){int o=t->op[i];V r;if(GD[k->d].ar[o]==0){s[n++]=k->leaf[o];continue;}V a=s[--n],b;if(GD[k->d].ar[o]==2)b=s[--n];
   switch(k->d){case 0:if(o==7){r.w[0]=a.w[0]&b.w[0];r.w[1]=a.w[1]&b.w[1];}else if(o==8){r.w[0]=a.w[0]|b.w[0];r.w[1]=a.w[1]|b.w[1];}else{r.w[0]=~a.w[0];r.w[1]=~a.w[1];}break;
    case 1:for(int j=0;j<16;j++)r.b[j]=o==5?(a.b[j]+b.b[j])%251:o==6?(a.b[j]+251-b.b[j])%251:(a.b[j]*b.b[j])%251;break;
    case 2:for(int j=0;j<16;j++){if(o==4)r.b[j]=b.b[a.b[j]];else r.b[a.b[j]]=j;}break;
    default:for(int j=0;j<16;j++)r.b[j]=o==3?a.b[j]^b.b[j]:o==4?a.b[j]&b.b[j]:o==5?a.b[j]+b.b[j]:o==6?(u8)((a.b[j]<<1)|(a.b[j]>>7)):(u8)~a.b[j];}
   s[n++]=r;}
  return s[0];}
static double fit(const Task*k,const Tree*t){V v=run(k,t);double f=0;
  if(k->d==0||k->d==3)return 1-(__builtin_popcountll(v.w[0]^k->tgt.w[0])+__builtin_popcountll(v.w[1]^k->tgt.w[1]))/64.0;
  if(k->d==1){for(int j=0;j<16;j++){int q=abs(v.b[j]-k->tgt.b[j]);if(q>125)q=251-q;f+=q;}return 1-f/(16*62.5);}
  for(int j=0;j<16;j++)f+=v.b[j]==k->tgt.b[j];return f/16;}
static Task mk(int d,u64 sd,int hard){u64 a=S0,b=S1;seed(sd);Task k;memset(&k,0,sizeof k);k.d=d;
  for(int l=0;l<8;l++)for(int j=0;j<16;j++)k.leaf[l].b[j]=d==1?(l<2?ri(251):l-1):ri(256);
  if(d==0)for(int l=0;l<7;l++){k.leaf[l].w[0]=k.leaf[l].w[1]=0;for(int r=0;r<128;r++)if((r>>l)&1)k.leaf[l].w[r>>6]|=1ull<<(r&63);}
  if(d==2)for(int l=0;l<4;l++){for(int j=0;j<16;j++)k.leaf[l].b[j]=j;for(int j=15;j>0;j--){int q=ri(j+1);u8 z=k.leaf[l].b[j];k.leaf[l].b[j]=k.leaf[l].b[q];k.leaf[l].b[q]=z;}}
  for(int q=0;q<400;q++){Tree t=rnd(&GD[d],0,hard);if(t.n<hard*2+1||t.n>40)continue;k.tgt=run(&k,&t);double m=-9;for(int l=0;l<GD[d].nop;l++)if(!GD[d].ar[l]){Tree x;x.n=1;x.op[0]=l;double f=fit(&k,&x);if(f>m)m=f;}if(m<.7)break;}
  S0=a;S1=b;return k;}
static double evt(Ctx*c,const Tree*t){c->used++;return fit((Task*)c->u,t);}
#define PN 12
// search for a program with editor e; returns best normalised fitness
static double solve(const Tree*e,Task*k,int bud,int*solved){
  Ctx c;memset(&c,0,sizeof c);c.g=&GD[k->d];c.ev=evt;c.u=k;c.bud=bud;Tree p[PN];double f[PN];int best=0,last=0;
  for(int i=0;i<PN;i++){p[i]=rnd(c.g,0,3);f[i]=evt(&c,&p[i]);if(f[i]>f[best])best=i;}
  while(c.used<bud&&f[best]<1){int a=ri(PN),b=ri(PN);if(f[b]>f[a])a=b;int m=ri(PN);c.P=&p[a];c.M=&p[m];c.B=&p[best];c.fp=f[a];c.stall=(c.used-last)/(double)bud;
    Tree ch=edit(e,&c);if(c.used>=bud)break;double x=evt(&c,&ch);int dup=0;for(int i=0;i<PN;i++)if(p[i].n==ch.n&&!memcmp(p[i].op,ch.op,ch.n))dup=1;if(dup)continue;
    if(x>c.fp)remember(&c);int w=ri(PN);for(int j=0;j<3;j++){int q=ri(PN);if(f[q]<f[w])w=q;}if(w==best&&x<=f[best])continue;
    if(x>=f[w]){if(x>f[best])last=c.used;p[w]=ch;f[w]=x;best=0;for(int i=1;i<PN;i++)if(f[i]>f[best])best=i;}}
  if(solved)*solved+=f[best]>=1;return f[best]<0?0:f[best];}
// ---- editor quality U: mean result over nt tasks drawn from a set of domains
typedef struct{int dom[4],nd,nt,bud,hard;u64 ts;}Suite;
static double U(const Tree*e,const Suite*s,double*sol){double t=0;int so=0;u64 a=S0,b=S1;
  for(int i=0;i<s->nt;i++){u64 q=s->ts*1000003ull+i*7919ull+17;Task k=mk(s->dom[i%s->nd],q,s->hard);seed(q^0xABCDEF);t+=solve(e,&k,s->bud,&so);}
  S0=a;S1=b;if(sol)*sol=so/(double)s->nt;return t/s->nt;}
static double evm(Ctx*c,const Tree*t){c->used++;return U(t,(Suite*)c->u,0);}
#define MP 6
typedef struct{Tree p[MP];double f[MP];int n;Tree mem[32];int nm;}Pool;
// one meta-generation: `who` edits the editors in pool P for n charged evaluations on suite s. who==0: random editors.
void meta(const Tree*who,Pool*P,int n,const Suite*s,u64 sd,unsigned off,int keepmem,int*used){
  seed(sd);GE.off=off;Ctx c;memset(&c,0,sizeof c);c.g=&GE;c.ev=evm;c.u=(void*)s;c.bud=n;if(keepmem){memcpy(c.mem,P->mem,sizeof P->mem);c.nm=P->nm;}
  for(int i=0;i<P->n&&c.used<n;i++)P->f[i]=evm(&c,&P->p[i]);
  while(c.used<n){int best=0;for(int i=1;i<P->n;i++)if(P->f[i]>P->f[best])best=i;int a=ri(P->n),b=ri(P->n);if(P->f[b]>P->f[a])a=b;int m=ri(P->n);c.P=&P->p[a];c.M=&P->p[m];c.B=&P->p[best];c.fp=P->f[a];c.stall=c.used/(double)n;
    Tree ch;if(who)ch=edit(who,&c);else ch=rnd(&GE,0,2+ri(3));if(c.used>=n)break;if(typ(&GE,&ch,0)!=0)ch=rnd(&GE,0,3);
    int dup=0;for(int i=0;i<P->n;i++)if(P->p[i].n==ch.n&&!memcmp(P->p[i].op,ch.op,ch.n))dup=1;if(dup){c.used++;continue;}
    double x=evm(&c,&ch);if(x>c.fp)remember(&c);
    if(P->n<MP){P->p[P->n]=ch;P->f[P->n++]=x;}else{int w=0;for(int i=1;i<MP;i++)if(P->f[i]<P->f[w])w=i;if(x>P->f[w]){P->p[w]=ch;P->f[w]=x;}}}
  if(keepmem){memcpy(P->mem,c.mem,sizeof P->mem);P->nm=c.nm;}*used=c.used;GE.off=0;}
double util(const Tree*e,const Suite*s,double*sol){return U(e,s,sol);}
void rtree(Tree*t,u64 sd,int d){seed(sd);*t=rnd(&GE,0,d);}
int valid(const Tree*t){if(t->n<1||t->n>GE.maxn)return 0;for(int i=0;i<t->n;i++)if(t->op[i]>=E_NOP)return 0;int k=1;for(int i=0;i<t->n;i++){k+=GE.ar[t->op[i]]-1;if(k<=0&&i<t->n-1)return 0;}return k==0&&GE.ty[t->op[0]]==0;}
