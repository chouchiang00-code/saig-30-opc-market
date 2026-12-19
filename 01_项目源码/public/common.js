'use strict';
const $ = id => document.getElementById(id);
const esc = s => String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const symbols={
  add:'M12 5v14M5 12h14', close:'M6 6l12 12M18 6L6 18', check:'M4 12l5 5L20 6',
  arrow:'M4 12h16M13 5l7 7-7 7',back:'M20 12H4M11 5l-7 7 7 7',
  out:'M14 4h6v6M20 4L10 14M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5',
  copy:'M9 9h11v11H9zM5 15H4V4h11v1',
  edit:'M4 15l12-12 5 5L9 20l-6 1z M13 6l5 5M4 15l5 5',
  eye:'M2 12Q12 -3 22 12Q12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  list:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  time:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM12 7v5l3 2',
  timer:'M20 14a8 8 0 1 1-16 0 8 8 0 0 1 16 0zM12 14l3-4M9 2h6M12 2v3M18 7l2-2',
  send:'M3 4l18 8-18 8 3-8zm3 8h14',clear:'M4 7h16M6 7l1 14h10l1-14M9 7V4h6v3M10 11v6M14 11v6',
  qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM21 14v3M14 21h3M21 20v1M6.5 6.5h.1M17.5 6.5h.1M6.5 17.5h.1',
  pin:'M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0ZM14.5 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z',
  bag:'M5 8h14l2 13H3zM8 9V6a4 4 0 0 1 8 0v3',chat:'M21 11a8 8 0 0 1-8 8H9l-5 2 1-5a8 8 0 0 1 6-13h2a8 8 0 0 1 8 8ZM9 11h.1m3 0h.1m3 0h.1',
  samples:'M5 3h12a2 2 0 0 1 2 2v16H6a3 3 0 0 1-3-3V5a2 2 0 0 1 2-2Zm-2 15a3 3 0 0 1 3-3h13M7 7h8M7 10h5',
  upload:'M12 16V3M6 9l6-6 6 6M4 14v6h16v-6', download:'M12 3v13M6 10l6 6 6-6M4 15v5h16v-5',
  restore:'M3 11a9 9 0 1 1 2 7M3 4v7h7',spark:'M10 4c0 6 2 8 8 8-6 0-8 2-8 8 0-6-2-8-8-8 6 0 8-2 8-8ZM19 2v6M16 5h6M19 17v4M17 19h4',
  lock:'M6 10h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2ZM8 10V7a4 4 0 0 1 8 0v3M12 15v2',
  info:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 11v5M12 8h.1',
  chev:'M9 5l7 7-7 7',phone:'M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM11 18h2',
  mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6'
};
function icon(name,size=18){return `<svg aria-hidden="true" class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85"><path d="${symbols[name]||''}"/></svg>`}
function fillIcons(){document.querySelectorAll('[data-icon]').forEach(x=>x.innerHTML=icon(x.dataset.icon, x.dataset.size||18))}
async function api(path,data){
  const res=await fetch(path,{cache:'no-store',...(data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})});
  let obj;try{obj=await res.json()}catch{throw new Error('本地服务未正常响应，请检查启动窗口。')}
  if(!res.ok)throw new Error(obj.error||'服务暂时无法完成此操作。');
  return obj;
}
let noticeTimer=0;
function toast(msg){const item=$('toast');item.textContent=msg;item.hidden=false;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>item.hidden=true,4000)}
function when(t,seconds=false){
  return t? t.slice(5,10).replace('-','/')+' '+t.slice(11,seconds?19:16):'—';
}
function duration(ms){
  const s=Math.floor(ms/1000);return [Math.floor(s/60),s%60].map(i=>String(i).padStart(2,'0')).join(':');
}
const themes={paper:['信纸','#ff684c','#ffe3b9'],knot:['绳结','#e35357','#f8dcd2'],leaf:['花叶','#287c63','#dcebc7'],clay:['陶器','#427daf','#d4e9f4'],tote:['布袋','#8b6bb8','#e8dcf9'],bakery:['面包','#be7034','#ffe4c2'],tea:['饮品','#369594','#cce9e4'],gift:['礼物','#dc7341','#ffe7c0']};
const artParts={
 paper:`<g transform="rotate(12 82 72)"><rect x="47" y="16" rx="3" width="99" height="93" fill="#fff7e2"/><rect x="54" y="23" width="85" height="65" fill="#c6cfee" stroke="none"/><path d="M58 46q20-34 34 0t35 2v37H58Z" fill="#617cbd" stroke="none"/><path d="M60 97h41" stroke="#725746"/></g><g transform="rotate(-10 70 70)"><path fill="#fff8e5" d="M12 30h108v85H12z"/><path d="M19 37h94v58H19z" fill="#9cdae0" stroke="none"/><circle cx="89" cy="55" r="13" fill="#ff6847" stroke="none"/><path fill="#f8e39e" stroke="none" d="M19 72L39 48l10 15 9-6 24 20 31-9v27H19Z"/><path fill="#267875" stroke="none" d="M19 74q17-15 40 0t54-9v29H19Z"/><path d="M19 83l94-5v17H19z" fill="#468aba" stroke="none"/><path d="M23 80h80M31 80l2-7m-3 0h8l3 7M64 80l2-19h3l3 19M64 64H48l-8 6-6 2m34-10q9 14 30 11" stroke="#fff6e5" stroke-width="2.5" fill="none"/><path d="M25 104h35m7 0h10" stroke-width="1.5"/><path d="M98 101h14v8H98z" fill="#ff7057" stroke="none"/></g>`,
 knot:`<circle cx="80" cy="22" r="14" fill="none" stroke="#a6742e" stroke-width="5"/><path d="M80 35C64 0 27 50 64 52c28 3 50-31 55-6s-32 17-39 8S41 39 46 65s47-16 62-5 1 38-20 16S61 93 80 87s27-32 15-44-61-12-45 13 42-13 30-21Z" fill="none" stroke="#893333" stroke-width="10"/><path d="M80 35C64 0 27 50 64 52c28 3 50-31 55-6s-32 17-39 8S41 39 46 65s47-16 62-5 1 38-20 16S61 93 80 87s27-32 15-44-61-12-45 13 42-13 30-21Z" fill="none" stroke="#ec6657" stroke-width="6"/><path d="M77 90l-16 25q18 8 37-1L85 88z" fill="#c94a46"/><path d="M77 94l-6 19m11-20 3 22" stroke="#ffac72"/><circle cx="81" cy="89" r="7" fill="#ffd773"/>`,
 leaf:`<g transform="rotate(12 88 65)"><rect x="74" y="8" width="57" height="109" rx="4" fill="#fbe9ad"/><path d="M99 105q-15-52 14-71M100 55Q74 20 89 25t11 30M105 73q18-33 18-19t-18 19" fill="#da884d" stroke="#b86536"/></g><g transform="rotate(-13 55 70)"><rect x="28" y="13" width="65" height="105" rx="4" fill="#fef9e4"/><path d="M50 107q14-33 9-66m0 32Q28 56 39 48t20 25M56 91Q31 79 36 73t20 18M60 80Q85 70 82 60T60 80M60 54Q84 43 80 36T60 54M60 57Q42 38 51 32t9 25" fill="#337960" stroke="#236450"/><circle cx="61" cy="22" r="4" fill="#dbac62"/><path d="M61 22Q76 5 51 3" fill="none"/></g>`,
 clay:`<ellipse cx="83" cy="106" rx="57" ry="8" fill="#597a83" opacity=".22" stroke="none"/><path d="M108 52q40-11 33 17-5 20-39 20l7-11q28-3 20-15-3-6-17 0Z" fill="#f7eedc"/><path d="M34 35l8 59q36 27 68 0l6-59Z" fill="#fff2d9"/><path d="M37 57q39 23 76 1l-4 30q-26 26-67 0Z" fill="#4983ad" stroke="none"/><path d="M41 74q10-12 20 0t23 0 26-1" stroke="#e7e9cc" fill="none" stroke-width="4"/><ellipse cx="75" cy="36" rx="41" ry="13" fill="#fbf7e7"/><ellipse cx="75" cy="36" rx="33" ry="8" fill="#c6ad87" stroke="none"/><path d="M59 37q17-4 36 1" stroke="#936447" fill="none"/>`,
 tote:`<path d="M57 46q0-32 18-32t21 32" stroke="#40314a" stroke-width="10" fill="none"/><path d="M57 46q0-32 18-32t21 32" stroke="#efa746" stroke-width="6" fill="none"/><path d="M32 37h96l9 66-12 11H34l-9-8Z" fill="#ffe9ba"/><path d="M128 37l-6 63-88 5 4-68m84 63 3 14" stroke-width="1.6" stroke-dasharray="3 4" fill="none"/><circle cx="80" cy="71" r="25" fill="#b9a4ec" stroke="none"/><path d="M80 68q-29-22-23-3t18 9q-17 15-5 20t12-17q20 22 22 6t-19-12q21-10 13-18t-18 15" fill="#fff4d6" stroke="none"/><circle cx="81" cy="72" r="7" fill="#f56545" stroke="none"/>`,
 bakery:`<path d="M17 77Q11 44 42 42 50 24 74 27q25-8 37 8 25-3 35 22 6 25-25 39-51 23-104-19Z" fill="#e39e45"/><path d="M35 48q6 28 25 32m-8-45q-1 29 28 39M76 31q8 29 23 37m2-29q3 14 21 22" stroke="#ffe49a" stroke-width="9" fill="none"/><path d="M29 80q48 29 101 2" fill="none" stroke="#a55725" stroke-width="5"/>`,
 tea:`<path d="M73 51L115 9l4 5-40 42Z" fill="#f48464"/><path d="M43 30h76l-11 81q-28 11-54 0Z" fill="#fff5dd"/><path d="M48 55q17-11 35 0t30-2l-7 54q-25 10-50 1Z" fill="#ce8851" stroke="none"/><rect x="37" y="26" rx="4" width="88" height="9" fill="#fdf9e6"/><circle cx="80" cy="80" r="17" fill="#ffdd73"/><path d="M73 88q-3-23 20-19-1 17-20 19l16-13" fill="#337a5f"/>`,
 gift:`<path d="M31 48h98v61H31Z" fill="#f9be55"/><rect x="23" y="36" width="114" height="21" rx="4" fill="#fff2d1"/><path d="M80 37Q52-4 42 16t38 21Q99-3 114 17t-34 20ZM71 36h18v73H71Z" fill="#f26b4b"/>`
};
function artFor(name,fallback='gift'){
 const tests=[[/明信片|小卡|贺卡|纸|画|卡片|贴/, 'paper'], [/绳|手链|编|饰|挂件|钥匙扣/,'knot'],[/拓印|书签|花束|植物/,'leaf'],[/陶|瓷|小碟/,'clay'],[/提袋|布袋|钱包|袋子/,'tote'],[/咖啡|果汁|茶|饮料/,'tea'],[/面包|饼干|点心|蛋糕|曲奇/,'bakery']];
 return tests.find(([re])=>re.test(name))?.[1]||fallback;
}
function illustration(t='gift'){
 const [label,,bg]=themes[t]||themes.gift;
 return `<svg class="product-art" role="img" aria-label="${label}示意插画" viewBox="0 0 160 128" xmlns="http://www.w3.org/2000/svg" style="background:${bg}"><ellipse cx="81" cy="103" rx="62" ry="12" fill="#412918" opacity=".12"/><g stroke="#302d32" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${artParts[t]||artParts.gift}</g><path d="M17 11l2 7 7 2-7 2-2 7-2-7-7-2 7-2zm127 76 2 6 6 2-6 1-2 6-2-6-5-1 5-2Z" fill="white"/></svg>`
}
function awning(t){
 const color=themes[t]?.[1]||themes.paper[1];
 return `<svg class="awning" viewBox="0 0 432 53" preserveAspectRatio="none" aria-hidden="true">${Array.from({length:12},(_,i)=>`<path d="M${i*36} 0h36v29a18 18 0 0 1-36 0Z" fill="${i%2?'#fff7de':color}"/><path d="M${i*36} 27h36v3a18 18 0 0 1-36 0Z" fill="#4e2919" opacity=".08"/>`).join('')}</svg>`;
}
function productArt(p,shop,zoom=false){
 if(!p.photo)return illustration(p.illustration||artFor(p.name,shop.theme));
 const src=p.photo.startsWith('data:image/jpeg;base64,')?p.photo:`/api/shop/${shop.id}/photo/${p.photo}.jpg`;
 const img=`<img class="product-art" src="${esc(src)}" alt="${esc(p.name||'商品')}图片">`;
 return zoom?`<button type="button" class="zoom-photo" aria-label="查看${esc(p.name)}大图">${img}</button>`:img;
}
function productCard(p,shop,mini=false){
 const qty=p.unit||'件';
 return `<article class="product${mini?' compact':''}">${productArt(p,shop,!mini)}<div class="p-info"><h3>${esc(p.name||'商品名称待填写')}</h3>
 <div class="price">${p.price!==''&&p.price!=null?`<span class="yen">¥</span>${esc(p.price)} <small>/ ${esc(qty)}</small>`:'<small>价格待确认</small>'}</div>
 <div class="packs">${(p.bundles||[]).map(x=>`<span>${esc(x.count)||'?'} ${esc(qty)} ¥${esc(x.price)||'?'}</span>`).join('')}</div>
 ${p.stock!==''&&p.stock!=null?`<div class="stock">标注库存 ${esc(p.stock)} ${esc(qty)}</div>`:''}</div></article>`
}
function logistics(shop,preview=false){
 return `<div class="logistics">${[['bag','取货',shop.pickup],['pin','位置',shop.location],['time','出摊',shop.hours]].map(([ic,key,val])=>val||!preview||ic==='bag'?`<div>${icon(ic,16)}<b>${key}</b><span class="${!val?'soft':''}">${esc(val||'待摊主确认')}</span></div>`:'').join('')}</div>`;
}
function cover(shop,preview=false){
 const theme=shop.theme||'paper';
 return `<div class="front theme-${theme}" style="--tint:${themes[theme][2]};--theme:${themes[theme][1]}">
 ${awning(theme)}<div class="store-sign"><span class="store-stamp">街 角 市 集</span>
 <h1>${esc(shop.name||'你的店名')}</h1>${preview?'':`<small>摊主已确认 <em>V${shop.revision}</em>　${when(shop.updatedAt)} 更新</small>`}</div>
 <div class="frontbody"><div class="products">${shop.products.map(p=>productCard(p,shop,preview)).join('')}</div>${logistics(shop,preview)}</div></div>`;
}
function showShopQR(s){
 if(!s||$('qrDialog'))return;
 const dialog=document.createElement('dialog');
 dialog.id='qrDialog';
 dialog.setAttribute('aria-labelledby','qrTitle');
 const png='/qr/'+encodeURIComponent(s.id)+'.png';
 dialog.innerHTML=`<div class="bar"><span class="qr-label">${icon('qr',18)} 店铺二维码</span>
 <button aria-label="关闭二维码" autofocus>${icon('close',20)}</button></div>
 <h2 id="qrTitle">${esc(s.name)}</h2>
 ${s.shareUrl?`<p>连接同一局域网，扫码进入顾客页</p>
 <img class="large-qr" src="${png}" alt="${esc(s.name)}的店铺二维码">
 <div class="copyline"><input aria-label="顾客页地址" readonly value="${esc(s.shareUrl)}">
 <button class="copy" aria-label="复制顾客页地址">${icon('copy',17)}</button></div>
 <small role="status">此码仅展示已发布的商品和问答</small>
 <a class="primary" download="${esc(s.id)}-shop.png" href="${png}">${icon('download',17)}保存二维码</a>`
 :'<p>当前仅限本机访问。请让电脑和手机连接同一局域网，重新启动店铺后再打开二维码。</p>'}`;
 dialog.querySelector('.bar button').onclick=()=>dialog.close();
 dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
 dialog.onclose=()=>dialog.remove();
 if(s.shareUrl){
  const status=dialog.querySelector('small');
  dialog.querySelector('.copy').onclick=async()=>{
   const input=dialog.querySelector('input');
   input.select();
   try{await navigator.clipboard.writeText(input.value);status.textContent='已复制顾客页地址'}
   catch{status.textContent='地址已选中，请手动复制'}
  };
  dialog.querySelector('img').onerror=()=>{
   dialog.querySelector('img').hidden=true;
   dialog.querySelector('a').hidden=true;
   status.textContent='二维码未加载，请检查网络后重新打开。';
  };
 }
 document.body.append(dialog);
 dialog.showModal();
}
fillIcons();

