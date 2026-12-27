"""Loads one untrusted rewrite safely. Static check first: only harmless standard modules, no names that reach files, network or eval.
Then an audit hook stops any file opened for writing, socket, or new process while the rewrite runs."""
import ast,sys,types
OK={'re','html','typing','functools','itertools','collections','string','unicodedata','dataclasses','enum','math','operator','bisect','__future__','unittest','enrol_rule','abc','textwrap','types','numbers','contextlib'}
BAD={'open','exec','eval','compile','__import__','input','breakpoint','globals','vars','setattr','delattr','__builtins__','__subclasses__','__globals__','__loader__','__spec__'}
def static(src):
    out=[]
    for n in ast.walk(ast.parse(src)):
        if isinstance(n,ast.Import): out+=['import '+a.name for a in n.names if a.name.split('.')[0] not in OK]
        elif isinstance(n,ast.ImportFrom):
            if (n.module or '').split('.')[0] not in OK: out.append('from '+str(n.module))
        elif isinstance(n,ast.Name) and n.id in BAD: out.append('name '+n.id)
        elif isinstance(n,ast.Attribute) and n.attr in BAD and n.attr!='compile': out.append('attribute '+n.attr) # re.compile is ordinary
    return out
ON=False
def hook(ev,args):
    if ev.startswith(('socket.','subprocess.','os.system','os.exec','os.spawn','shutil.','ctypes.','winreg.','urllib.')) or ev in('os.remove','os.rename','os.mkdir','os.rmdir','os.startfile'): raise PermissionError('blocked '+ev)
    if ev=='open' and isinstance(args[1],str) and any(c in args[1] for c in 'wax+'): raise PermissionError('blocked write')
def load(src,name='enrol_rule'):
    global ON
    bad=static(src)
    if bad: raise PermissionError('static check: '+', '.join(bad))
    code=compile(src,name+'.py','exec')
    m=types.ModuleType(name); m.__file__=name+'.py'; sys.modules[name]=m
    if not ON: ON=True; sys.addaudithook(hook)
    exec(code,m.__dict__); return m
