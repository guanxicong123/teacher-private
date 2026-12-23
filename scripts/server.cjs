'use strict';
const {join}=require('node:path'),fs=require('node:fs');
module.exports=({stage,out,py,run,name,p})=>{
  const file=join(out,name);
  const contents=fs.readdirSync(stage).sort();
  if(!p.smoke && !contents.includes('requirements-server.txt')) throw Error('No server requirements');
  if(p.smoke) run(py,['start.py','--check'],stage);
  run(py,['-m','zipfile','-c',file,...contents],stage);
  run(py,['-c','import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); assert z.testzip() is None and {"start.py","VERSION"} <= set(z.namelist())',file],stage);
};
