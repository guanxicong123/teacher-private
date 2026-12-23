'use strict';
const assert=require('node:assert/strict');
const plan=require('./plan.cjs');
for(const target of ['server','windows','all']){
  for(const smoke of [false,true]){
    const p=plan([target,'1.2.3','--plan',...(smoke?['--smoke']:[])]);
    assert.equal(p.plan,true);
    assert.equal(p.smoke,smoke);
    assert.equal(p.targets.length,target==='all'?2:1);
    assert.equal(p.outputs.length,p.targets.length);
    for(const [i,t] of p.targets.entries()){
      assert.equal(p.outputs[i].includes('Probe'),smoke);
      assert.equal(p.outputs[i].endsWith(t==='server'?'.zip':'.exe'),true);
    }
  }
}
for(const args of [['linux','1.2.3'],['server','../2'],['all','1.2.3','--other'],
  ['windows','1.0.65536'],['server','01.2.3'],['windows','1.2.3','--plan','--plan']]){
  assert.throws(()=>plan(args));
}
console.log('12 release plan cases passed');
