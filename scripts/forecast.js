'use strict';
const fs=require('node:fs');
const createEngine=require('../engine');
const settings={mode:'bx',single:true,win:300,lines:5};

// 日本時間の平日。休業日にずれがあっても、答え合わせでは実際の抽せん日を照合する。
function nextDate(d){
 const date=new Date(Date.UTC(+d.slice(0,4),+d.slice(4,6)-1,+d.slice(6)));
 do{
  date.setUTCDate(date.getUTCDate()+1);
  d=date.toISOString().slice(0,10).replaceAll('-','');
 }while(date.getUTCDay()%6===0||['1231','0101','0102','0103'].includes(d.slice(4)));
 return d;
}
function record(draws,log,now){
 const last=draws.at(-1),r=last.r+1,d=nextDate(last.d);
 const stamp=new Date(+now+9*3600000).toISOString().replace(/[-:T]/g,'').slice(0,12);
 if(stamp>=d+'1800'||stamp<last.d+'1900'||log.some(x=>x.r===r))return false;
 const tickets=createEngine(draws).predict(draws.length,settings,0x71ac0000+r);
 log.push({r,d,created:now.toISOString(),tickets});
 return true;
}
if(require.main===module){
 const path=require.resolve('../data/forecasts.json');
 const log=require(path);
 if(record(require('../data/draws.json'),log,new Date())){
  fs.writeFileSync(path,'[\n'+log.map(x=>JSON.stringify(x)).join(',\n')+'\n]\n');
  console.log('第'+log.at(-1).r+'回の予想を保存');
 }
}
module.exports={record,nextDate};
