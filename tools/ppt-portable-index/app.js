(function() {
  'use strict';
  const $ = id => document.getElementById(id), core=window.PPTCore, manifest=window.PPT_INDEX_MANIFEST;
  if (!core || !manifest) {
    $('error').hidden=false;
    $('error').textContent='索引文件不完整：请先完整解压 ZIP，再打开“打开查询工具.html”。不要只复制 HTML，也不要在压缩软件里直接打开。';
    $('folderStatus').textContent='缺少同级 portable-core.js 或 data/manifest.js。';
    return;
  }
  const state={mode:'decks',data:{decks:[],pages:[],elements:[]},loaded:{},promises:{},decks:new Map(),binding:null,absoluteRoot:'',page:0,filtered:[],loading:false};
  const pageSize=40,haystacks={decks:new Map(),pages:new Map(),elements:new Map()};
  const kindLabels={group:'组合元素',picture:'图片',shape:'形状',chart:'原生图表',table:'表格',connector:'连接线',diagram:'SmartArt / 图示',timing:'动画序列',unknown:'其他对象'};
  let renderTimer,toastTimer;
  window.PPT_INDEX_ADD=(kind,rows)=>{if (!state.data[kind] || !Array.isArray(rows)) throw new Error('数据分片格式错误');for(const row of rows)state.data[kind].push(row);};
  function fail(message){$('error').hidden=false;$('error').textContent=message;}
  function notify(message){$('toast').textContent=message;$('toast').classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('visible'),3200);}
  function fmt(n){return Number(n||0).toLocaleString('zh-CN');}
  function loadScript(src){return new Promise((resolve,reject)=>{if (!core.safeRelative(src))return reject(new Error('不安全的数据路径'));const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=()=>reject(new Error('缺少数据分片：'+src));document.head.append(s);});}
  function load(kind){
    if(state.loaded[kind])return Promise.resolve();
    if(state.promises[kind])return state.promises[kind];
    state.promises[kind]=(async()=>{
      const files=manifest.files[kind]||[];
      if(!files.length)throw new Error('清单中没有 '+kind+' 数据。');
      for(let i=0;i<files.length;i++){
        if(state.mode===kind)$('resultStatus').textContent='正在载入本地'+({decks:'模板',pages:'页级',elements:'元素'}[kind])+'索引 '+(i+1)+' / '+files.length+'…';
        await loadScript(files[i]);
        await new Promise(resolve=>requestAnimationFrame(resolve));
      }
      const expected=manifest.counts[kind==='pages'?'slides':kind];
      if(expected!==undefined && state.data[kind].length!==Number(expected))throw new Error(kind+' 数量不符：'+state.data[kind].length+' / '+expected);
      if(kind==='decks')for(const deck of state.data.decks)state.decks.set(deck.id,deck);
      state.loaded[kind]=true;
    })();
    return state.promises[kind];
  }
  function fillSelect(id,values,all){const select=$(id),old=select.value;select.replaceChildren();const add=(value,label)=>{const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o);};add('',all);for(const [value,label]of values)add(value,label);select.value=old;if(select.selectedIndex<0)select.value='';}
  function filters(){
    const decks=state.data.decks;
    fillSelect('collection',[...new Set(decks.map(d=>d.collection).filter(Boolean))].sort().map(v=>[v,v]),'全部资源集合');
    fillSelect('aspect',[...new Set(decks.map(d=>d.aspect).filter(Boolean))].sort().map(v=>[v,v]),'全部比例');
    let types;
    if(state.mode==='decks')types=new Map(decks.map(d=>[d.type,d.typeLabel||d.type]));
    else if(state.mode==='pages')types=new Map(state.data.pages.map(r=>[r[4],r[4]]));
    else types=new Map(state.data.elements.map(r=>[r[4],kindLabels[r[4]]||r[4]]));
    fillSelect('kind',[...types].filter(([k])=>k).sort((a,b)=>String(a[1]).localeCompare(String(b[1]),'zh-CN')),'全部类型');
    document.querySelectorAll('.element-option').forEach(el=>el.hidden=state.mode!=='elements');
    $('modeHelp').textContent=({decks:'按文件名、分类与标签查找模板；默认隐藏字节相同的重复副本。',pages:'搜索全部页面的已提取文本，结果给出源文件和页码。仅有实际精确页图片的结果会标“精确页预览”。',elements:'全量元素检索，没有 20,000 条截断。支持按类型、动画关联和静态导入状态筛选；搜索词用空格分隔时必须全部命中。'}[state.mode]);
  }
  function getDeck(row,mode){return mode==='decks'?row:state.decks.get(row[1]);}
  function getHaystack(row,mode){
    const cache=haystacks[mode],id=mode==='decks'?row.id:row[0];
    if(cache.has(id))return cache.get(id);
    const d=getDeck(row,mode)||{};
    const parts=[d.name,d.path,d.collection,d.typeLabel,d.aspect];
    if(mode==='decks')parts.push(...(d.tags||[]));
    if(mode!=='decks')parts.push(...row.slice(2));
    const text=core.normalize(parts.join(' '));cache.set(id,text);return text;
  }
  function applyFilters(){
    const mode=state.mode;if(!state.loaded[mode])return;
    const started=performance.now(),terms=core.normalize($('query').value).split(' ').filter(Boolean),c=$('collection').value,k=$('kind').value,a=$('aspect').value;
    const duplicates=$('showDuplicates').checked,matched=$('matchedOnly').checked,top=$('topOnly').checked,animated=$('animatedOnly').checked,importable=$('importableOnly').checked;
    state.filtered=state.data[mode].filter(row=>{
      const d=getDeck(row,mode);if(!d)return false;
      if(!duplicates && d.duplicate)return false;
      if(c && d.collection!==c)return false;
      if(a && d.aspect!==a)return false;
      if(k && (mode==='decks'?d.type:row[4])!==k)return false;
      if(matched && !state.binding?.matches.has(d.id))return false;
      if(mode==='elements'){
        if(top && !row[11])return false;
        if(animated && !row[12])return false;
        if(importable && !['supported','ready'].includes(row[9]))return false;
      }
      return !terms.length || terms.every(term=>getHaystack(row,mode).includes(term));
    });
    state.page=0;render();
    $('resultStatus').textContent=fmt(state.filtered.length)+' 条结果 / 全量 '+fmt(state.data[mode].length)+' 条 · '+Math.round(performance.now()-started)+' ms';
  }
  function copy(text){
    if(navigator.clipboard && window.isSecureContext)navigator.clipboard.writeText(text).then(()=>notify('已复制定位信息')).catch(()=>fallback());else fallback();
    function fallback(){const t=document.createElement('textarea');t.value=text;document.body.append(t);t.select();let ok=false;try{ok=document.execCommand('copy');}finally{t.remove();}if(ok)notify('已复制定位信息');else{$('previewLocation').textContent=text;$('previewImage').hidden=true;$('previewTitle').textContent='定位信息（可选中复制）';$('previewCaption').textContent='';$('previewDialog').showModal();}}
  }
  function locationText(row){const d=getDeck(row,state.mode),mode=state.mode;const path=state.absoluteRoot?state.absoluteRoot.replace(/[\\/]$/,'')+'/'+d.path:d.path;return [path,mode!=='decks'?'源文件第 '+row[2]+' 页':'',mode==='elements'?'Shape ID：'+row[3]+'；元素 ID：'+row[0]:'',mode==='pages'?'页面 ID：'+row[0]:''].filter(Boolean).join('\n');}
  function downloadBlob(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);}
  function getFile(deck){
    const file=state.binding?.matches.get(deck.id);
    if(!file){$('helpDialog').showModal();return;}
    if(state.binding.changed.includes(deck.id) && !confirm('该文件大小与建索引时不同，可能是你修改过的版本。仍然取出当前本地文件吗？'))return;
    downloadBlob(file,file.name||deck.path.split('/').pop());notify('已交给浏览器下载；请从下载列表打开 PPT。原文件未修改。');
  }
  function preview(row){
    const mode=state.mode,d=getDeck(row,mode),exact=mode==='pages'?row[7]:'';
    $('previewTitle').textContent=d.name+(mode!=='decks'?' · 第 '+row[2]+' 页':'');
    $('previewCaption').textContent=exact?'精确页预览（已有渲染；仍以 Office 原文件为准）':mode==='decks'?'来源文件首屏预览':'来源文件首屏预览，不是当前页 / 元素截图。请按页码在原文件定位。';
    $('previewImage').hidden=false;$('previewImage').src=exact||d.preview;$('previewLocation').textContent=locationText(row);$('previewDialog').showModal();
  }
  function render(){
    const mode=state.mode,total=state.filtered.length,pages=Math.max(1,Math.ceil(total/pageSize));
    state.page=Math.max(0,Math.min(state.page,pages-1));
    const frag=document.createDocumentFragment();
    for(const row of state.filtered.slice(state.page*pageSize,(state.page+1)*pageSize)){
      const d=getDeck(row,mode),article=document.createElement('article');article.className='result';
      const thumb=document.createElement('button');thumb.className='thumb';thumb.setAttribute('aria-label','预览 '+d.name);thumb.addEventListener('click',()=>preview(row));
      const img=document.createElement('img');img.loading='lazy';img.alt=d.name+' 首屏';img.src=mode==='pages'&&row[7]?row[7]:d.preview;img.addEventListener('error',()=>{img.hidden=true;thumb.title='预览缺失，请完整解压工具包';});
      const caption=document.createElement('span');caption.textContent=mode==='pages'&&row[7]?'精确页预览':'文件首屏 · 非元素截图';thumb.append(img,caption);
      const body=document.createElement('div'),h=document.createElement('h3');
      h.textContent=mode==='decks'?d.name:mode==='pages'?(row[3]||d.name)+' · P'+row[2]:(row[5]||kindLabels[row[4]]||row[4])+' · P'+row[2]+' / Shape '+row[3];
      const meta=document.createElement('div');meta.className='result-meta';
      const values=mode==='decks'?[d.typeLabel||d.type,d.collection,d.pages+' 页',d.aspect]:mode==='pages'?[row[4],d.collection,d.name]:[kindLabels[row[4]]||row[4],row[11]?'顶层':'嵌套',row[12]?'含动画关联':'静态',row[9]==='supported'?'静态导入通过':'需检查 · '+row[9],row[10]?'风险 '+row[10]:'',d.collection];
      values.filter(Boolean).forEach((v,i)=>{const s=document.createElement('span');s.textContent=v;if(i===0)s.className='type';meta.append(s);});body.append(h,meta);
      if(mode!=='decks'){const p=document.createElement('p');p.className='snippet';p.textContent=mode==='pages'?row[6]:[row[6],row[7]].filter(Boolean).join(' · ');body.append(p);}
      const path=document.createElement('div');path.className='source-path';path.textContent=d.path;body.append(path);
      const actions=document.createElement('div');actions.className='actions';const linked=state.binding?.matches.has(d.id);
      const get=document.createElement('button');get.className='get-file';get.textContent=linked?'取出 PPT 副本':'关联后取出 PPT';get.addEventListener('click',()=>getFile(d));
      const cp=document.createElement('button');cp.textContent=state.absoluteRoot?'复制系统路径':'复制定位信息';cp.addEventListener('click',()=>copy(locationText(row)));
      const status=document.createElement('span');status.className=linked?'bound':'unbound';status.textContent=linked?'已匹配本地文件':state.binding?'未匹配 / 有歧义':'尚未选择资源';
      actions.append(get,cp,status);
      const href=core.fileUrl(state.absoluteRoot,d.path);if(href){const link=document.createElement('a');link.textContent='尝试打开系统文件';link.href=href;link.target='_blank';link.rel='noopener';actions.append(link);}
      article.append(thumb,body,actions);frag.append(article);
    }
    $('results').replaceChildren(frag);$('empty').hidden=total!==0;$('pageNumber').textContent=(state.page+1)+' / '+pages;
    $('prev').disabled=state.page===0;$('next').disabled=(state.page+1)>=pages;$('more').hidden=(state.page+1)>=pages;
  }
  async function setMode(mode){
    state.mode=mode;$('kind').value='';$('error').hidden=true;
    document.querySelectorAll('[data-mode]').forEach(b=>{const active=b.dataset.mode===mode;b.classList.toggle('active',active);b.setAttribute('aria-selected',String(active));});
    $('results').replaceChildren();$('empty').hidden=true;
    try{await load(mode);if(state.mode===mode){filters();applyFilters();}}catch(e){fail(e.message+'。请重新完整解压 ZIP，不要只复制网页。');$('resultStatus').textContent='索引载入失败';}
  }
  function bindingStatus(files){
    state.binding=core.bindFiles(state.data.decks,files);
    const r=state.binding,root=files[0]?.webkitRelativePath?.split('/')[0]||'所选文件夹';
    $('folderStatus').className='folder-status '+(r.matches.size?'good':'warn');
    $('folderStatus').textContent='已选择「'+root+'」：匹配 '+fmt(r.matches.size)+' / '+fmt(state.data.decks.length)+' 份；未找到 '+fmt(r.missing.length)+'，多处同名路径 '+fmt(r.ambiguous.length)+(r.changed.length?'，大小有变化 '+fmt(r.changed.length):'')+'。'+(!r.matches.size?'请选择原 PPT 资源包，不要选查询工具文件夹。':'');
    $('clearFolder').hidden=false;$('downloadMissing').hidden=!(r.missing.length||r.ambiguous.length);applyFilters();
  }
  $('chooseFolder').addEventListener('click',()=>$('folderInput').click());
  $('folderInput').addEventListener('change',e=>{const files=Array.from(e.target.files||[]);if(files.length)bindingStatus(files);});
  $('clearFolder').addEventListener('click',()=>{state.binding=null;$('folderInput').value='';$('folderStatus').className='folder-status';$('folderStatus').textContent='尚未选择资源文件夹，搜索和预览不受影响。';$('clearFolder').hidden=true;$('downloadMissing').hidden=true;applyFilters();});
  $('downloadMissing').addEventListener('click',()=>{const r=state.binding;if(!r)return;const rows=[...r.missing.map(id=>'未找到\t'+state.decks.get(id).path),...r.ambiguous.map(id=>'多处匹配\t'+state.decks.get(id).path)];downloadBlob(new Blob(['\ufeff状态\t资源相对路径\n'+rows.join('\n')],{type:'text/plain;charset=utf-8'}),'资源匹配检查.tsv');});
  $('query').addEventListener('input',()=>{clearTimeout(renderTimer);renderTimer=setTimeout(applyFilters,180);});
  ['collection','kind','aspect','showDuplicates','matchedOnly','topOnly','animatedOnly','importableOnly'].forEach(id=>$(id).addEventListener('change',applyFilters));
  $('reset').addEventListener('click',()=>{$('query').value='';['collection','kind','aspect'].forEach(id=>$(id).value='');['showDuplicates','matchedOnly','topOnly','animatedOnly','importableOnly'].forEach(id=>$(id).checked=false);applyFilters();});
  document.querySelectorAll('[data-mode]').forEach(b=>b.addEventListener('click',()=>setMode(b.dataset.mode)));
  function turn(delta){state.page+=delta;render();$('resultStatus').scrollIntoView({block:'start'});}
  $('prev').addEventListener('click',()=>turn(-1));$('next').addEventListener('click',()=>turn(1));$('more').addEventListener('click',()=>turn(1));
  $('applyRoot').addEventListener('click',()=>{const value=$('absoluteRoot').value.trim();if(value&&!core.fileUrl(value,'probe.pptx')){$('rootStatus').textContent='请输入完整 Windows / macOS 文件夹路径，不要输入网页链接。';return;}state.absoluteRoot=value;$('rootStatus').textContent=value?'路径已应用。此项由你手动提供，未验证文件存在。':'已清除手动路径。';render();});
  $('closePreview').addEventListener('click',()=>$('previewDialog').close());$('closeHelp').addEventListener('click',()=>$('helpDialog').close());
  $('version').textContent=manifest.version||'';
  const counts=manifest.counts;
  for(const [n,label]of [[counts.decks,'份演示文件'],[counts.slides,'页索引'],[counts.elements,'个元素 / 动画'],[counts.previews,'张现有预览']]){const box=document.createElement('div');box.className='stat';const strong=document.createElement('strong'),span=document.createElement('span');strong.textContent=fmt(n);span.textContent=label;box.append(strong,span);$('stats').append(box);}
  $('coverage').textContent='本包导出于 '+String(manifest.generatedAt||'').slice(0,10)+'；保留当前索引的收录范围与已知限制，不代表本次重新扫描原资源。工程完整数据见 engineering/。';
  load('decks').then(()=>{$('chooseFolder').disabled=false;$('folderStatus').textContent='尚未选择资源文件夹，搜索和预览已经可用。';filters();applyFilters();}).catch(e=>fail(e.message));
})();
