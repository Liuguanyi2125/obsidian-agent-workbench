// Read-only audit of all portable shards plus optional real-resource binding.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(process.argv[2]),source=process.argv[3];
const core=require('./portable-core.js');
const manifestSource=fs.readFileSync(path.join(root,'data/manifest.js'),'utf8');
const manifest=JSON.parse(manifestSource.replace(/^\s*window\.PPT_INDEX_MANIFEST\s*=\s*/,'').replace(/;\s*$/,''));
const result={status:'PASS',counts:{},unknown_deck_refs:0,missing_previews:0,unsafe_paths:0,personal_path_hits:0,tests:[]};
const all={decks:[],pages:[],elements:[]};
for(const kind of Object.keys(all)){
  for(const file of manifest.files[kind]){
    assert.ok(core.safeRelative(file));
    const text=fs.readFileSync(path.join(root,file),'utf8');
    assert.ok(!/\/Users\/fangyuan|\/var\/folders\//.test(text),'personal path in '+file);
    const match=text.match(/^\s*window\.PPT_INDEX_ADD\("(decks|pages|elements)",([\s\S]*)\);\s*$/);
    assert.ok(match,'invalid shard '+file);assert.equal(match[1],kind);
    const rows=JSON.parse(match[2]);for(const row of rows)all[kind].push(row);
  }
  assert.equal(all[kind].length,manifest.counts[kind==='pages'?'slides':kind]);
  assert.equal(new Set(all[kind].map(r=>kind==='decks'?r.id:r[0])).size,all[kind].length);
  result.counts[kind]=all[kind].length;
}
const ids=new Set(all.decks.map(d=>d.id)),decksById=new Map(all.decks.map(d=>[d.id,d])),previews=new Set();
for(const d of all.decks){assert.ok(core.safeRelative(d.path));assert.ok(core.safeRelative(d.preview));previews.add(d.preview);assert.ok(fs.existsSync(path.join(root,d.preview)));}
for(const p of all.pages){assert.equal(p.length,8);assert.ok(ids.has(p[1]));assert.ok(Number.isInteger(p[2])&&p[2]>0);if(p[7]){previews.add(p[7]);assert.ok(fs.existsSync(path.join(root,p[7])));}}
for(const e of all.elements){assert.equal(e.length,13);assert.ok(ids.has(e[1]));assert.ok(Number.isInteger(e[2])&&e[2]>0);}
result.counts.referenced_previews=previews.size;
assert.equal(previews.size,manifest.counts.previews);
result.tests.push('Full record counts and unique IDs','All source references and page ordinals','Every existing preview is present','No fixed personal paths in browser shards');
result.search_probes={};
for(const query of ['循环 箭头','目标 结果 图标','时间轴']){
  const hits=all.elements.filter(r=>core.matchesQuery([decksById.get(r[1]).path,...r.slice(4)].join(' '),query));
  result.search_probes[query]={count:hits.length,sample_ids:hits.slice(0,3).map(r=>r[0])};
  assert.ok(hits.length>0,'expected full-index Chinese query to work: '+query);
}
if(source){
  const files=[];
  function walk(dir){for(const ent of fs.readdirSync(dir,{withFileTypes:true})){const p=path.join(dir,ent.name);if(ent.isDirectory())walk(p);else if(ent.isFile()&&/\.(pptx?|potx?|ppsx?|pptm)$/i.test(ent.name)){files.push({webkitRelativePath:'好友目录/另一层/ppt/ppt/'+path.relative(source,p).replace(/\\/g,'/'),name:ent.name,size:fs.statSync(p).size});}}}
  walk(source);
  const b=core.bindFiles(all.decks,files);
  result.resource_binding={considered:b.considered,matched:b.matches.size,missing:b.missing.length,ambiguous:b.ambiguous.length,changed:b.changed.length,missing_ids:b.missing.slice(0,10)};
  assert.equal(b.matches.size,all.decks.length,'indexed files must match even through multiple extra parent directories');
  result.tests.push('All real resources match after simulated outer-folder relocation');
}
console.log(JSON.stringify(result,null,2));
