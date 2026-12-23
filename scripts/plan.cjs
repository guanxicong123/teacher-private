'use strict';
module.exports = function plan([target, version, ...flags]) {
  if (!['server','windows','all'].includes(target)) throw Error('Expected server | windows | all');
  if (!/^(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})$/.test(version||'')
      || version.split('.').some(n=>Number(n)>65535)) throw Error('Expected X.Y.Z with components 0..65535');
  if (flags.some(x=>!['--plan','--smoke'].includes(x)) || new Set(flags).size!==flags.length)
    throw Error('Invalid switches');
  const smoke=flags.includes('--smoke'), app=smoke?'TeacherAssistantProbe':'TeacherAssistant';
  const targets=target==='all'?['server','windows']:[target];
  return {target,version,app,smoke,plan:flags.includes('--plan'),targets,
    outputs:targets.map(t=>t==='server'?app+'-Server-'+version+'.zip':app+'-Setup-'+version+'-x64.exe')};
};
