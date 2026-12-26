// ARM Linux EABI, checkers ST7701S. No argument = read only.
typedef unsigned U;
static int call(int n, int a, U b, U c) {
    register int r0 asm("r0")=a, r1 asm("r1")=b, r2 asm("r2")=c, r7 asm("r7")=n;
    asm volatile("svc 0":"+r"(r0):"r"(r1),"r"(r2),"r"(r7):"memory","cc");
    return r0;
}
static void show(const char *label,int x){
    char buf[64]; int i=0;
    while(*label) buf[i++]=*label++;
    buf[i++]='=';
    if(x<0){buf[i++]='-';x=-x;}
    int start=i;
    do {buf[i++]='0'+x%10;x/=10;}while(x);
    for(int j=start,k=i-1;j<k;j++,k--){char t=buf[j];buf[j]=buf[k];buf[k]=t;}
    buf[i++]='\n';call(4,1,(U)buf,i);
}
static int get(int fd,int type){
    U pair[2]={type,~0u};
    int err=call(54,fd,0x80045849,(U)pair);
    return err ? -1 : (int)pair[1];
}
static int set(int fd,int type,int v){
    U pair[2]={type,v};
    return call(54,fd,0x40045835,(U)pair);
}
struct profile { const char *name; int pll,hbp,vfp,vbp,stock,limit; };
static const struct profile profiles[]={
    {"kd_inx",220,30,20,20,52,592},
    {"inx",212,20,20,16,30,560},
    {"kd_ctp",212,20,20,16,30,352},
    {"truly",209,20,20,20,20,352},
    {"protokd",213,12,6,6,50,352},
    {"kd_hsd",212,30,16,20,20,352},
};
static int same(const char *a,const char *b){
    while(*a && *a==*b){a++;b++;}
    return *a==*b;
}
static int allowed(int v,const struct profile *p){
    return v==p->stock || (v>=52 && v<=p->limit && v%4==0);
}
int run(int argc,char **argv){
    int fd=call(5,(U)"/sys/kernel/debug/fbconfig",0,0);
    if(fd<0){show("open",fd);return 1;}
    int pll=-1;
    if(call(54,fd,0x80045848,(U)&pll))return 2;
    show("PLL",pll);
    // The driver's VPW getter actually returns VACT_NL.
    const char *names[]={"HPW","HFP","HBP","VACT","VFP","VBP"};
    int t[6];
    for(int i=0;i<6;i++)show(names[i],t[i]=get(fd,13+i));
    if(argc==1)return 0;
    char *s=argv[1];
    if(argc!=3 || t[3]!=960)return 3;
    const struct profile *p=0;
    for(U i=0;i<sizeof profiles/sizeof profiles[0];i++)
        if(same(s,profiles[i].name))p=&profiles[i];
    if(!p || pll!=p->pll || t[2]!=p->hbp || t[4]!=p->vfp || t[5]!=p->vbp)return 3;
    int target=0;
    for(int i=0;argv[2][i];i++){
        char ch=argv[2][i];
        if(i>=3 || ch<'0' || ch>'9')return 3;
        target=target*10+ch-'0';
    }
    if(!allowed(target,p)||!allowed(t[1],p))return 3;
    if(t[1]!=target && set(fd,14,target))return 4;
    int now=get(fd,14);
    show("applied_HFP",now);
    if(now!=target){set(fd,14,t[1]);return 5;}
    return 0;
}
asm(".text\n.arm\n.global _start\n_start:\nldr r0,[sp]\nadd r1,sp,#4\nbl run\nmov r7,#1\nsvc 0");
