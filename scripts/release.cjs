'use strict';
const fs=require('node:fs'), path=require('node:path'), cp=require('node:child_process');
const {createHash}=require('node:crypto'), plan=require('./plan.cjs');
const root=path.resolve(__dirname,'..'), join=path.join;
function run(cmd,args,cwd,env=process.env) {
  const r=cp.spawnSync(cmd,args,{cwd,env,stdio:'inherit',shell:false});
  if(r.error) throw r.error;
  if(r.status!==0) throw Error(cmd+' failed ('+r.status+')');
}
function must(file) {
  const s=fs.lstatSync(file);
  if(!s.isFile() || s.size===0) throw Error('Missing or invalid file: '+file);
}
function findPython() {
  if(process.env.TA_PYTHON) return process.env.TA_PYTHON;
  const win=process.platform==='win32';
  const local=join(root,'.venv',win?'Scripts/python.exe':'bin/python');
  if(fs.existsSync(local)) return local;
  const names=win?['python','python3','py']:['python3'];
  for(const name of names) {
    const proc=cp.spawnSync(name,['-c','import sys; print(sys.executable)'],{encoding:'utf8',shell:false});
    if(proc.status===0 && fs.existsSync(proc.stdout.trim())) return proc.stdout.trim();
  }
  // Some tool bundles ship Node and Python side by side without a Python PATH entry.
  const bundled=path.resolve(path.dirname(process.execPath),'../../python/python.exe');
  if(win && fs.existsSync(bundled)) return bundled;
  throw Error('Python 3.11+ not found. Set TA_PYTHON to the interpreter path.');
}
function main() {
  const p=plan(process.argv.slice(2));
  const dest=join(root,'releases',p.smoke?'probe':'production',p.version,p.target);
  console.log(JSON.stringify({...p,dest},null,2));
  if(p.plan) return;
  if(fs.existsSync(dest)) throw Error('Release already exists: '+dest);
  const py=findPython();
  const windows=p.targets.includes('windows');
  if(windows && process.platform!=='win32') throw Error('Build windows/all on Windows x64');
  run(py,['-c','import sys; assert sys.version_info >= (3,11)'],root);
  if(windows) {
    run(py,['-c','import platform, struct, PyInstaller; assert struct.calcsize("P")==8 and platform.machine().lower() in ("amd64","x86_64")'],root);
    run(py,['-c','import sys,shutil; sys.exit(0 if shutil.which(sys.argv[1]) else "Set TA_ISCC to ISCC.exe")',process.env.TA_ISCC || 'ISCC.exe'],root);
  }
  const parent=path.dirname(dest);
  fs.mkdirSync(parent,{recursive:true});
  const work=fs.mkdtempSync(join(parent,'.build-'));
  const stage=join(work,'stage'), out=join(work,'artifacts');
  fs.mkdirSync(stage); fs.mkdirSync(out);
  try {
    if(p.smoke) {
      fs.copyFileSync(join(__dirname,'probe.py'),join(stage,'start.py'));
    } else {
      const ui=join(root,'frontend');
      for(const file of ['frontend/package-lock.json','frontend/package.json','backend/manage.py',
        'backend/config/wsgi.py','backend/requirements-server.txt','backend/start.py']) {
        if(file.endsWith('requirements-server.txt')&&!p.targets.includes('server')) continue;
        must(join(root,file));
      }
      const npm=args=>process.platform==='win32'
        ?run('cmd.exe',['/d','/c','npm',...args],ui):run('npm',args,ui);
      npm(['ci']); npm(['run','build']);
      must(join(ui,'dist','index.html'));
      run(py,[join(__dirname,'stage.py'),root,stage,p.targets.includes('server')?'yes':'no'],root);
    }
    fs.writeFileSync(join(stage,'VERSION'),p.version+'\n');
    const ctx={p,root,work,stage,out,py,run,must};
    const results=[];
    for(const [i,t] of p.targets.entries()) {
      const name=p.outputs[i];
      const driver=t==='server'?require('./server.cjs'):require('./windows.cjs');
      driver({...ctx,name});
      const file=join(out,name); must(file);
      const sha256=createHash('sha256').update(fs.readFileSync(file)).digest('hex');
      results.push({target:t,name,sha256,bytes:fs.statSync(file).size});
    }
    fs.writeFileSync(join(out,'manifest.json'),JSON.stringify({version:p.version,smoke:p.smoke,results},null,2));
    fs.renameSync(out,dest);
    console.log('Published '+dest);
  } finally {
    if(path.dirname(work)===parent && path.basename(work).startsWith('.build-'))
      fs.rmSync(work,{recursive:true,force:true});
  }
}
try{main()}catch(e){console.error(e.message);process.exitCode=1}
