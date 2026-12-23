'use strict';
const {join}=require('node:path'),fs=require('node:fs');
module.exports=({stage,work,root,out,py,run,name,p,must})=>{
  const args=['-m','PyInstaller','--clean','--onedir','--noconfirm','--name',p.app,
    '--distpath',join(work,'dist'),'--workpath',join(work,'pyi'),'--specpath',work,
    '--paths',stage,'--add-data',join(stage,'VERSION')+':.'];
  if(!p.smoke) {
    args.push('--windowed','--collect-all','django','--collect-all','config','--collect-all','apps');
    for(const dir of ['web','templates']) args.push('--add-data',join(stage,dir)+':'+dir);
    const hooks=join(root,'deploy','windows','pyinstaller.args.json');
    if(fs.existsSync(hooks)) {
      const extra=JSON.parse(fs.readFileSync(hooks,'utf8'));
      if(!Array.isArray(extra)||extra.some(x=>typeof x!=='string')) throw Error('Bad PyInstaller args');
      args.push(...extra);
    }
  }
  run(py,[...args,join(stage,'start.py')],stage);
  const bundle=join(work,'dist',p.app);
  const exe=join(bundle,p.app+'.exe');
  must(exe);
  run(exe,['--check'],bundle,{...process.env,TA_DATA_DIR:join(work,'verify-data')});
  run(process.env.TA_ISCC || 'ISCC.exe',['/Qp','/DProduct='+p.app,'/DReleaseVersion='+p.version,
    '/DBundle='+bundle,'/O'+out,'/F'+name.slice(0,-4),join(root,'deploy','windows','installer.iss')],work);
  const fd=fs.openSync(join(out,name),'r'), header=Buffer.alloc(2);
  try {fs.readSync(fd,header,0,2,0)} finally {fs.closeSync(fd)}
  if(header.toString()!=='MZ') throw Error('Installer header missing');
};
