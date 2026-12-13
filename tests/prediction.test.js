const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

// ページで使う関数を、DOMや保存済み設定から独立して実行する。
const html = fs.readFileSync(require.resolve('../index.html'), 'utf8');
const source = html.slice(html.indexOf('const mulberry='), html.indexOf('function renderTop()'));
const draws = require('../data/draws.json');
const {generate, stats, sumRange, coverage, mulberry, sorted} =
  vm.runInNewContext(source + '\n({generate,stats,sumRange,coverage,mulberry,sorted})', {draws});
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
