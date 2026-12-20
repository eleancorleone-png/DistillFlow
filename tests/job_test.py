from pathlib import Path
import sys, subprocess, os, time, runpy
here=Path(__file__).resolve()
ready=here.parent/"synthetic.ready"
if len(sys.argv)>1:
    mode=sys.argv[1]
    if mode=="writer":
        ready.touch(exist_ok=False)
        time.sleep(12)
    else:
        child=subprocess.Popen([sys.executable,"-I","-B","-S",str(here),"writer"],
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        while not ready.exists(): time.sleep(.01)
        if mode=="blocked":
            child.stdout.read(1)
        elif mode=="lost":
            os._exit(74)
        elif mode=="exit":
            os._exit(0)
        else:
            os._exit(22)
else:
    run=runpy.run_path(str(here.parents[1]/"tools"/"private_job.py"))["supervise"]
    for mode,code in [("blocked",74),("lost",74),("exit",0)]:
        start=time.monotonic()
        result=run(here,[mode],1.5,{"SystemRoot":os.environ["SystemRoot"]})
        elapsed=time.monotonic()-start
        assert ready.exists()
        ready.unlink()
        assert result[0]==code and result[1]>=2 and result[2]==0 and elapsed<5 and (mode!="blocked" or elapsed>=1.45),result
        print(mode,result,round(elapsed,2))
