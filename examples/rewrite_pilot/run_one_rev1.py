"""Child process. Runs one rewrite on the texts given on standard input (python -I, blocked from files, network and processes).
  answers <module>            JSON list of texts in, JSON list of answers out (numbers only, no quoted words)
  tests <module> <tests>      runs the author's tests, prints counts"""
import sys,os,json,traceback
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode=True
import io,unittest,html,re,contextlib
import guard_rev1 as g
mode,mod=sys.argv[1:3]; src=open(mod,encoding='utf8').read(); real=sys.stdout
if mode=='answers':
    texts=json.load(io.TextIOWrapper(sys.stdin.buffer,encoding='utf8')); out={'answers':None,'error':None}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            m=g.load(src); a=[]
            for t in texts:
                r=m.read(t); v=r[0]
                if not (v is None or type(v) is int): raise TypeError('first value is '+type(v).__name__)
                a.append(v)
        out['answers']=a
    except BaseException as e: out['error']=type(e).__name__+': '+str(e)[:200]
else:
    tsrc=open(sys.argv[3],encoding='utf8').read(); out={'ran':0,'bad':0,'load_error':None}
    if not tsrc.strip(): out['load_error']='no tests'
    else:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                g.load(src); tm=g.load(tsrc,'test_enrol_rule'); s=unittest.defaultTestLoader.loadTestsFromModule(tm)
                r=unittest.TextTestRunner(stream=io.StringIO()).run(s); out['ran']=r.testsRun; out['bad']=len(r.failures)+len(r.errors)
        except BaseException as e: out['load_error']=type(e).__name__+': '+str(e)[:200]
real.write('RESULT'+json.dumps(out)); real.flush()
