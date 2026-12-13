// Q04-H1-LEASE-DESCRIPTOR-N1: fresh metadata only, never a grant.
internal static class Q04LeaseN1 {
    internal enum Result { UnknownHold, ConflictHold, ConsistentHold }
    internal const bool Qualified=false, Release=false, Retry=false;
    internal struct Descriptor {
        internal readonly string Attempt, Scope, Tree, Custodian, Observer, Fid;
        internal readonly long Generation;
        internal Descriptor(string attempt, string scope, string tree,
            string custodian, string observer, string fid, long generation) {
            Attempt=attempt; Scope=scope; Tree=tree; Custodian=custodian;
            Observer=observer; Fid=fid; Generation=generation;
        }
    }
    private static bool Pin(string s, int n) {
        if (s==null || s.Length!=n) return false;
        bool nonzero=false;
        foreach (char c in s) {
            if (!(c>='0' && c<='9' || c>='a' && c<='f')) return false;
            nonzero |= c!='0';
        }
        return nonzero;
    }
    private static bool Shape(Descriptor d) {
        return d.Generation>0 && Pin(d.Attempt,64) && Pin(d.Scope,64)
            && Pin(d.Tree,64) && Pin(d.Custodian,64) && Pin(d.Observer,64)
            && d.Fid!=null && d.Fid.Length==48
            && Pin(d.Fid.Substring(0,16),16) && Pin(d.Fid.Substring(16),32);
    }
    private static bool Same(Descriptor a, Descriptor b) {
        return a.Attempt==b.Attempt && a.Scope==b.Scope && a.Tree==b.Tree
            && a.Custodian==b.Custodian && a.Observer==b.Observer
            && a.Fid==b.Fid && a.Generation==b.Generation;
    }
    internal static Result Compare(Descriptor pin, Descriptor lease, Descriptor witness) {
        if (!Shape(pin) || !Shape(lease) || !Shape(witness)) return Result.UnknownHold;
        if (pin.Custodian==pin.Observer || !Same(pin,lease) || !Same(pin,witness))
            return Result.ConflictHold;
        return Result.ConsistentHold;
    }
}
