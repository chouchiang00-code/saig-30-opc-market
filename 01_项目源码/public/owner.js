'use strict';
const demo='我的摊位叫江岸来信，卖手绘明信片。\n单张 8 元，三张 20 元。\n只接受现场自取。';
let shops=[], online=false, stage='intro', mode='本地规则提取', draft, editing=null, notices=[], clock=null, startPromise=null, startK=0, peek=0, pending=0, working=false, selected='', item, galleryOpen=false;
const blank=()=>({name:'',price:'',unit:'件',bundles:[],stock:''});
const resetDraft=()=>({name:'',products:[blank()],pickup:'',hours:'',location:'',theme:'gift'});
let imageSupport=false;
const processing=new WeakSet();
function issue(e){toast(e.message?.includes('fetch')?'无法连接本机服务，请检查启动窗口。':e.message||'操作未完成，请重试。')}
function tick(){
 let ms=clock?Math.max(0,Date.now()-Date.parse(clock.startedAt)):0;
 document.querySelectorAll('.live').forEach(o=>{o.textContent=duration(ms);o.classList.toggle('late',ms>600000)});
}
setInterval(tick,500);
function start(){
 if(!startPromise){
  const key=++startK;
  startPromise=api('/api/start',{}).then(x=>{if(key===startK){clock=x;tick()}return x}).catch(e=>{if(key===startK)startPromise=null;issue(e);return null});
 }
 return startPromise;
}
function clearClock(){clock=null;startPromise=null;startK++;tick()}
function setStage(which){
 stage=which;
 for(const id of ['intro','confirm','done'])$(id).hidden=which!==id;
 $('workspace').hidden=false;$('directory').hidden=true;
 $('buildNav').classList.add('selected');$('bookNav').classList.remove('selected');
 galleryOpen=false;
 $('workspace').classList.toggle('editing',which==='confirm');
 $('shelf').hidden=which!=='intro';
 window.scrollTo({top:0,behavior:'instant'});
}
function empty(){
 $('story').value='';$('allowCloud').checked=false;editing=null;draft=resetDraft();notices=[];peek++;clearClock();
 setStage('intro');updateStory(false);preview();$('story').focus();start();
}
function newShop(){
 if(stage==='confirm' || stage==='intro'&&$('story').value.trim())$('discardDialog').showModal();
 else empty();
}
function preview(){
 const active=draft?.name||draft?.products?.[0]?.name;
 const source=!active&&stage==='intro'?(shops.find(x=>x.id==='paper')||{name:'你的店名',products:[blank()],pickup:'',hours:'',location:'',theme:'paper'}):draft;
 const count=source.products.length;
 const shop={...source,products:source.products.slice(0,stage==='intro'?1:3)};
 const example=!active&&stage==='intro';
 $('previewArea').innerHTML=`<div class="peek-bar"><span>${icon('phone',17)} 顾客页预览</span><small>${example?'样例店铺':stage==='done'?'已发布 · V'+source.revision:'仅自己可见'}</small></div>
 <div class="preview-card">${cover(shop,true)}${count>shop.products.length?`<p class="more">另有 ${count-shop.products.length} 件商品</p>`:''}
 ${stage==='done'?`<a class="fake-chat" target="_blank" rel="noopener" href="/s/${esc(source.id)}">${icon('chat',18)} 打开本店问答 ${icon('out',15)}</a>`:`<div class="fake-chat">${icon('chat',18)} 问问本店 <span>可以问价格和取货</span></div>`}</div>
 <div class="preview-note">${example?'填入三句话，预览会跟着更新':stage==='done'?'已同步到顾客页':'图片和资料确认发布后才会对顾客显示'}</div>`;
}
function updateStory(autostart=true){
 const text=$('story').value;
 $('counter').textContent=text.length+' / 750';
 if(autostart)start();
 const ticket=++peek;
 clearTimeout(pending);
 if(!text.trim()){draft=resetDraft();preview();return}
 pending=setTimeout(async()=>{
  try{
   const result=await api('/api/parse',{text});
   if(ticket===peek&&stage==='intro'){draft=result.shop;preview()}
  }catch{if(ticket===peek&&stage==='intro'){draft=resetDraft();preview()}}
 },280);
}
async function generate(){
 if(working)return;
 const text=$('story').value;
 if(!text.trim()){toast('先写下摊主的三句话，或点「填入示例」。');$('story').focus();return}
 peek++; working=true;
 const b=$('generate'), old=b.innerHTML;
 b.disabled=true;$('story').disabled=true;$('resetInput').disabled=true;$('example').disabled=true;
 const model=$('allowCloud').checked;
 b.textContent=model?'比赛模型辅助中，失败将转本地…':'正在整理…';
 try{
  const c=await start();if(!c)return;
  const result=await api('/api/parse',{text,allowCloud:model});
  notices=result.warnings;draft=result.shop;mode=result.mode;
  editing=null;
  setStage('confirm');editor();
 }catch(e){issue(e)}
 finally{b.disabled=false;$('story').disabled=false;$('resetInput').disabled=false;$('example').disabled=false;b.innerHTML=old;$('allowCloud').checked=false;working=false}
}
function field(label,path,value,hint='',limit=32,numeric='',extra=''){
 return `<label class="field ${extra}"><span>${label}</span><input type="text" data-path="${path}" value="${esc(value)}" maxlength="${limit}" placeholder="${esc(hint)}" ${numeric?'inputmode="'+numeric+'"':''} autocomplete="off"></label>`;
}
function pictureControls(p,i){
 const busy=processing.has(p),custom=p.photo||p.illustration;
 return `<div class="picture-row">
 <button type="button" class="picture-thumb" data-upload aria-label="选择商品 ${i+1} 的图片" ${busy?'disabled':''}>${productArt(p,draft)}</button>
 <div><div class="picture-actions">
 <input type="file" accept="image/jpeg,image/png,image/webp" aria-label="商品 ${i+1} 的本地图片" hidden>
 <button type="button" class="light btn-sm" data-upload ${busy?'disabled':''}>${icon('upload',15)}${busy?'处理中…':'换图片'}</button>
 <button type="button" class="text-btn" data-choose-art aria-expanded="false" aria-controls="art-${i}" ${busy?'disabled':''}>选插画</button>
 ${custom?`<button type="button" class="text-btn" data-art="" ${busy?'disabled':''}>恢复默认</button>`:''}
 </div><small>JPG、PNG 或 WebP，最多 15 MB</small></div></div>
 <div id="art-${i}" class="art-grid" hidden>${Object.keys(themes).map(t=>
  `<button type="button" data-art="${t}" aria-pressed="${p.illustration===t}">${illustration(t)}${themes[t][0]}</button>`
 ).join('')}</div>`;
}
// 只在本机重绘像素，去除拍摄地点等元数据。原文件不进入草稿或请求。
async function preparePhoto(file){
 if(!['image/jpeg','image/png','image/webp'].includes(file.type))throw new Error('请选择 JPG、PNG 或 WebP 图片。');
 if(file.size>15*1024*1024)throw new Error('图片超过 15 MB，请换一张小一些的图片。');
 let bitmap;
 try{bitmap=await createImageBitmap(file)}
 catch{throw new Error('图片无法读取，请换一张有效的 JPG、PNG 或 WebP 图片。')}
 try{
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{alpha:false});
  const prefix='data:image/jpeg;base64,',maxEncoded=384*1024*4/3;
  for(const [edge,quality] of [[1280,.86],[1024,.82],[800,.78],[640,.72],[480,.68]]){
   const scale=Math.min(1,edge/Math.max(bitmap.width,bitmap.height));
   canvas.width=Math.max(1,Math.round(bitmap.width*scale));
   canvas.height=Math.max(1,Math.round(bitmap.height*scale));
   ctx.fillStyle='#fff';
   ctx.fillRect(0,0,canvas.width,canvas.height);
   ctx.imageSmoothingQuality='high';
   ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
   const photo=canvas.toDataURL('image/jpeg',quality);
   if(photo.startsWith(prefix)&&photo.length<=prefix.length+maxEncoded)return photo;
  }
  throw new Error('压缩后图片仍过大，请换一张小一些的图片。');
 }finally{bitmap.close()}
}
function refreshPicture(p){
 const i=draft.products.indexOf(p);
 if(i<0||stage!=='confirm')return;
 const box=$('confirm').querySelector(`[data-product="${i}"] .picture-controls`);
 box.innerHTML=pictureControls(p,i);
 $('publish').disabled=working||draft.products.some(row=>processing.has(row));
}
$('confirm').addEventListener('change',async e=>{
 if(e.target.type!=='file')return;
 const file=e.target.files[0];
 if(!file||working)return;
 const p=draft.products[e.target.closest('article').dataset.product];
 processing.add(p);
 refreshPicture(p);
 try{
  p.photo=await preparePhoto(file);
  delete p.illustration;
  if(draft.products.includes(p))preview();
 }catch(err){if(draft.products.includes(p))issue(err)}
 finally{processing.delete(p);refreshPicture(p)}
});
function syncIllustrations(){
 if(!imageSupport)return;
 $('confirm').querySelectorAll('.picture-thumb').forEach((button,i)=>{
  const p=draft.products[i];
  if(!p.photo&&!p.illustration)button.innerHTML=productArt(p,draft);
 });
}
function line(p,i){
 const base='products.'+i+'.';
 return `<article class="line-product" data-product="${i}">
 <div class="line-head"><b>商品卡 ${String(i+1).padStart(2,'0')}</b>${draft.products.length>1?`<button class="text-btn del" data-remove="${i}">${icon('clear',15)}移除</button>`:''}</div>
 ${imageSupport?`<div class="picture-controls">${pictureControls(p,i)}</div>`:''}
 <div class="row-fields">
 ${field('商品名称',base+'name',p.name,'请填写',32,'','wide')}
 ${field('单价 / 元',base+'price',p.price,'待确认',9,'decimal')}
 ${field('单位',base+'unit',p.unit,'件',4)}
 ${field('库存',base+'stock',p.stock,'未提供',6,'numeric')}
 </div>
 ${p.bundles.map((x,j)=>`<div class="deal" data-pack="${j}"><span class="deal-label">组合价</span>${field('数量',base+'bundles.'+j+'.count',x.count,'数量',3,'numeric')}<span>${esc(p.unit)}</span>${field('总价',base+'bundles.'+j+'.price',x.price,'总价',9,'decimal')}<span>元</span><button class="text-btn del" data-drop="${i},${j}" aria-label="移除该组合">${icon('close',16)}</button></div>`).join('')}
 ${p.bundles.length<6?`<button class="text-btn add-deal" data-add-pack="${i}">${icon('add',15)}添加组合价</button>`:''}</article>`
}
function editor(){
 const m=editing;
 $('confirm').innerHTML=`<div class="bar"><button class="text-btn" id="back">${icon('back',16)}${m?'返回店铺簿':'修改原文'}</button>${!m?`<span class="timer">${icon('timer',16)}<b class="live">00:00</b></span>`:`<span class="v">当前 V${m.revision}</span>`}</div>
 <div class="bar"><h1 class="section-title">${m?'编辑店铺':'核对商品卡'}</h1>
 ${m?`<button class="light btn-sm qr-trigger" id="editorQR" data-qr="${esc(m.id)}">${icon('qr',17)}店铺二维码</button>`:''}</div>
 <p class="hint">${esc(m?'发布后，原二维码、商品卡和本店问答一起更新。':mode)}</p>
 <div class="sheet">
 <div class="field-pair">${field('店名','name',draft.name,'请输入店名',36)}<label class="field"><span>主题插画</span><select id="theme">${Object.keys(themes).map(t=>`<option value="${t}" ${draft.theme===t?'selected':''}>${themes[t][0]}</option>`).join('')}</select></label></div>
 ${draft.products.map(line).join('')}
 ${draft.products.length<12?`<button id="addProduct" class="text-btn">${icon('add',16)}再加一件商品</button>`:''}
 <div class="details-fields">${field('取货方式','pickup',draft.pickup,'如仅限现场自提',96)}<div class="field-pair bal">${field('摊位位置','location',draft.location,'未提供，可留空',72)}${field('出摊时间','hours',draft.hours,'未提供，可留空',72)}</div></div>
 <div id="missing" class="warning"></div>
 <button class="primary btn-lg" id="publish">${icon('check',20)}${m?'确认修改并重新发布':'确认资料并发布'}${icon('arrow',19)}</button>
 <p class="fine">仅发布已核实的虚构商品资料，请勿填写联系方式或夸大描述。</p>
 </div>`;
 $('back').onclick=()=>{if(m){stage='intro';draft=resetDraft();editing=null;showBook(m.id)}else{setStage('intro');updateStory();preview()}};
 $('theme').onchange=e=>{draft.theme=e.target.value;syncIllustrations();preview()};
 $('publish').onclick=publish;
 $('publish').disabled=draft.products.some(p=>processing.has(p));
 $('addProduct')?.addEventListener('click',()=>{draft.products.push(blank());editor();document.querySelector('[data-path="products.'+(draft.products.length-1)+'.name"]').focus()});
 tick();preview();missing();
}
function missing(){
 const needed=[],optional=[];
 if(!draft.name.trim())needed.push('店名');
 draft.products.forEach((p,i)=>{const prefix=draft.products.length>1?'商品'+(i+1):'';if(!p.name.trim())needed.push(prefix+'名称');if(!p.price)optional.push(prefix+'单价');if(!p.unit.trim())needed.push(prefix+'单位')});
 for(const [k,n] of [['pickup','取货方式'],['location','位置'],['hours','时间']])if(!draft[k].trim())optional.push(n);
 const messages=[...notices];
 if(needed.length)messages.push('发布前请补全'+needed.join('、'));
 if(optional.length)messages.push(optional.join('、')+'待确认，留空时不作承诺。');
 $('missing').innerHTML=messages.length?icon('info',16)+'<span>'+messages.map(esc).join('<br>')+'</span>':'';
 $('missing').hidden=!messages.length;
}
$('confirm').addEventListener('input',e=>{
 const data=e.target.dataset.path;if(!data)return;
 const parts=data.split('.'),k=parts.pop();const row=parts.reduce((o,x)=>o[x],draft);
 row[k]=e.target.value;
 if(k==='name')syncIllustrations();
 if(k==='unit')e.target.closest('article').querySelectorAll('.deal>span:nth-child(3)').forEach(x=>x.textContent=row[k]);
 preview();missing();
});
$('confirm').addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const a=b.dataset;
 if(b.closest('.picture-controls')){
  if(working)return;
  const box=b.closest('.picture-controls');
  if(a.upload!==undefined)box.querySelector('input').click();
  else if(a.chooseArt!==undefined){
   const grid=box.querySelector('.art-grid');
   grid.hidden=!grid.hidden;
   b.setAttribute('aria-expanded',String(!grid.hidden));
  }else if(a.art!==undefined){
   const p=draft.products[b.closest('article').dataset.product];
   delete p.photo;
   if(a.art)p.illustration=a.art;else delete p.illustration;
   refreshPicture(p);preview();
   box.querySelector('[data-choose-art]').focus({preventScroll:true});
  }
  return;
 }
 if(a.remove!==undefined)draft.products.splice(Number(a.remove),1);
 else if(a.drop!==undefined){const [i,j]=a.drop.split(',');draft.products[i].bundles.splice(Number(j),1)}
 else if(a.addPack!==undefined){draft.products[a.addPack].bundles.push({count:'',price:''})}
 else return;
 editor();
});
function change(id){
 const x=shops.find(s=>s.id===id);
 if(!x)return;
 editing=x;notices=[];draft=structuredClone(x);clearClock();setStage('confirm');editor();
}
async function publish(){
 if(working||draft.products.some(p=>processing.has(p)))return;
 const b=$('publish'),old=b.innerHTML;working=true;b.disabled=true;b.textContent='正在保存并检查顾客页…';let result;
 try{
  result=await api('/api/publish',{...(editing?{id:editing.id,revision:editing.revision}:{token:clock?.token}),shop:draft,confirmed:true});
  if(!editing){
   const [page,snapshot]=await Promise.all([fetch('/s/'+result.id,{cache:'no-store'}),api('/api/shop/'+result.id)]);
   if(page.ok&&(await page.text()).includes('guestShop')&&snapshot.revision===result.revision){
    result=await api('/api/checked',{id:result.id,revision:result.revision});
   }
  }
 }catch(e){if(!result){issue(e);return}else toast('已保存，顾客页还需要手动核验。')}
 finally{working=false;b.disabled=false;b.innerHTML=old}
 const changed=!!editing;editing=null;clearClock();$('story').value='';
 try{await refresh()}catch(e){issue(e)}
 item=result;draft=result;selected=result.id;
 $('done').innerHTML=`<div class="kicker"><span class="success">${icon('check',18)}</span>${changed?'已更新至 V'+item.revision:'店铺已保存'}</div>
 <h1 class="section-title">${esc(item.name)}，开张啦</h1><p class="lead">${changed?'原链接保持不变，新问题按已更新的店铺资料回答。':'本机顾客页'+(item.verifiedAt?'已读取，局域网实扫待核验。':'待核验。')}</p>
 <div class="result sheet">${sharePanel(item)}
 ${item.startedAt?`<div class="receipt"><div><b>首次开店用时</b> <strong>${item.elapsedMs!=null?(item.elapsedMs/1000).toFixed(2)+' 秒':'待校验'}</strong></div>
 <p>开始 ${when(item.startedAt,true)}　/　顾客页读取 ${when(item.verifiedAt,true)}</p><p>北京时间，统计至本机读取页面与已发布数据，未计入真机扫码。</p></div>`:''}
 </div>
 <div class="buttonline"><button class="light" id="seeBook">${icon('samples',17)}店铺簿</button><button class="light" id="editDone">${icon('edit',17)}修改资料</button><button class="primary" id="buildAgain">${icon('add',17)}再开一家</button></div>`;
 $('seeBook').onclick=()=>showBook(item.id);$('editDone').onclick=()=>change(item.id);$('buildAgain').onclick=empty;
 setStage('done');preview();
}
function sharePanel(s){
 const code=esc(s.id), url=esc(s.shareUrl);
 return `<div class="share-panel">
 ${url?`<button class="qrcode" data-qr="${code}" title="放大二维码"><img src="/qr/${code}.png" alt="${esc(s.name)}的顾客二维码"></button>`:''}
 <div class="share-info"><b>${icon('qr',18)}${url?'同网段扫码逛店':'仅本机可访问'}</b>
 <p>${url?'请连接同一局域网，顾客只能浏览和提问。':'未检测到可用局域网。连接后重启服务获取二维码。'}</p>
 ${url?`<div class="copyline"><input aria-label="分享链接" readonly value="${url}"><button class="copy" title="复制网址" aria-label="复制网址" data-copy="${code}">${icon('copy',16)}</button></div>`:''}
 <div class="share-links"><a class="link" href="/s/${code}" target="_blank" rel="noopener">本机顾客页 ${icon('out',15)}</a>${url?`<a class="link" download="${code}-shop.png" href="/qr/${code}.png">保存二维码 ${icon('download',15)}</a>`:''}</div>
 </div></div>`;
}
document.addEventListener('click',async e=>{
 const qr=e.target.closest('[data-qr]');
 if(qr){showShopQR(shops.find(s=>s.id===qr.dataset.qr));return}
 const b=e.target.closest('[data-copy]');if(!b)return;
 const el=b.parentElement.querySelector('input');el.select();
 try{await navigator.clipboard.writeText(el.value);toast('已复制顾客网址')}catch{toast('已选中地址，可手动复制。')}
});
function shelf(){
 $('shelf').innerHTML=`<div class="bar"><h2>逛逛样例店</h2><button id="allShops" class="text-btn">查看店铺簿 ${icon('arrow',16)}</button></div>
 <div class="sample-row">${shops.filter(s=>s.demo).map(s=>`<button class="tinyshop" data-open="${esc(s.id)}">${productArt(s.products[0],s)}<span><b>${esc(s.name)}</b><small>${esc(s.products[0].name)}</small></span>${icon('chev',14)}</button>`).join('')}</div>`;
 $('allShops').onclick=()=>showBook();
}
$('shelf').addEventListener('click',e=>{const b=e.target.closest('[data-open]');if(b)showBook(b.dataset.open)});
function drawBook(){
 const x=shops.find(s=>s.id===selected)||shops.find(s=>s.demo)||shops[0];selected=x.id;
 const mine=shops.filter(s=>!s.demo);
 $('directory').innerHTML=`<div class="bar book-top"><div><div class="kicker"><span class="rule"></span>OPC 市集摊主工作台</div><h1 class="section-title">店铺簿</h1></div><button id="newFromBook" class="primary">${icon('add',18)}新建店铺</button></div>
 <div class="gallery-grid"><div>
 <div class="bar shelf-label"><h2>五家样例店</h2><button class="text-btn" id="restore">${icon('restore',15)}恢复样例</button></div>
 <div class="shoplist">${shops.filter(s=>s.demo).map(s=>bookRow(s,x)).join('')}</div>
 ${mine.length?`<h2 class="mine-label">我新建的店铺 <small>${mine.length}</small></h2><div class="shoplist">${mine.map(s=>bookRow(s,x)).join('')}</div>`:''}
 </div>
 <article class="sheet selected-store" id="selectedStore">
 <div class="bar"><span class="v">${x.demo?'样例店':'新建店'}　V${x.revision}</span><button class="text-btn" id="editSelected">${icon('edit',16)}编辑店铺</button></div>
 <h2>${esc(x.name)}</h2>
 <div class="summary-products">${x.products.map(p=>`<div><b>${esc(p.name)}</b><span>${esc(p.price?'¥'+p.price+' / '+p.unit:'价格待确认')} ${p.bundles.map(b=>esc('　'+b.count+p.unit+' ¥'+b.price)).join('')}</span></div>`).join('')}</div>
 ${logistics(x,true)}
 ${sharePanel(x)}
 <p class="fine">最近更新 ${when(x.updatedAt,true)}　顾客端只读</p>
 ${x.startedAt?`<p class="fine">首次开店　${when(x.startedAt,true)} 至 ${when(x.verifiedAt,true)}　${x.elapsedMs!=null?(x.elapsedMs/1000).toFixed(2)+' 秒（本机）':'待复核'}</p>`:''}
 </article></div>`;
 $('editSelected').onclick=()=>{if(stage==='confirm'){toast('请先返回开店页完成当前编辑。');return}change(x.id)};
 $('restore').onclick=()=>$('restoreDialog').showModal();
 $('newFromBook').onclick=newShop;
}
function bookRow(s,x){
 return `<button class="shop-row ${s.id===x.id?'chosen':''}" data-book="${esc(s.id)}" aria-pressed="${s.id===x.id}">
 ${productArt(s.products[0],s)}<span><b>${esc(s.name)}</b><small>${esc(s.products.map(p=>p.name).join(' / '))}</small></span>${icon('chev',18)}</button>`;
}
$('directory').addEventListener('click',e=>{
 const b=e.target.closest('[data-book]');if(!b)return;
 selected=b.dataset.book;drawBook();
 if(innerWidth<820)$('selectedStore').scrollIntoView({behavior:'smooth',block:'center'});
});
async function refresh(){
 const info=await api('/api/shops');shops=info.shops;online=!!info.lan;
 imageSupport=info.imageSupport===true;
 $('total').textContent=shops.length;$('modelBox').hidden=!info.modelTool;
 shelf();
}
async function showBook(id=''){
 if(working)return;
 try{await refresh()}catch(e){issue(e);return}
 if(id)selected=id;
 $('workspace').hidden=true;$('directory').hidden=false;galleryOpen=true;
 $('buildNav').classList.remove('selected');$('bookNav').classList.add('selected');
 drawBook();window.scrollTo({top:0,behavior:'instant'});
 if(id&&innerWidth<820)$('selectedStore').scrollIntoView({block:'center'});
}
$('bookNav').onclick=()=>showBook();
$('buildNav').onclick=()=>{
 if(working)return;
 if(stage==='done')empty();
 else if(galleryOpen){setStage(stage);if(stage==='intro'){updateStory(false);preview()}}
};
$('doRestore').onclick=async()=>{
 try{await api('/api/reset',{samplesOnly:true});$('restoreDialog').close();await showBook(selected);toast('已恢复五家样例，新建店铺保持不变。')}catch(e){issue(e)}
};
$('cancelRestore').onclick=()=>$('restoreDialog').close();
$('doDiscard').onclick=()=>{$('discardDialog').close();empty()};
$('cancelDiscard').onclick=()=>$('discardDialog').close();
$('generate').onclick=generate;$('resetInput').onclick=newShop;
$('story').onfocus=start;$('story').oninput=()=>updateStory();
$('example').onclick=()=>{$('story').value=demo;updateStory();$('story').focus()};
(async()=>{
 try{
  await refresh();draft=resetDraft();preview();
  const edit=location.hash.match(/^#edit\/([a-z0-9-]{2,32})$/);
  if(edit&&shops.some(s=>s.id===edit[1])){
   change(edit[1]);
   if(!imageSupport)toast('当前服务版本较旧，请重启新版店铺服务后换图。');
  }else if(location.hash==='#shops')showBook();
 }catch(e){issue(e)}
})();

