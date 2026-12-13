#pragma once
// Same-open, read-only continuity component for the original_port::sample_current
// provider. Does not implement or authenticate the authority/observer itself.
#include "../sealed_store.hpp"
#include <thread>
#include <string>
#if !defined(_WIN32) && !__has_include(<sqlite3.h>)
extern "C" {
struct sqlite3_file;
int sqlite3_db_readonly(sqlite3*,const char*);
int sqlite3_file_control(sqlite3*,const char*,int,void*);
const char* sqlite3_db_filename(sqlite3*,const char*);
sqlite3_stmt* sqlite3_next_stmt(sqlite3*,sqlite3_stmt*);
}
#endif
namespace dfq01::held {
inline sqlite3_file* main_file(sqlite3* db){
 sqlite3_file* f=nullptr;
 need(sqlite3_file_control(db,"main",7,&f)==0 && f); // SQLITE_FCNTL_FILE_POINTER
 return f;
}
inline std::string filename(sqlite3* db){
 auto* p=sqlite3_db_filename(db,"main");need(p && *p);return p;
}
inline long long version(sqlite3* db){
 stmt p(db,"PRAGMA main.data_version");
 need(sqlite3_step(p.q)==100 && sqlite3_column_type(p.q,0)==1);
 auto v=sqlite3_column_int64(p.q,0);need(v>0 && sqlite3_step(p.q)==101);return v;
}
#ifdef _WIN32
inline bool same_open(HANDLE a,HANDLE b){
 auto base=GetModuleHandleW(L"kernelbase.dll");
 need(base!=nullptr);
 using compare=BOOL (WINAPI*)(HANDLE,HANDLE);
 auto fn=reinterpret_cast<compare>(GetProcAddress(base,"CompareObjectHandles"));
 need(fn!=nullptr);
 return fn(a,b)!=0;
}
inline HANDLE underlying(sqlite3* db){
 HANDLE h=nullptr;
 need(sqlite3_file_control(db,"main",29,&h)==0 && h && h!=INVALID_HANDLE_VALUE);
 return h; // SQLITE_FCNTL_WIN32_GET_HANDLE. Borrowed; never close this.
}
inline FILE_ID_INFO disk_id(HANDLE h){
 FILE_ID_INFO x{};FILE_STANDARD_INFO s{};
 need(h && h!=INVALID_HANDLE_VALUE && GetFileType(h)==FILE_TYPE_DISK &&
      GetFileInformationByHandleEx(h,FileStandardInfo,&s,sizeof s) &&
      !s.Directory && !s.DeletePending && s.NumberOfLinks==1 &&
      GetFileInformationByHandleEx(h,FileIdInfo,&x,sizeof x) &&
      x.VolumeSerialNumber && std::any_of(x.FileId.Identifier,x.FileId.Identifier+16,[](byte v){return v!=0;}));
 return x;
}
inline bool same_file(const FILE_ID_INFO& a,const FILE_ID_INFO& b) noexcept {
 return a.VolumeSerialNumber==b.VolumeSerialNumber &&
        !std::memcmp(a.FileId.Identifier,b.FileId.Identifier,16);
}
struct held_handle {
 HANDLE h{};
 void retain(HANDLE original) {
  need(!h && DuplicateHandle(GetCurrentProcess(),original,GetCurrentProcess(),
                           &h,FILE_READ_ATTRIBUTES,FALSE,0));
 }
 ~held_handle(){if(h)CloseHandle(h);}
 held_handle()=default;
 held_handle(const held_handle&)=delete;
};
struct enrollment_view { HANDLE independently_held; };
#else
// Unix test path checks SQLite VFS continuity only. No Windows file-ID claim.
struct enrollment_view {};
#endif
// Owner thread only, external source lock and exclusive connection ownership
// required for lifetime. The session owns one never-stepped statement to pin
// SQLite handle lifetime. Never close_v2, reset or share a borrowed connection.
class held_open final {
 sqlite3* const db;
 const std::thread::id owner;
 const std::uint64_t generation;
 sqlite3_file* const file;
 const std::string location;
 stmt lifetime;
 const long long initial;
 const pin locked_identity;
 const head locked_head;
 bool usable=true;
#ifdef _WIN32
 held_handle original;
 held_handle reference;
 FILE_ID_INFO id{};
#endif
 void stable(){
  need(sqlite3_db_readonly(db,"main")==1 && sqlite3_get_autocommit(db) &&
       sqlite3_next_stmt(db,nullptr)==lifetime.q && !sqlite3_next_stmt(db,lifetime.q));
  need(main_file(db)==file && filename(db)==location);
#ifdef _WIN32
  auto h=underlying(db);
  need(same_open(h,original.h) && same_file(disk_id(h),id) &&
       same_file(disk_id(reference.h),id));
#else
  int moved=-1;
  need(sqlite3_file_control(db,"main",20,&moved)==0 && moved==0); // HAS_MOVED
#endif
  need(version(db)==initial);
 }
 static sqlite3* precheck(sqlite3* h,std::uint64_t g){
  need(h && g && sqlite3_db_readonly(h,"main")==1 && sqlite3_get_autocommit(h) &&
       !sqlite3_next_stmt(h,nullptr));return h;
 }
public:
 held_open(sqlite3* h,std::uint64_t g,enrollment_view prior,const pin& p,const head& expected)
   : db(precheck(h,g)),owner(std::this_thread::get_id()),generation(g),file(main_file(db)),
     location(filename(db)),lifetime(db,"SELECT 1"),initial(version(db)),
     locked_identity(p),locked_head(expected) {
#ifdef _WIN32
  id=disk_id(prior.independently_held);
  const auto current=underlying(db);
  need(same_file(disk_id(current),id));
  reference.retain(prior.independently_held);original.retain(current);
#else
  (void)prior;
#endif
  stable();same(scan(db,locked_identity),locked_head);stable();
 }
 held_open(const held_open&)=delete;
 // Do not convert this into a trust verdict. The monitor is diagnostic only.
 enum class observation { hold, consistent_snapshot_only };
 [[nodiscard]] observation inspect(sqlite3* h,std::uint64_t g,const pin& identity,
                                    const head& expected) noexcept {
  if(owner!=std::this_thread::get_id())return observation::hold;
  try {
   need(usable && db==h && generation==g);
   same(expected,locked_head);
   stable();same(scan(db,identity),locked_head);stable();
   return observation::consistent_snapshot_only;
  }catch(...){usable=false;return observation::hold;}
 }
};
}
