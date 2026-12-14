#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
size_t nc05_binding_fixture_bytes(unsigned,const unsigned char*,size_t,uint64_t,uint64_t,uint64_t,char*,size_t);
static unsigned digit(char c){return (unsigned)(c <= '9' ? c - '0' : c - 'a' + 10);}
static void decode(unsigned char *p,const char* s){for(size_t i=0;i<32;++i)p[i]=(unsigned char)(16*digit(s[2*i])+digit(s[2*i+1]));}
int main(void) {
 const uint64_t v[3][3]={{1,1,2},{INT64_MAX-1,INT64_MAX-1,INT64_MAX},{1,9,10}};
 const size_t sizes[3]={965,1019,966};
 const char *const names[3]={"vector1.bin","vector2.bin","vector3.bin"};
 unsigned char p[448];
 char out[1020];
 decode(p,"d0100cedfe806f81c4b5f3c983dc9964961f655e7258386e397a6b052ad1b978");
 decode(p+32,"7194fb951e4ff76704b9f08da48e6e389817a73bfdd61dba22bd2a5d8e88fc83");
 for(size_t i=2;i<14;++i) memset(p+32*i,(int)(i+1),32);
 for(size_t i=0;i<3;++i){
   memset(out,'?',sizeof(out));
   size_t n=nc05_binding_fixture_bytes(1,p,sizeof(p),v[i][0],v[i][1],v[i][2],out,1019);
   if(n!=sizes[i] || out[n]!='?') return 10;
   FILE* f=NULL;
   if(fopen_s(&f,names[i],"wb") || !f) return 11;
   size_t written=fwrite(out,1,n,f);
   if(fclose(f)!=0 || written!=n) return 12;
 }
 memset(out,'?',sizeof(out));
 if(nc05_binding_fixture_bytes(1,p,sizeof(p),INT64_MAX,1,2,out,1019)!=0) return 20;
 if(nc05_binding_fixture_bytes(1,p,sizeof(p),1,2,2,out,1019)!=0) return 21;
 if(nc05_binding_fixture_bytes(1,p,sizeof(p),1,1,2,out,1018)!=0) return 22;
 if(nc05_binding_fixture_bytes(1,p,sizeof(p)-32,1,1,2,out,1019)!=0) return 23;
 memcpy(p+12*32,p+9*32,32);
 if(nc05_binding_fixture_bytes(1,p,sizeof(p),1,1,2,out,1019)!=0) return 24;
 for(size_t i=0;i<sizeof(out);++i) if(out[i]!='?') return 25;
 puts("REJECTION_CASES=5;NO_WRITE_ON_REJECTION=1");
 return 0;
}
