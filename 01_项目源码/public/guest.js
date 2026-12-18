'use strict';
const storeId=location.pathname.split('/')[2], endpoint='/api/shop/'+storeId;
let shop, sending=false;
function render(next){
 if(shop&&next.revision<=shop.revision)return;
 const previous=shop?.revision;shop=next;
 document.title=shop.name+'｜街角开张';
 $('guestShop').innerHTML=cover(shop);
 $('botMode').textContent='本地问答　按本店 V'+shop.revision+' 已确认资料回答';
 const first=shop.products.find(p=>p.bundles.length);
 const queries=['商品价格',first?first.name+first.bundles[0].count+first.unit+'多少钱？':'有组合优惠吗？','怎么取货？','摊位在哪？','几点营业？'];
 $('quick').innerHTML=queries.map(s=>`<button data-q="${esc(s)}">${esc(s)}</button>`).join('');
 if(previous){
  document.querySelectorAll('.reply').forEach(b=>{
    if(Number(b.dataset.rev)!==shop.revision){b.classList.add('past');b.querySelector('summary')?.removeAttribute('hidden');b.removeAttribute('open')}
  });
  toast('店铺资料已更新至 V'+shop.revision+'，新问题按新版本回答。');
 }
}
async function syncShop(){
 try{render(await api(endpoint))}catch(e){toast('无法连接店铺，请确认仍连接同一局域网。')}
}
async function ask(q){
 if(sending||!q.trim())return;
 sending=true;$('send').disabled=true;
 const btn=$('send');const old=btn.innerHTML;btn.textContent='…';
 try{
  const info=await api(endpoint+'/ask',{question:q.trim()});
  render(info.shop);
  $('question').value='';
  const el=document.createElement('details');el.open=true;el.className='reply';el.dataset.rev=info.revision;
  el.innerHTML=`<summary hidden>历史回答 V${info.revision}　已过期，点开查看</summary><div class="bubble from-you">${esc(q)}</div><div class="bubble from-shop">${esc(info.answer)}<div class="sources">${icon('check',14)} 本店 V${info.revision}　${info.references.map(esc).join(' / ')}</div></div>`;
  $('replies').appendChild(el);
  if($('replies').children.length>18)$('replies').firstElementChild.remove();
  $('replies').scrollTop=$('replies').scrollHeight;
  if(innerWidth<820)$('askForm').scrollIntoView({block:'end',behavior:'smooth'});
 }catch(e){toast(e.message.includes('fetch')?'无法连接店铺，请检查本地服务与网络。':e.message)}
 finally{btn.innerHTML=old;btn.disabled=false;sending=false}
}
$('askForm').addEventListener('submit',e=>{e.preventDefault();ask($('question').value)});
$('quick').addEventListener('click',e=>{const btn=e.target.closest('[data-q]');if(btn)ask(btn.dataset.q)});
$('askJump').onclick=()=>{$('consult').scrollIntoView({behavior:'smooth',block:'start'});$('question').focus({preventScroll:true})};
new IntersectionObserver(items=>{$('askJump').hidden=items[0].isIntersecting},{threshold:.36}).observe($('consult'));
window.addEventListener('focus',syncShop);
window.addEventListener('pageshow',e=>{if(e.persisted)syncShop()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncShop()});
syncShop();

