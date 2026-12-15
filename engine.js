'use strict';
function createEngine(draws){
const STRATS=[
 {id:'bal',name:'バランス型',d:'桁ごとによく出る数字を軸に、ご無沙汰の数字も少し混ぜる。さらに合計と形（シングル・ダブル）を過去の「よくある形」に寄せて絞り込む。'},
 {id:'hot',name:'ホット狙い',d:'その桁で最近よく出ている数字に乗っかる。「流れは続く」派。'},
 {id:'cold',name:'コールド狙い',d:'その桁で長く出ていない数字ほど重くする。「そろそろ来るはず」派。'},
 {id:'pull',name:'引っ張り',d:'前回と同じ桁の同じ数字、その隣の数字を重く見る。前回の数字が別の桁に出るのも少し重視。'},
 {id:'rand',name:'完全ランダム',d:'比較用。各桁0〜9を均等に引くだけ。実はこれが本来の確率そのもの。'}];
const mulberry=a=>()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
const dsum=n=>n.split('').reduce((a,c)=>a+ +c,0);
const TYPES=[{k:'4',name:'シングル',p:24},{k:'2-1-1',name:'ダブル',p:12},{k:'2-2',name:'ダブルダブル',p:6},{k:'3-1',name:'トリプル',p:4},{k:'4x',name:'クアッド',p:1}];
function typeOf(n){const c={};for(const ch of n)c[ch]=(c[ch]||0)+1;const v=Object.values(c).sort((a,b)=>b-a).join('-');return v==='1-1-1-1'?TYPES[0]:v==='2-1-1'?TYPES[1]:v==='2-2'?TYPES[2]:v==='3-1'?TYPES[3]:TYPES[4]}
const sorted=n=>n.split('').sort().join('');

function stats(end,win){
 const from=win?Math.max(0,end-win):0,f=[0,1,2,3].map(()=>Array(10).fill(0)),gap=[0,1,2,3].map(()=>Array(10).fill(-1));
 for(let i=from;i<end;i++){const n=draws[i].n;for(let p=0;p<4;p++)f[p][n.charCodeAt(p)-48]++}
 let left=40;
 for(let i=end-1,k=0;i>=0&&left;i--,k++){const n=draws[i].n;for(let p=0;p<4;p++){const d=n.charCodeAt(p)-48;if(gap[p][d]<0){gap[p][d]=k;left--}}}
 for(let p=0;p<4;p++)for(let d=0;d<10;d++)if(gap[p][d]<0)gap[p][d]=end;
 return{f,gap,n:end-from,last:draws[end-1]};
}
function weights(s,id){
 const exp=s.n/10,L=s.last.n;
 return [0,1,2,3].map(p=>Array.from({length:10},(_,d)=>{
  const hot=(s.f[p][d]+1)/(exp+1),cold=1+Math.min(s.gap[p][d],40)/8,ld=L.charCodeAt(p)-48;
  if(id==='hot')return hot**3;
  if(id==='cold')return cold**2;
  if(id==='pull')return(d===ld?3.2:Math.abs(d-ld)===1?1.8:1)*(L.includes(String(d))?1.3:1);
  if(id==='bal')return hot**1.5*Math.sqrt(cold);
  return 1;
 }));
}

// 合計の分布は全期間のうち、予想時点までの回だけで計算する。
function sumRange(end){
 const counts=Array(37).fill(0);
 for(let i=0;i<end;i++)counts[dsum(draws[i].n)]++;
 return rangeFromCounts(counts,end);
}
function rangeFromCounts(counts,end){
 function quantile(q){
  let rank=Math.floor(end*q);
  return counts.findIndex(count=>(rank-=count)<0);
 }
 return [quantile(.15),quantile(.85)];
}
const ticketKey=(n,mode)=>mode==='bx'?sorted(n):n;
const coverage=(lines,mode)=>lines.reduce((sum,n)=>sum+(mode==='bx'?typeOf(n).p:1),0);

function generate(s,id,rng,options,range){
 const {mode,lines,pin,ban,single}=options;
 const w=weights(s,id);
 const pools=pin.map((fixed,p)=>fixed===null
  ?w[p].map((_,d)=>d).filter(d=>!ban[p].includes(d)):[fixed]);
 if(pools.some(pool=>!pool.length))return [];
 const totals=pools.map((pool,p)=>pool.reduce((sum,d)=>sum+w[p][d],0));
 function pick(pool,p){
  let r=rng()*totals[p];
  for(const d of pool)if((r-=w[p][d])<=0)return d;
  return pool[pool.length-1];
 }
 const seen=new Set(),result=[];
 function accept(n,preferBalance){
  const key=ticketKey(n,mode);
  if(seen.has(key))return false;
  const distinct=new Set(n).size;
  if(mode==='bx'&&(distinct===1||(single&&distinct!==4)))return false;
  if(preferBalance&&id==='bal'&&(distinct<3||dsum(n)<range[0]||dsum(n)>range[1]))return false;
  seen.add(key);
  result.push(n);
  return true;
 }
 for(let attempts=0;attempts<300&&result.length<lines;attempts++){
  accept(pools.map(pick).join(''),true);
 }
 // 固定・除外で候補が少ない場合も全候補を確認。緩めるのはバランス型の好みだけ。
 if(result.length<lines){
  const remaining=[];
  for(const a of pools[0])for(const b of pools[1])for(const c of pools[2])for(const d of pools[3]){
   const n=''+a+b+c+d;
   if(!accept(n,true))remaining.push(n);
   if(result.length===lines)return result;
  }
  for(const n of remaining){
   accept(n,false);
   if(result.length===lines)break;
  }
 }
 return result;
}
function predict(end,options,seed,range=sumRange(end)){
 return predictWithHistory(stats(end,options.win),options,seed,range);
}
function predictWithHistory(history,options,seed,range){
 const settings={...options,pin:Array(4).fill(null),ban:[[],[],[],[]]};
 return Object.fromEntries(STRATS.map(({id})=>[id,
  generate(history,id,mulberry(seed),settings,range).map(n=>ticketKey(n,options.mode))]));
}
function scoreboard(){
 return STRATS.map(s=>({s,hits:0,total:0,miss:0,longest:0,cost:0,paid:0,priced:0}));
}
function score(rows,tickets,draw,mode,prizes){
 const prize=prizes[draw.r];
 const verified=prize?.n===draw.n&&prize.d===draw.d;
 // 4桁同一の回はボックス当せんがない。収支対象期間内なら購入費だけを算入。
 const quad=mode==='bx'&&new Set(draw.n).size===1;
 const amount=verified?prize[mode]:null;
 for(const row of rows){
  const lines=tickets[row.s.id];
  const hit=lines.includes(ticketKey(draw.n,mode));
  row.total+=coverage(lines,mode);
  row.hits+=Number(hit);
  row.miss=hit?0:row.miss+1;
  row.longest=Math.max(row.longest,row.miss);
  if((Number.isSafeInteger(amount)&&amount>0)||(verified&&quad)){
   row.priced++;
   row.cost+=lines.length*200;
   if(hit)row.paid+=amount;
  }
 }
}
function rollingCheck(windowSize=100){
 const ids=STRATS.map(s=>s.id).filter(id=>id!=='rand');
 const counts=ids.map(()=>0),history=[];
 const selected=scoreboard()[0],random=scoreboard().find(r=>r.s.id==='rand');
 selected.s={id:'selected',name:'直近首位'};
 const result={selected,random,n:0,ties:0,choices:Object.fromEntries(ids.map(id=>[id,0]))};
 function observe(tickets,draw,mode,prizes,seed){
  // 今回の当せん番号を読む前に、過去の的中回数だけで方式を決める。
  if(history.length===windowSize){
   const best=Math.max(...counts);
   const leaders=ids.filter((id,i)=>counts[i]===best);
   const id=leaders[Math.floor(mulberry(seed^0x4173a295)()*leaders.length)];
   result.n++;
   result.ties+=Number(leaders.length>1);
   result.choices[id]++;
   score([selected,random],{selected:tickets[id],rand:tickets.rand},draw,mode,prizes);
   history.shift().forEach((hit,i)=>counts[i]-=hit);
  }
  const target=ticketKey(draw.n,mode);
  const hits=ids.map(id=>Number(tickets[id].includes(target)));
  history.push(hits);
  hits.forEach((hit,i)=>counts[i]+=hit);
 }
 return {observe,result};
}
// 初回は従来の結果を維持し、試行番号ごとに乱数の開始値をずらす。
function scoreTrials(trials,t,options,range,prizes,checks,scoring=true){
 const history=stats(t,options.win),draw=draws[t];
 trials.forEach((rows,i)=>{
  const seed=20261205+draw.r+Math.imul(i,0x9e3779b9);
  const tickets=predictWithHistory(history,options,seed,range);
  if(checks)checks[i].observe(tickets,draw,options.mode,prizes,seed);
  if(scoring)score(rows,tickets,draw,options.mode,prizes);
 });
}
function summarize(trials){
 const leaders=trials.map(rows=>{
  const best=Math.max(...rows.map(r=>r.hits));
  return rows.filter(r=>r.hits===best);
 });
 return trials[0].map(({s},i)=>{
  const rows=trials.map(run=>run[i]);
  const hits=rows.map(r=>r.hits);
  const cost=rows.reduce((sum,r)=>sum+r.cost,0);
  const paid=rows.reduce((sum,r)=>sum+r.paid,0);
  const first=leaders.filter(group=>group.some(r=>r.s.id===s.id));
  const solo=first.filter(group=>group.length===1).length;
  return {s,solo,ties:first.length-solo,low:Math.min(...hits),high:Math.max(...hits),
   mean:hits.reduce((a,b)=>a+b,0)/hits.length,roi:cost?paid/cost*100:null};
 });
}
// 固定口数のストレート・シングル限定ボックス用。毎回の的中確率が同一の場合に限る。
function hitDistribution(n,covered){
 if(!Number.isInteger(n)||n<1||!Number.isInteger(covered)||covered<1||covered>120)
  throw new RangeError('抽せん回数または対象通り数が範囲外です');
 const p=covered/10000;
 const mass=new Float64Array(n+1);
 mass[0]=Math.exp(n*Math.log1p(-p));
 for(let k=1;k<=n;k++)mass[k]=mass[k-1]*((n-k+1)/k)*(p/(1-p));
 let cumulative=0,low,high;
 for(let k=0;k<=n;k++){
  cumulative+=mass[k];
  if(low===undefined&&cumulative>=.025)low=k;
  if(cumulative>=.975){high=k;break}
 }
 // 微小な上側確率でも桁落ちしないよう、大きい的中回数から足す。
 const upper=new Float64Array(n+2);
 for(let k=n;k>=1;k--)upper[k]=Math.min(1,upper[k+1]+mass[k]);
 upper[0]=1;
 return {mean:n*p,low,high,zero:mass[0],upper};
}
// 方式間で予想が重なり得るため、独立性を仮定せず和の上界を使う。
function leaderBounds(upper,hits){
 const best=Math.max(...hits);
 const single=upper[best];
 const bound=k=>Math.min(1,hits.length*upper[k]);
 let threshold=null;
 for(let k=1;k<upper.length-1;k++){
  if(bound(k)<=.05){threshold=k;break}
 }
 return {best,single,maximum:bound(best),threshold};
}
return {rollingCheck,leaderBounds,hitDistribution,scoreTrials,summarize,STRATS,dsum,TYPES,typeOf,sorted,stats,sumRange,rangeFromCounts,generate,coverage,predict,scoreboard,score,mulberry};
}
if(typeof module!=="undefined")module.exports=createEngine;
