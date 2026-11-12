const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const corePath = path.join(__dirname, 'portable-core.js');
const core = fs.existsSync(corePath) ? require(corePath) : {};

// Breaks caught: fixed ../ links, wrong-directory acceptance, silent duplicate
// resolution, traversal, lost Unicode, OR instead of AND query matching.
test('resolves the same resource independently of extra extraction folders', () => {
  assert.equal(typeof core.bindFiles, 'function', 'portable folder resolver is missing');
  const decks = [{id:'d1',path:'版式库-木友圈/表格排版.pptx',bytes:42}];
  for (const prefix of ['朋友的文件/', '朋友的文件/ppt/ppt/', 'D盘资源/新建文件夹/']) {
    const file = {webkitRelativePath:prefix+decks[0].path,name:'表格排版.pptx',size:42};
    const result = core.bindFiles(decks, [file]);
    assert.equal(result.matches.get('d1'), file);
    assert.deepEqual(result.missing, []);
  }
});
test('does not bind a same-named PPT from the wrong subdirectory', () => {
  assert.equal(typeof core.bindFiles, 'function');
  const r = core.bindFiles([{id:'d1',path:'正确目录/案例.pptx'}], [
    {webkitRelativePath:'ppt/其他目录/案例.pptx',name:'案例.pptx',size:42}
  ]);
  assert.equal(r.matches.size, 0);
  assert.deepEqual(r.missing, ['d1']);
});
test('identifies conflicting copies rather than choosing silently', () => {
  assert.equal(typeof core.bindFiles, 'function');
  const r = core.bindFiles([{id:'d1',path:'库/案例.pptx'}], [
    {webkitRelativePath:'外层/A/库/案例.pptx',name:'案例.pptx'},
    {webkitRelativePath:'外层/B/库/案例.pptx',name:'案例.pptx'}
  ]);
  assert.equal(r.matches.size, 0);
  assert.deepEqual(r.ambiguous, ['d1']);
});
test('matches Mac decomposed Unicode filenames and Windows separators', () => {
  assert.equal(typeof core.bindFiles, 'function');
  const f = {webkitRelativePath:'ppt\\Cafe\u0301\\案例.pptx',name:'案例.pptx',size:42};
  const r = core.bindFiles([{id:'d1',path:'Café/案例.pptx',bytes:42}], [f]);
  assert.equal(r.matches.get('d1'),f);
});
test('rejects traversal and absolute source paths', () => {
  assert.equal(typeof core.safeRelative, 'function');
  for (const p of ['../a.pptx','a/../../b.pptx','/Users/person/a.pptx','C:\\a.pptx','https://a/x.pptx','a\0b']) {
    assert.equal(core.safeRelative(p),null,p);
  }
  assert.equal(core.safeRelative('【素材】/A & B #1.pptx'), '【素材】/A & B #1.pptx');
});
test('creates percent-encoded native locations for Windows, Mac and UNC roots', () => {
  assert.equal(typeof core.fileUrl, 'function');
  assert.equal(core.fileUrl('D:\\PPT 资源', '库/A #1.pptx'), 'file:///D:/PPT%20%E8%B5%84%E6%BA%90/%E5%BA%93/A%20%231.pptx');
  assert.equal(core.fileUrl('/Users/friend/PPT 资源','库/A.pptx'), 'file:///Users/friend/PPT%20%E8%B5%84%E6%BA%90/%E5%BA%93/A.pptx');
  assert.equal(core.fileUrl('\\\\server\\share','库/A.pptx'), 'file://server/share/%E5%BA%93/A.pptx');
  assert.equal(core.fileUrl('javascript:alert(1)','库/A.pptx'), null);
  assert.equal(core.fileUrl('/tmp','../secret'),null);
});
test('search matches all words with fullwidth/case normalization', () => {
  assert.equal(typeof core.matchesQuery, 'function');
  assert.equal(core.matchesQuery('３ 步 流程 Ppt', '3 ppt'),true);
  assert.equal(core.matchesQuery('循环 箭头 流程','循环 图标'),false);
  assert.equal(core.matchesQuery('任意内容',''),true);
});
test('resets stale bindings when given an empty or wrong folder', () => {
  assert.equal(typeof core.bindFiles, 'function');
  const d = [{id:'d1',path:'库/a.pptx'}];
  assert.equal(core.bindFiles(d,[]).matches.size,0);
  assert.deepEqual(core.bindFiles(d,[]).missing,['d1']);
});
