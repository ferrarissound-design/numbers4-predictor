const test = require('node:test');
const assert = require('node:assert/strict');
const draws = require('../data/draws.json');
const {generate, stats, sumRange, coverage, mulberry, sorted, predict, scoreboard, score} =
  require('../engine')(draws);
const options = {mode:'bx', single:true, lines:5, pin:Array(4).fill(null), ban:[[],[],[],[]]};
function sample(opts={}, id='bal', rng=mulberry(17)) {
  return generate(stats(300,300), id, rng, {...options,...opts}, sumRange(300));
}

test('シングル限定の5口は全方式で120通り', ()=>{
  for(const id of ['bal','hot','cold','pull','rand']){
    const lines=sample({},id);
    assert.equal(new Set(lines.map(sorted)).size,5);
    assert.equal(coverage(lines,'bx'),120);
  }
});

test('制約が厳しい場合も除外を守り、並べ替えの重複を省く', ()=>{
  const ban=[[],[],[0,1,4,5,6,7,8,9],[0,1,4,5,6,7,8,9]];
  const lines=sample({pin:[0,1,null,null],ban},'rand',()=>0);
  assert.equal(lines.join(),'0123');
  const straight=sample({mode:'st',pin:[0,1,null,null],ban},'rand',()=>0);
  assert.equal(straight.join(),'0122,0123,0132,0133');
  assert.equal(coverage(straight,'st'),4);
});

test('ボックスでゾロ目を除き、限定解除時はダブルを許可', ()=>{
  assert.equal(sample({single:false,pin:[1,1,1,1]}).length,0);
  assert.equal(sample({pin:[0,0,1,2]}).length,0);
  assert.equal(coverage(sample({single:false,pin:[0,0,1,2]}),'bx'),12);
  assert.equal(sample({ban:[Array.from({length:10},(_,i)=>i),[],[],[]]}).length,0);
});

test('検証対象回以降を変更しても予想と合計範囲は同じ', ()=>{
  const before=[sumRange(300), sample()];
  const future=draws.splice(300);
  try {
    draws.push(...future.map(()=>({n:'9999'})));
    assert.deepEqual([sumRange(300),sample()],before);
  } finally {
    draws.splice(300,Infinity,...future);
  }
});

const {record,nextDate}=require('../scripts/forecast');

test('事前記録は18時前に1回だけ作成し、過去の回を埋めない',()=>{
  const log=[], history=draws.slice(0,300);
  history[299]={r:300,d:'20261211',n:'1234'};
  assert.equal(nextDate('20261230'),'20270104');
  assert.equal(record(history,log,new Date('2026-12-14T09:00:00Z')),false);
  assert.equal(record(history,log,new Date('2026-12-14T08:30:00Z')),true);
  assert.equal(record(history,log,new Date('2026-12-14T08:31:00Z')),false);
  assert.equal(log.length,1);
  assert.equal(log[0].r,301);
  for(const lines of Object.values(log[0].tickets)){
    assert.equal(new Set(lines).size,5);
    assert.equal(coverage(lines,'bx'),120);
  }
});

test('当せん金が欠けても的中と連敗を数え、回収率には照合済みの回だけを使う',()=>{
  const rows=scoreboard();
  const tickets=Object.fromEntries(rows.map(x=>[x.s.id,['0123','4567']]));
  const draw={r:12,d:'20261201',n:'3210'};
  const prize={12:{...draw,bx:30000,st:720000}};
  score(rows,tickets,draw,'bx',prize);
  score(rows,tickets,{...draw,n:'8888'},'bx',prize);
  score(rows,tickets,draw,'st',{});
  score(rows,tickets,draw,'bx',{});
  const {hits,longest,priced,cost,paid}=rows[0];
  assert.deepEqual([hits,longest,priced,cost,paid],[2,2,1,400,30000]);
  const quad={...draw,n:'8888'};
  score(rows,tickets,quad,'bx',{12:{...quad,st:200000}});
  assert.equal(rows[0].cost,800);
  assert.equal(rows[0].paid,30000);
});

test('同じ回号なら後から履歴が増えても予想は一定',()=>{
  const opts={...options,win:100};
  const short=require('../engine')(draws.slice(0,200));
  assert.deepEqual(short.predict(200,opts,17),predict(200,opts,17));
});

test('繰り返し検証の初回は従来の単発検証と同じで、再実行可能',()=>{
  const e=require('../engine')(draws);
  const t=302,opts={...options,win:300},prizes=require('../data/prizes.json');
  const expected=e.scoreboard();
  e.score(expected,e.predict(t,opts,20261205+draws[t].r),draws[t],opts.mode,prizes);
  const run=()=>{
    const trials=Array.from({length:20},e.scoreboard);
    e.scoreTrials(trials,t,opts,e.sumRange(t),prizes);
    return trials;
  };
  const trials=run();
  assert.deepEqual(trials[0],expected);
  assert.deepEqual(trials,run());
});

test('単独首位・同率首位・全方式の外れを区別し、未集計は0%にしない',()=>{
  const e=require('../engine')(draws);
  const trials=Array.from({length:3},e.scoreboard);
  trials[0][0].hits=3;
  trials[1][0].hits=trials[1][1].hits=1;
  for(const trial of trials)trial[0].cost=1000;
  trials[1][0].paid=1500;
  const [a,b]=e.summarize(trials);
  assert.deepEqual([a.solo,a.ties,a.mean,a.low,a.high,a.roi],[1,2,4/3,0,3,50]);
  assert.deepEqual([b.solo,b.ties,b.roi],[0,2,null]);
});

test('シングル限定5口の1000回検証で上側確率と中央範囲を再現する',()=>{
  const {hitDistribution}=require('../engine')([]);
  const {mean,low,high,upper,zero}=hitDistribution(1000,120);
  assert.deepEqual([mean,low,high],[12,6,19]);
  assert.ok(Math.abs(upper[19]-.036495816080202435)<1e-12);
  assert.ok(Math.abs(zero-.988**1000)<1e-12);
  assert.equal(upper[0],1);
});

test('ストレート1口と短い事前記録でもゼロ的中と上側確率を区別する',()=>{
  const {hitDistribution}=require('../engine')([]);
  const d=hitDistribution(1,1);
  assert.deepEqual([d.low,d.high,d.zero],[0,0,.9999]);
  assert.ok(Math.abs(d.upper[1]-.0001)<1e-14);
  const all=hitDistribution(7133,120);
  assert.ok(all.upper.every((v,k)=>v>=0&&(!k||v<=all.upper[k-1])));
  assert.ok(all.upper[all.low]-all.upper[all.high+1]>=.95);
  assert.throws(()=>hitDistribution(0,1),RangeError);
});

test('5方式の首位に対する上限を丸め前の確率で計算する',()=>{
  const {leaderBounds,hitDistribution}=require('../engine')([]);
  const {upper}=hitDistribution(1000,120);
  const result=leaderBounds(upper,[12,14,19,12,6]);
  assert.equal(result.best,19);
  assert.ok(Math.abs(result.maximum-.182479080401012)<1e-12);
  assert.equal(result.threshold,22);
  assert.ok(upper[21]*5>.05&&upper[22]*5<=.05);
});

test('同率でも全方式を数え、全滅と短期記録でも100%を超えない',()=>{
  const {leaderBounds,hitDistribution}=require('../engine')([]);
  const {upper}=hitDistribution(1,120);
  assert.deepEqual(leaderBounds(upper,[0,0,0,0,0]),{best:0,single:1,maximum:1,threshold:null});
  assert.ok(Math.abs(leaderBounds(upper,[1,1,0,0,0]).maximum-.06)<1e-12);
  assert.equal(leaderBounds(upper,[1]).threshold,1);
});

test('直近首位は今回の結果を見る前に選び、古い的中を集計から外す',()=>{
  const check=require('../engine')([]).rollingCheck(2);
  const tickets={bal:['1111'],hot:['2222'],cold:['3333'],pull:['4444'],rand:['2222']};
  const observe=n=>check.observe(tickets,{n},'st',{},1);
  observe('1111');
  observe('1111');
  assert.equal(check.result.n,0);
  observe('2222');
  assert.equal(check.result.choices.bal,1);
  assert.equal(check.result.selected.hits,0);
  assert.equal(check.result.random.hits,1);
  observe('2222');
  assert.equal(check.result.ties,1);
  const before=check.result.choices.hot;
  observe('3333');
  assert.equal(check.result.choices.hot,before+1);
  assert.equal(check.result.n,3);
});

test('直近100回の準備期間を本集計に混ぜず、ランダムは元の検証と同一にする',()=>{
  const e=require('../engine')(draws);
  const trials=[e.scoreboard()],checks=[e.rollingCheck()];
  for(let t=1;t<=105;t++){
    e.scoreTrials(trials,t,{...options,win:100},e.sumRange(t),{},checks,t>100);
  }
  const {n,choices,random,selected}=checks[0].result;
  assert.equal(n,5);
  assert.equal(Object.values(choices).reduce((a,b)=>a+b,0),5);
  assert.equal(selected.total,600);
  assert.deepEqual(random,trials[0].find(r=>r.s.id==='rand'));
});

test('ボックスの並べ替えを照合し、選んだ方式の払戻だけを加算',()=>{
  const check=require('../engine')([]).rollingCheck(1);
  const tickets={bal:['0123'],hot:['1234'],cold:['2345'],pull:['3456'],rand:['4567']};
  const draw={n:'3210',r:10,d:'20260112'};
  for(let i=0;i<2;i++)check.observe(tickets,draw,'bx',{10:{...draw,bx:24500}},12);
  assert.equal(check.result.selected.paid,24500);
  assert.equal(check.result.random.paid,0);
  assert.equal(check.result.selected.cost,200);
  assert.equal(check.result.random.cost,200);
});
