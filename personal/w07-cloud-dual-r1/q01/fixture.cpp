// Standalone opt-in lab only; accepts no database path or effect request.
// Run only via run.py in its new isolated temp directory.
#include "sealed_store.hpp"
#include <iostream>
#include <string>
#include <cstdlib>
#include <filesystem>
using namespace dfq01;
namespace {
struct db {
 sqlite3* h{};
 db(bool create){
  need(sqlite3_open_v2("fixture.db",&h,create?6:2,nullptr)==0);
  need(sqlite3_busy_timeout(h,2000)==0); // bounded wait for fixture lock acquisition; no attempt replay
  sql(h,"PRAGMA synchronous=EXTRA;PRAGMA trusted_schema=OFF;");
 }
 ~db(){sqlite3_close(h);}
};
constexpr pin fixed{{1},{2},{3},4,5,100,1000};
struct check {
 head latest;
 bool revoked=false,late=false,lost=false;
 bool before(head a,head){same(a,latest);return !revoked;}
 bool recheck(head a,head){same(a,latest);return !late;}
 bool after(head a,head b){same(a,latest);latest=b;return !lost;}
};
evidence sample(step n){
 evidence e{};e.witness[0]=static_cast<dfq01::byte>(static_cast<int>(n)+1);
 if(n==step::witnessed){
  e.terminal.resize(116);auto& t=e.terminal;
  std::memcpy(t.data(),"Q01END02",8);
  t[8]=3;t[24]=1;t[32]=3;t[40]=4;t[72]=2;t[80]=1;t[84]=5;
  e.ack={1,0,3,4};
 }
 return e;
}
head expected(int n){
 hash chain{};
 for(int i=0;i<=n;i++) chain=extend(fixed,chain,static_cast<step>(i),sample(static_cast<step>(i))).root;
 return {static_cast<step>(n),chain};
}
int go(const std::string& action){
 const bool init=action=="init";
 namespace fs=std::filesystem;
 need(fs::current_path().filename().string().rfind("df-q01-lab-",0)==0);
 auto path=fs::symlink_status("fixture.db");
 need(init?!fs::exists(path):(fs::is_regular_file(path) && fs::hard_link_count("fixture.db")==1));
 db file(init);auto* d=file.h;
 const auto a=expected(0),b=expected(1),c=expected(2),w=expected(3),r=expected(4);
 auto change_to=[&](head previous,step next,check& g,evidence e){
  head out{};bool ok=change(d,fixed,previous,next,e,g,out);
  if(ok){same(out,g.latest);need(read(d,fixed,out));}
  return ok;
 };
 if(init){
  sql(d,"BEGIN IMMEDIATE;CREATE TABLE q01_events(ord INTEGER PRIMARY KEY,phase INTEGER UNIQUE NOT NULL,"
        "witness BLOB NOT NULL,terminal BLOB NOT NULL,ack BLOB NOT NULL);");
  append(d,0,step::reserved,sample(step::reserved));sql(d,"COMMIT");need(read(d,fixed,a));
  std::cout<<"sqlite="<<sqlite3_libversion()<<'\n';return 0;
 }
 if(action=="acquire"){
  check g{a};need(change_to(a,step::acquired,g,sample(step::acquired)));
 } else if(action=="race"){
  check g{b};return change_to(b,step::spent,g,sample(step::spent))?0:79;
 } else if(action=="spent"){
  need(read(d,fixed,c));need(!read(d,fixed,b));check g{b};
  need(!change_to(b,step::spent,g,sample(step::spent)));
 } else if(action=="interrupted"){
  sql(d,"BEGIN IMMEDIATE");same(scan(d,fixed),b);append(d,2,step::spent,sample(step::spent));
  std::_Exit(70); // no dispatch; deliberately abandon lab transaction before commit
 } else if(action=="uncommitted"){
  need(read(d,fixed,b) && !read(d,fixed,c)); // no reissue
 } else if(action=="lost_return"){
  check g{b};g.lost=true;need(!change_to(b,step::spent,g,sample(step::spent)));
  std::_Exit(71); // COMMIT returned, no usable positive response
 } else if(action=="denials"){
  check revoked{b};revoked.revoked=true;
  check late{b};late.late=true;
  for(auto g:{revoked,late})need(!change_to(b,step::spent,g,sample(step::spent)));
  check wrong{c};need(!change_to(b,step::spent,wrong,sample(step::spent)));
  check g{b};need(!change_to(b,step::witnessed,g,sample(step::witnessed)));
  auto other=fixed;other.fence++;need(!read(d,other,b));
  other=fixed;other.attempt[2]++;need(!read(d,other,b));
  other=fixed;other.generation++;need(!read(d,other,b));
  need(read(d,fixed,b));
 } else if(action=="terminal"){
  check g{c};
  need(!change_to(c,step::released,g,sample(step::released)));
  auto e=sample(step::witnessed);e.terminal[8]^=1;need(!change_to(c,step::witnessed,g,e));
  e=sample(step::witnessed);e.terminal.pop_back();need(!change_to(c,step::witnessed,g,e));
  e=sample(step::witnessed);e.ack.clear();need(!change_to(c,step::witnessed,g,e));
  need(change_to(c,step::witnessed,g,sample(step::witnessed)));same(g.latest,w);
 } else if(action=="finish"){
  check g{w};need(change_to(w,step::released,g,sample(step::released)));same(g.latest,r);
 } else if(action=="closed"){
  need(read(d,fixed,r));check g{r};
  need(!change_to(r,step::released,g,sample(step::released)));
  need(!change_to(r,step::taken,g,sample(step::taken)));
 } else if(action=="takeover"){
  check g{b};need(change_to(b,step::taken,g,sample(step::taken)));
  need(!change_to(g.latest,step::spent,g,sample(step::spent)));
 } else if(action=="prior"){
  need(read(d,fixed,b) && !read(d,fixed,r)); // older snapshot against later retained head
 } else if(action=="invalid_ack"){
  need(read(d,fixed,w));
  sql(d,"UPDATE main.q01_events SET ack=x'01000305' WHERE ord=3");
  need(!read(d,fixed,w));
 } else return 64;
 return 0;
}
}
int main(int argc,char** argv){
 if(argc!=2)return 64;
 try{return go(argv[1]);}catch(...){return 72;}
}
