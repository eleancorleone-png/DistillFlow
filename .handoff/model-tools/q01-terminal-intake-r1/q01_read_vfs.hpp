#pragma once
// SQLite-owning module only. One non-default registration, one owner and
// one read-only main open. Not q15/q16, a write VFS or a commissioning root.
// Serialize registration/use/removal in the isolated owner. The owner must
// keep this nonmovable scope and the parent alive through close + uninstall.
// The path narrows I/O; only independent object pins can establish identity.
#include <sqlite3.h>
#include <climits>
#include <cstdint>
#include <cstring>
#include <new>
#include <string>
#include <thread>
#include <type_traits>

namespace df::q01 {
// The G16 parent and the R13 parent are distinct SQLite registrations.
// An explicit in-process pin, not an external string or a search order.
enum class reader_parent { platform, win32_longpath };
class read_vfs final {
    reader_parent profile=reader_parent::platform;
    static bool parent_matches(const sqlite3_vfs* candidate,reader_parent kind) noexcept {
        const char* expected=nullptr;
#ifdef _WIN32
        if(kind==reader_parent::platform) expected="win32";
        if(kind==reader_parent::win32_longpath) expected="win32-longpath";
#else
        if(kind==reader_parent::platform) expected="unix";
#endif
        // NULL to sqlite3_vfs_find selects the default. Never fall back.
        return expected && candidate && sqlite3_vfs_find(expected)==candidate &&
               candidate->zName && std::strcmp(candidate->zName,expected)==0;
    }
    // SQLite allocates szOsFile. The native parent file follows our header;
    // its methods always receive the original parent pointer, never the shim.
    struct file {
        sqlite3_file top;
        read_vfs* scope;
        sqlite3_file* inner;
    };
    static_assert(std::is_standard_layout_v<file> && sizeof(file)%8==0);
    sqlite3_vfs api{};
    sqlite3_vfs* base=nullptr;
    file* live=nullptr;
    const std::thread::id owner=std::this_thread::get_id();
    std::string input, path, journal, wal;
    std::uint64_t generation=0, epoch=0;
    bool close_uncertain=false;
    bool registered=false, attempted=false, shared=false, failed=false, closed=false;

    bool here() const noexcept {return owner==std::this_thread::get_id();}
    static read_vfs& self(sqlite3_vfs* v) noexcept {
        return *static_cast<read_vfs*>(v->pAppData);
    }
    static file& rec(sqlite3_file* p) noexcept {return *reinterpret_cast<file*>(p);}
    static int close_file(sqlite3_file* p) noexcept {
        auto& f=rec(p);
        auto& s=*f.scope;
        const int rc=f.inner->pMethods->xClose(f.inner);
        s.close_uncertain=!s.here() || s.live!=&f || rc!=SQLITE_OK;
        s.failed=s.failed || s.close_uncertain;
        s.shared=false;
        s.live=nullptr;
        s.closed=true;
        p->pMethods=nullptr;
        return rc; // an earlier read refusal is not a close failure
    }
    static int open_file(sqlite3_vfs* v,sqlite3_filename z,sqlite3_file* p,int flags,int* out) noexcept {
        auto& s=self(v);
        auto* f=::new(static_cast<void*>(p)) file{};
        constexpr int required=SQLITE_OPEN_MAIN_DB|SQLITE_OPEN_READONLY;
        if(!s.here() || !s.registered || s.attempted || !z || s.path!=z ||
           (flags & ~SQLITE_OPEN_NOFOLLOW)!=required) return SQLITE_CANTOPEN;
        s.attempted=true; // no re-open, including after parent failure
        f->scope=&s;
        f->inner=reinterpret_cast<sqlite3_file*>(f+1);
        std::memset(f->inner,0,static_cast<std::size_t>(s.base->szOsFile));
        int actual=0;
        const int rc=s.base->xOpen(s.base,z,f->inner,flags,&actual);
        if(rc!=SQLITE_OK || !f->inner->pMethods || !(actual&SQLITE_OPEN_READONLY) ||
           (actual&(SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE))){
            s.failed=true;
            if(f->inner->pMethods)
                s.close_uncertain=f->inner->pMethods->xClose(f->inner)!=SQLITE_OK;
            return rc==SQLITE_OK ? SQLITE_CANTOPEN : rc;
        }
        if(out) *out=actual;
        f->top.pMethods=methods();
        s.live=f;
        return SQLITE_OK;
    }
    static int access_file(sqlite3_vfs* v,const char* z,int flags,int* result) noexcept {
        auto& s=self(v);
        *result=0;
        if(!s.here() || !z || (z!=s.path && z!=s.journal && z!=s.wal))
            return SQLITE_IOERR_ACCESS;
        const int rc=s.base->xAccess(s.base,z,flags,result);
        // Never hide evidence of a sidecar or try recovery in this reader.
        if(rc==SQLITE_OK && *result && z!=s.path) return SQLITE_IOERR_ACCESS;
        return rc;
    }
    static int lock_file(sqlite3_file* p,int level) noexcept {
        auto& f=rec(p);
        auto& s=*f.scope;
        if(!s.here() || s.failed || level!=SQLITE_LOCK_SHARED) return SQLITE_IOERR_LOCK;
        const auto* ops=f.inner->pMethods;
        const int rc=ops->xLock(f.inner,level);
        if(rc!=SQLITE_OK || s.shared) return rc;
        // Reject WAL even if no WAL file currently exists: check the SQLite
        // header on the SAME file under the actual parent SHARED lock.
        unsigned char hdr[100]{};
        if(ops->xRead(f.inner,hdr,static_cast<int>(sizeof hdr),0)!=SQLITE_OK ||
           std::memcmp(hdr,"SQLite format 3",16) || hdr[18]!=1 || hdr[19]!=1 ||
           s.epoch==UINT64_MAX){
            s.failed=true;
            ops->xUnlock(f.inner,SQLITE_LOCK_NONE);
            return SQLITE_IOERR_LOCK;
        }
        ++s.epoch;
        s.shared=true;
        return SQLITE_OK;
    }
    static int unlock_file(sqlite3_file* p,int level) noexcept {
        auto& f=rec(p);
        auto& s=*f.scope;
        if(!s.here()) return SQLITE_IOERR_UNLOCK;
        const int rc=f.inner->pMethods->xUnlock(f.inner,level);
        if(rc!=SQLITE_OK) s.failed=true;
        if(level==SQLITE_LOCK_NONE || s.failed) s.shared=false;
        return rc;
    }
    static int control(sqlite3_file* p,int op,void* arg) noexcept {
        auto& f=rec(p);
        if(!f.scope->here()) return SQLITE_IOERR;
        // VFS_POINTER/FILE_POINTER are answered by SQLite's pager. The
        // Win32 handle stays borrowed from this exact underlying object.
        if(op==SQLITE_FCNTL_LOCKSTATE || op==SQLITE_FCNTL_HAS_MOVED ||
           op==SQLITE_FCNTL_WIN32_GET_HANDLE)
            return f.inner->pMethods->xFileControl(f.inner,op,arg);
        if(op!=SQLITE_FCNTL_VFSNAME) return SQLITE_NOTFOUND;
        auto** dst=static_cast<char**>(arg);
        *dst=sqlite3_mprintf("%s",label);
        return *dst ? SQLITE_OK : SQLITE_NOMEM;
    }
    static const sqlite3_io_methods* methods() noexcept {
        static const sqlite3_io_methods ops=[]{
            sqlite3_io_methods io{};
            io.iVersion=1; // no shared-memory, WAL, mmap or unfetched reads
            io.xClose=close_file;
            io.xRead=[](sqlite3_file* p,void* dst,int count,sqlite3_int64 pos) {
                auto& f=rec(p);
                if(!f.scope->here() || f.scope->failed) return SQLITE_IOERR_READ;
                return f.inner->pMethods->xRead(f.inner,dst,count,pos);
            };
            io.xWrite=[](sqlite3_file*,const void*,int,sqlite3_int64){return SQLITE_READONLY;};
            io.xTruncate=[](sqlite3_file*,sqlite3_int64){return SQLITE_READONLY;};
            io.xSync=[](sqlite3_file*,int){return SQLITE_READONLY;};
            io.xFileSize=[](sqlite3_file* p,sqlite3_int64* size){
                auto& f=rec(p);
                if(!f.scope->here()) return SQLITE_IOERR_FSTAT;
                return f.inner->pMethods->xFileSize(f.inner,size);
            };
            io.xLock=lock_file;
            io.xUnlock=unlock_file;
            io.xCheckReservedLock=[](sqlite3_file* p,int* result){
                auto& f=rec(p);
                if(!f.scope->here()) return SQLITE_IOERR_CHECKRESERVEDLOCK;
                return f.inner->pMethods->xCheckReservedLock(f.inner,result);
            };
            io.xFileControl=control;
            io.xSectorSize=[](sqlite3_file* p){
                auto& f=rec(p);
                return f.inner->pMethods->xSectorSize(f.inner);
            };
            io.xDeviceCharacteristics=[](sqlite3_file*){return 0;}; // never claim immutable
            return io;
        }();
        return &ops;
    }

public:
    static constexpr const char* label="df-q01-held-ro-v1";
    read_vfs()=default;
    read_vfs(const read_vfs&)=delete;
    read_vfs& operator=(const read_vfs&)=delete;
    [[nodiscard]] bool install(sqlite3_vfs* parent,const char* approved,std::uint64_t open_id,
                               reader_parent required_parent=reader_parent::platform) {
        if(!here() || base || !open_id || !approved || !*approved ||
           !parent_matches(parent,required_parent) || sqlite3_vfs_find(label) ||
           parent->szOsFile<=0 || parent->szOsFile>INT_MAX-static_cast<int>(sizeof(file)) ||
           parent->mxPathname<=0 || parent->mxPathname>=INT_MAX) return false;
        const auto maximum=static_cast<std::size_t>(parent->mxPathname);
        // winFullPathname can truncate at mxPathname. Check *both* input
        // and expanded path; preserve SQLite's eight-byte journal reserve.
        if(maximum<=8 || std::strlen(approved)>maximum-8) return false;
        base=parent;
        profile=required_parent;
        generation=open_id;
        input=approved;
        path.resize(static_cast<std::size_t>(parent->mxPathname)+1);
        if(parent->xFullPathname(parent,approved,parent->mxPathname+1,path.data())!=SQLITE_OK)
            return false;
        path.resize(std::strlen(path.c_str()));
        if(path.empty() || path.size()>maximum-8) return false;
        journal=path+"-journal";
        wal=path+"-wal";
        api.iVersion=1;
        api.szOsFile=static_cast<int>(sizeof(file))+parent->szOsFile;
        api.mxPathname=parent->mxPathname;
        api.zName=label;
        api.pAppData=this;
        api.xOpen=open_file;
        api.xDelete=[](sqlite3_vfs*,const char*,int){return SQLITE_IOERR_DELETE;};
        api.xAccess=access_file;
        api.xFullPathname=[](sqlite3_vfs* v,const char* z,int n,char* dst){
            auto& s=self(v);
            if(!s.here() || !z || (z!=s.input && z!=s.path)) return SQLITE_CANTOPEN;
            const int rc=s.base->xFullPathname(s.base,z,n,dst);
            return rc==SQLITE_OK && s.path==dst ? SQLITE_OK : SQLITE_CANTOPEN;
        };
        api.xDlOpen=[](sqlite3_vfs*,const char*)->void*{return nullptr;};
        api.xDlError=[](sqlite3_vfs*,int n,char* e){if(n>0) *e=0;};
        api.xDlSym=[](sqlite3_vfs*,void*,const char*)->void(*)(){return nullptr;};
        api.xDlClose=[](sqlite3_vfs*,void*){};
        api.xRandomness=[](sqlite3_vfs* v,int n,char* dst){
            auto* b=self(v).base; return b->xRandomness(b,n,dst);
        };
        api.xSleep=[](sqlite3_vfs* v,int us){
            auto* b=self(v).base; return b->xSleep(b,us);
        };
        api.xCurrentTime=[](sqlite3_vfs* v,double* value){
            auto* b=self(v).base; return b->xCurrentTime(b,value);
        };
        registered=sqlite3_vfs_register(&api,0)==SQLITE_OK;
        return registered;
    }
    [[nodiscard]] std::uint64_t read_epoch() const noexcept {
        return here() && live && shared && !failed ? epoch : 0;
    }
    [[nodiscard]] bool observes(const sqlite3_vfs* v,const sqlite3_file* p,
                                std::uint64_t open_id,std::uint64_t snapshot) const noexcept {
        return here() && registered && live && &live->top==p && v==&api &&
               sqlite3_vfs_find(label)==v && parent_matches(base,profile) && open_id==generation &&
               snapshot && snapshot==read_epoch();
    }
    [[nodiscard]] bool uninstall() noexcept {
        if(!here() || live || !registered || sqlite3_vfs_find(label)!=&api ||
           sqlite3_vfs_unregister(&api)!=SQLITE_OK) return false;
        registered=false;
        return true; // registration only, not proof of a successful close
    }
    // SQLite close can discard xClose's status. Do not infer success from
    // an absent live file or from unregistering a still-referenced VFS.
    [[nodiscard]] bool unresolved_close() const noexcept {return close_uncertain || live;}
    [[nodiscard]] bool fixture_closed() const noexcept {return closed && !failed;}
};
} // namespace df::q01
