// Single no-argument lab in a new directory; no project DB path or real credentials.
#include "held_open.hpp"
#include <filesystem>
#include <iostream>
using namespace dfq01;
using namespace dfq01::held;
namespace {
namespace fs=std::filesystem;
int checks=0;
const char* phase="startup";
void check(bool value){need(value);++checks;}
struct db {
 sqlite3* h{};
 db(const char* file,int flags){
  if(sqlite3_open_v2(file,&h,flags,nullptr)!=0){
   if(h)sqlite3_close(h);
   throw denied{};
  }
 }
 db(const db&)=delete;
 ~db(){if(h)sqlite3_close(h);}
 void close(){need(sqlite3_close(h)==0);h=nullptr;}
};
template<class F> bool refuses(F f){try{f();return false;}catch(const denied&){return true;}}
void run(){
 need(fs::current_path().filename().string().rfind("df-q01-open-",0)==0 && fs::is_empty("."));
 constexpr pin p{{1},{2},{3},4,5,100,1000};
 evidence e{};e.witness[0]=1;
 const auto a=extend(p,{},step::reserved,e);
 {
  db writer("a.db",6);
  sql(writer.h,"CREATE TABLE q01_events(ord INTEGER PRIMARY KEY,phase INTEGER UNIQUE NOT NULL,"
               "witness BLOB NOT NULL,terminal BLOB NOT NULL,ack BLOB NOT NULL);"
               "CREATE TABLE auxiliary(n INTEGER);");
  append(writer.h,0,step::reserved,e);writer.close();
 }
 need(fs::copy_file("a.db","twin.db"));
 db first("a.db",1),second("a.db",1),twin("twin.db",1);
 auto* h=first.h;
 constexpr std::uint64_t g=37;
 enrollment_view prior{};
 phase="VFS";
 check(main_file(h)!=main_file(second.h));
 check(read(twin.h,p,a));
#ifdef _WIN32
 phase="Win32_Get_Handle";
 const auto native=underlying(h),other=underlying(second.h),duplicate=underlying(twin.h);
 phase="File_ID";
 check(same_file(disk_id(native),disk_id(other)));
 check(!same_file(disk_id(native),disk_id(duplicate)));
 check(!same_open(native,other));
 prior.independently_held=other;
 check(refuses([&]{held_open wrong(twin.h,g,prior,p,a);}));
 check(refuses([&]{held_open missing(h,g,{},p,a);}));
#endif
 phase="baseline";
 using obs=held_open::observation;
 check(refuses([&]{held_open zero(h,0,prior,p,a);}));
 {
  db writer("a.db",2);
  need(sqlite3_db_readonly(writer.h,"main")==0);
  check(refuses([&]{held_open rw(writer.h,g,prior,p,a);}));
 }
 {
  held_open cut(h,g,prior,p,a);
  check(cut.inspect(h,g,p,a)==obs::consistent_snapshot_only);
  check(sqlite3_close(h)==5); // SQLITE_BUSY: lifetime pin prevented close
  check(cut.inspect(h,g,p,a)==obs::consistent_snapshot_only);
  obs other_thread=obs::consistent_snapshot_only;
  std::thread t([&]{other_thread=cut.inspect(h,g,p,a);});t.join();
  check(other_thread==obs::hold);
  check(cut.inspect(second.h,g,p,a)==obs::hold);
  check(cut.inspect(h,g,p,a)==obs::hold); // poisoned, no recovery or retry
 }
 phase="drift";
 {
  held_open cut(h,g,prior,p,a);
  check(cut.inspect(h,g+1,p,a)==obs::hold);
 }
 {
  held_open cut(h,g,prior,p,a);auto swapped=p;swapped.attempt[0]^=1;
  check(cut.inspect(h,g,swapped,a)==obs::hold);
 }
 {
  held_open cut(h,g,prior,p,a);auto b=a;b.root[0]^=1;
  check(cut.inspect(h,g,p,b)==obs::hold);
 }
 {
  held_open cut(h,g,prior,p,a);sql(h,"BEGIN");
  check(cut.inspect(h,g,p,a)==obs::hold);sql(h,"ROLLBACK");
 }
 {
  held_open cut(h,g,prior,p,a);
  stmt outstanding(h,"SELECT ord FROM q01_events");
  check(cut.inspect(h,g,p,a)==obs::hold);
 }
 phase="same_digest_external_commit";
 {
  held_open cut(h,g,prior,p,a);
  db writer("a.db",2);sql(writer.h,"INSERT INTO auxiliary VALUES(1)");writer.close();
  check(read(h,p,a)); // event chain unchanged; the underlying DB has changed
  check(cut.inspect(h,g,p,a)==obs::hold);
 }
#ifndef _WIN32
 phase="unix_moved";
 {
  held_open cut(h,g,prior,p,a);
  fs::rename("a.db","moved.db");
  check(cut.inspect(h,g,p,a)==obs::hold);
 }
#endif
 phase="close";
 first.close();second.close();twin.close();
}
}
int main(int argc,char**){
 if(argc!=1)return 64;
 try{run();std::cout<<"CUT "<<checks<<" "<<sqlite3_libversion()<<'\n';return 0;}
 catch(...){std::cerr<<"HOLD "<<phase<<" "<<checks<<'\n';return 72;}
}
