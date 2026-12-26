// ARM Linux EABI, checkers KD_INX. No argument = read only.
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
    if(argc!=2 || pll!=220||t[3]!=960||t[4]!=20||t[5]!=20)return 3;
    // One-shot KD_INX boot setting, HFP 248 only.
    if(s[0]=='b'&&s[1]=='o'&&s[2]=='o'&&s[3]=='t'&&!s[4]){
        if(t[2]!=30 || (t[1]!=52 && t[1]!=592 && t[1]!=248))return 3;
        if(t[1]!=248 && set(fd,14,248))return 4;
        int now=get(fd,14);
        show("applied_HFP",now);
        if(now!=248){set(fd,14,t[1]);return 5;}
        return 0;
    }
    return 3;
}
asm(".text\n.arm\n.global _start\n_start:\nldr r0,[sp]\nadd r1,sp,#4\nbl run\nmov r7,#1\nsvc 0");
