/* Bare-metal model test: random ASID switches, remaps, TLB maintenance and code changes. */
typedef unsigned u; typedef volatile u vu;
#define N 8            /* address spaces */
#define P 64           /* private pages */
#define G 16           /* global pages */
#define F 40           /* physical pages, each starts with a tiny function returning its tag */
#define PHYS 0x60400000u
static u l1[N][4096] __attribute__((aligned(16384))), l2[N][256] __attribute__((aligned(1024))), lg[256] __attribute__((aligned(1024)));
static unsigned char map[N][P], gmap[G]; static u tag[F]; static u seed=12345, cur, loads, calls;
static u rnd(u n){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed%n;}
static void semi(int op,const void*p){register int r0 asm("r0")=op;register const void*r1 asm("r1")=p;asm volatile("svc 0x123456"::"r"(r0),"r"(r1):"memory");}
static void die(const char*m){semi(4,m);semi(24,(void*)0x20023);for(;;);}
#define MCR(v,crn,crm,op2) asm volatile("mcr p15,0,%0,c" #crn ",c" #crm "," #op2::"r"(v):"memory")
#define SYNC() asm volatile("dsb\n isb":::"memory")
static u code(u t){return 0xe3000000u|((t&0xf000)<<4)|(t&0xfff);}          /* movw r0,#t */
static void setcode(u f,u t){vu*p=(vu*)(PHYS+f*4096);p[1]=code(t);p[2]=0xe12fff1e;p[0]=t;tag[f]=t;SYNC();MCR(0,7,5,0);SYNC();}
static u pte(u f,u ng){return (PHYS+f*4096)|0x32|(ng<<11);}            /* small page, AP=11, executable */
static void sw(u a){MCR(0,13,0,1);asm volatile("isb");MCR((u)l1[a]|0x6a,2,0,0);asm volatile("isb");MCR((a+1)|(a<<8),13,0,1);asm volatile("isb");MCR(0,8,7,2);SYNC();cur=a;}
static void inv(u va){
#ifndef NOINV
 SYNC();MCR(va,8,7,1);
#endif
 SYNC();}
static void check(u va,u f){vu*p=(vu*)va;
 switch(rnd(4)){case 0:if(((u(*)(void))(va+4))()!=tag[f])die("STALE CODE\n");calls++;break;
 case 1:{u t=rnd(65536);p[0]=t;if(*(vu*)(PHYS+f*4096)!=t)die("WRONG WRITE\n");p[0]=tag[f];break;}
 case 2:{u t=rnd(65536);p[1]=code(t);p[0]=t;tag[f]=t;SYNC();MCR(0,7,5,0);SYNC();if(((u(*)(void))(va+4))()!=t)die("STALE OWN CODE\n");break;}
 default:if(p[0]!=tag[f])die("STALE PAGE\n");loads++;}}
void main_(void){
 for(u i=0;i<F;i++)setcode(i,1000+i);
 for(u a=0;a<N;a++){for(u i=0;i<4096;i++)l1[a][i]=0;for(u i=0;i<16;i++)l1[a][0x600+i]=0x60000c02+(i<<20);
  l1[a][0x100]=0x10000c02;                     /* peripherals, unused */
  l1[a][0x700]=(u)l2[a]|1;l1[a][0x701]=(u)lg|1;for(u i=0;i<P;i++)l2[a][i]=pte(map[a][i]=rnd(F),1);}
 for(u i=0;i<G;i++)lg[i]=pte(gmap[i]=rnd(F),0);
 MCR(3,3,0,0);MCR((u)l1[0]|0x6a,2,0,0);MCR(1,13,0,1);SYNC();{u r;asm volatile("mrc p15,0,%0,c1,c0,0":"=r"(r));r|=1;MCR(r,1,0,0);}SYNC();
 for(u n=0;n<ROUNDS;n++){
  if(!rnd(3))sw(rnd(N));
  switch(rnd(24)){
  case 0:{u p=rnd(P);l2[cur][p]=pte(map[cur][p]=rnd(F),1);inv(0x70000000+p*4096+cur+1);break;}
  case 1:case 2:{u a=rnd(N),p=rnd(P);l2[a][p]=pte(map[a][p]=rnd(F),1);inv(0x70000000+p*4096+a+1);break;}
  case 3:{u p=rnd(G);lg[p]=pte(gmap[p]=rnd(F),0);inv(0x70100000+p*4096+rnd(N)+1);break;}
  case 4:{u a=rnd(N);for(u p=0;p<P;p+=3)l2[a][p]=pte(map[a][p]=rnd(F),1);SYNC();MCR(a+1,8,7,2);SYNC();break;}
  case 5:if(!rnd(6)){for(u a=0;a<N;a++){u p=rnd(P);l2[a][p]=pte(map[a][p]=rnd(F),1);}SYNC();MCR(0,8,7,0);SYNC();}break;
  case 6:setcode(rnd(F),rnd(65536));break;
  }
  for(u k=0;k<4;k++){if(rnd(5)){u p=rnd(P);check(0x70000000+p*4096,map[cur][p]);}else{u p=rnd(G);check(0x70100000+p*4096,gmap[p]);}}
 }
 semi(4,"ASID model OK\n");semi(24,(void*)0x20026);for(;;);}
asm(".global _start\n_start: cpsid if\n ldr sp,=0x603f0000\n bl main_\n");
