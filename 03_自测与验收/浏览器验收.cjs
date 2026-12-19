'use strict';
/*
 Browser regression test, all edits use an isolated SQLite file. Never modifies port 19030.
 Optional gallery screenshot from a read-only pass against the running demo (GALLERY_PORT).
 Requires Playwright + Edge, and zxing-cpp + Pillow on this test runner only.
*/
const fs=require('node:fs'), path=require('node:path'), os=require('node:os'), assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {spawn,spawnSync}=require('node:child_process');
const py=process.env.OPC_PYTHON||'python', root=path.resolve(__dirname,'..');
const source=path.join(root,'01_项目源码'), port=Number(process.env.TEST_PORT||19330);
assert(port>=1024&&![8030,18030,19030,19130,19230].includes(port));
const local=`http://127.0.0.1:${port}`;
const dst=path.resolve(process.env.RESULTS_DIR||fs.mkdtempSync(path.join(os.tmpdir(),'market30-evidence-')));
const database=fs.mkdtempSync(path.join(os.tmpdir(),'market30-isolated-'));
fs.mkdirSync(dst,{recursive:true});
const pictures=['01_三句话输入与计时','02_商品卡核对与编辑','03_手机顾客页','04_改价后的本店问答','05_五家样例与扫码分享'];
const evidence={browser:'',screen:'1360×960、412×915 CSS px；手机为浏览器视口模拟',scenario:'从空白开店，顾客通过页面显示二维码解码得到的网址访问，改价后回到原会话',checks:[],samples:[]};
function time(){return new Date(Date.now()+8*3600e3).toISOString().slice(0,-1)+'+08:00'}
const check=(ok,fact)=>{assert.ok(ok,fact);evidence.checks.push(fact)};
const startServer=()=>spawn(py,['-B','server.py','--port',String(port),'--data-dir',database,'--no-model'],{cwd:source,windowsHide:true,stdio:['ignore','pipe','pipe']});
async function ready(proc){
  let log='';
  for(const x of [proc.stderr,proc.stdout])x.on('data',b=>log+=b.toString());
  for(let i=0;i<70;i++){
    if(proc.exitCode!==null)throw Error('隔离服务未启动 '+log);
    try{const res=await fetch(local+'/api/health');if(res.ok){await new Promise(r=>setTimeout(r,180));if(proc.exitCode===null)return}}catch{}
    await new Promise(r=>setTimeout(r,100));
  }
  throw Error('隔离服务超时 '+log);
}
const faults=[];
async function page(b,width=1360,height=960,dpr=1){
 const c=await b.newContext({viewport:{width,height},deviceScaleFactor:dpr,locale:'zh-CN',timezoneId:'Asia/Shanghai',reducedMotion:'reduce',isMobile:width<=500,hasTouch:width<=500});
 const p=await c.newPage();
 p.on('pageerror',e=>faults.push(e.message));
 p.setDefaultTimeout(12000);
 return p;
}
async function loaded(p){
 await p.evaluate(()=>Promise.all([...document.images].filter(i=>!!i.getBoundingClientRect().height||!!i.offsetWidth).map(i=>i.decode())));
 await p.evaluate(()=>document.fonts.ready);
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'窄屏不可出现横向滚动');
}
async function snap(p,index){
 await loaded(p);
 await p.screenshot({path:path.join(dst,pictures[index-1]+'.png'),fullPage:true,animations:'disabled'});
}
async function decode(p,sel){
 const img=p.locator(sel);await img.evaluate(x=>x.decode());
 const raw=await img.screenshot({animations:'disabled'});
 const proc=spawnSync(py,['-B',path.join(__dirname,'读码.py')],{input:raw,windowsHide:true});
 if(proc.status!==0)throw Error(proc.stderr.toString());
 const url=proc.stdout.toString().trim();
 assert.ok(/^http:\/\/(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)/.test(url),'二维码必须使用局域网地址');
 return url;
}
async function customer(browser,url,width=412,height=915,dpr=2){
 const p=await page(browser,width,height,dpr);
 await p.goto(url,{waitUntil:'domcontentloaded'});
 await p.locator('#guestShop .store-sign h1').waitFor();
 await p.locator('#quick button').first().waitFor();
 await loaded(p);
 assert.equal(await p.locator('#publish,#story,#editSelected').count(),0);
 return p;
}
async function ask(p,q){
 const res=p.waitForResponse(r=>r.url().endsWith('/ask')&&r.request().method()==='POST');
 await p.fill('#question',q);
 await p.click('#send');
 const raw=await res;assert.equal(raw.status(),200);
 const answer=await raw.json();
 await p.waitForFunction(value=>document.querySelector('#replies .reply:last-child .from-shop')?.innerText.includes(value),answer.answer);
 assert.equal(await p.locator('#replies .reply:last-child').getAttribute('data-rev'),String(answer.revision));
 return answer.answer;
}
async function close(p){await p.context().close()}
(async()=>{
 let browser,proc;
 try{
  proc=startServer();await ready(proc);
  browser=await chromium.launch({headless:true,channel:'msedge',args:['--no-proxy-server']});
  evidence.browser='Microsoft Edge '+browser.version();
  const owner=await page(browser);
  await owner.goto(local);await owner.waitForSelector('.tinyshop');
  check(await owner.locator('.tinyshop').count()===5,'空白实例自动初始化五家样例');
  const original='我的摊位叫江岸来信，卖手绘明信片。\n单张 8 元，三张 20 元。\n只接受现场自取。';
  evidence.input=original;
  const begin=Date.now();evidence.started=time();
  await owner.click('#resetInput');
  await owner.locator('#story').pressSequentially(original,{delay:70});
  await owner.waitForFunction(()=>document.querySelector('#previewArea h1')?.textContent==='江岸来信'&&document.querySelector('#previewArea .packs')?.textContent.includes('20')&&document.querySelector('#previewArea .logistics')?.textContent.includes('只接受现场自取'));
  await snap(owner,1);
  await owner.click('#generate');await owner.waitForSelector('#publish');
  const packSelector='[data-path="products.0.bundles.0.price"]';
  check(await owner.inputValue('[data-path="name"]')==='江岸来信'&&await owner.inputValue('[data-path="products.0.price"]')==='8'&&await owner.inputValue(packSelector)==='20','自然语言生成店名、单价 8 元和 3 张 20 元');
  check((await owner.innerText('#missing')).includes('位置')&&(await owner.innerText('#missing')).includes('时间'),'缺失位置和时间有提示');
  await owner.focus(packSelector);await snap(owner,2);
  const publication=owner.waitForResponse(r=>r.url()===local+'/api/checked');
  await owner.click('#publish');await owner.waitForSelector('#editDone');
  const posted=await (await publication).json();
  const decoded=await decode(owner,'#done .qrcode img');
  assert.equal(decoded,posted.shareUrl);
  const buyer=await customer(browser,decoded);
  evidence.opened=time();evidence.totalMs=Date.now()-begin;
  evidence.server={startedAt:posted.startedAt,publishedAt:posted.publishedAt,verifiedAt:posted.verifiedAt,elapsedMs:posted.elapsedMs};
  evidence.qr={privateIPv4:true,decodedVia:'从实际显示的 PNG 图像读码',port,path:new URL(decoded).pathname};
  check(evidence.totalMs<600000,'自动输入至二维码解码后新会话加载 < 10 分钟，不含实机扫码');
  check((await buyer.innerText('#guestShop h1'))==='江岸来信','二维码在独立会话打开正确顾客页');
  await snap(buyer,3);
  const question='三张多少钱，能寄到外地吗？';
  const old=await ask(buyer,question);
  check(old.includes('20 元')&&old.includes('自取')&&old.includes('不支持寄送'),'原顾客会话先答 20 元，仅现场自取');
  await owner.click('#editDone');await owner.fill(packSelector,'22');
  const unfinished=await ask(buyer,question);
  check(unfinished.includes('20 元')&&!unfinished.includes('22 元'),'未确认改价时，顾客仍读取 V1');
  await owner.click('#publish');await owner.waitForSelector('#editDone');
  const again=await decode(owner,'#done .qrcode img');
  check(decoded===again,'重新发布后旧二维码地址不变');
  const latest=await ask(buyer,question);
  check(latest.includes('22 元')&&!latest.includes('20 元')&&latest.includes('不支持寄送'),'未刷新旧会话读取 22 元，寄送条件不变');
  check((await buyer.innerText('#guestShop .packs')).includes('22')&&await buyer.locator('.reply.past').count()===2,'旧回答标作过期且商品卡同步更新');
  const againBuyer=await customer(browser,decoded,1360,900,1);
  const renewed=await ask(againBuyer,question);
  check(latest===renewed,'原码另开新会话读取相同的 V2 答案');
  const unknown=await ask(againBuyer,'库存还剩多少？');
  const other=await ask(againBuyer,'隔壁店的价格呢？');
  check(unknown.includes('还没说明')&&other.includes('无法核实'),'未编库存，未串店');
  evidence.qa={question,old,unfinished,latest,renewed,unknown,other};
  await snap(againBuyer,4);
  const lan=new URL(decoded).origin;
  for(const [endpoint,options] of [['/',{}],['/api/shops',{}],['/api/publish',{method:'POST',headers:{'content-type':'application/json'},body:'{}'}],['/owner.js',{}]]){
   const res=await fetch(lan+endpoint,options);check(res.status===403,'局域网拦截管理入口 '+endpoint+'，HTTP 403');
  }
  await owner.click('#seeBook');await owner.waitForSelector('#editSelected');
  for(const sample of JSON.parse(fs.readFileSync(path.join(root,'02_数据与素材','五家样例店.json'),'utf8'))){
   await owner.click('[data-book="'+sample.id+'"]');
   const url=await decode(owner,'#selectedStore img');
   const narrow=await customer(browser,url,375,812,1);
   const product=sample.products[0];
   const price=await ask(narrow,product.name+'怎么卖？');
   const place=await ask(narrow,'摊位在哪里？');
   const unknownProduct=await ask(narrow,'有咖啡豆吗？多少钱？');
   const cross=await ask(narrow,'隔壁摊多少钱？');
   const valid=price.includes(product.price+' 元')&&place.includes(sample.location)&&unknownProduct.includes('没有这项')&&cross.includes('无法核实');
   check(valid,sample.name+'逐店解码、顾客访问、价格、地点、未知商品与跨店隔离');
   evidence.samples.push({shop:sample.name,path:new URL(url).pathname,price,place,unknownProduct,cross});
   if(sample.id==='leaf'||sample.id==='paper'){
     const shared=await ask(narrow,'手绘明信片三张多少钱？');
     check(shared.includes((sample.id==='leaf'?'32':'20')+' 元'),sample.name+'的同名商品读取本店组合价格');
   }
   await close(narrow);
  }
  const before=await (await fetch(local+'/api/shops')).json();
  await owner.click('#restore');await owner.click('#doRestore');
  await owner.waitForFunction(()=>document.getElementById('toast').innerText.includes('已恢复'));
  const after=await (await fetch(local+'/api/shops')).json();
  assert.deepEqual(before.shops.filter(s=>!s.demo),after.shops.filter(s=>!s.demo));
  check(after.shops.length===6,'恢复五家样例后，新建店及其版本不变');
  const gallery=await page(browser,1360,888);
  await gallery.goto((process.env.GALLERY_PORT?'http://127.0.0.1:'+Number(process.env.GALLERY_PORT):local)+'/#shops');
  await gallery.waitForSelector('#selectedStore img');
  await gallery.click('[data-book="paper"]');
  const visible=await decode(gallery,'#selectedStore img');
  const sample=await customer(browser,visible,320,740,1);
  check((await sample.innerText('#guestShop h1'))==='江风纸铺','店铺簿中的分享码可打开，320 像素宽无横向滚动');
  await snap(gallery,5);
  const phone=await page(browser,360,800);
  await phone.goto(local);await phone.waitForSelector('.tinyshop');
  await phone.fill('#story','我的店叫溪边茶摊，卖冷泡茶。每杯十五元，两杯二十八元。现场自提，周六13:00到17:00。');
  await phone.click('#generate');await phone.waitForSelector('#publish');await loaded(phone);
  check(await phone.inputValue(packSelector)==='28','360 像素宽新开店，中文金额可提取');
  await phone.click('#publish');await phone.waitForSelector('#done img');await loaded(phone);
  const nextShop=await decode(phone,'#done img');
  const nextBuyer=await customer(browser,nextShop,360,800,1);
  check((await ask(nextBuyer,'两杯多少钱？')).includes('28 元'),'360 像素宽可完成发布、扫码链接和问答');
  check(!faults.length,'浏览器运行无 JS 异常');
  evidence.finish=time();
  evidence.exclusions=['真人口述和手工校对时间','第二台设备实扫','公网及现场网络','在线模型回复','正式验收得分'];
  fs.writeFileSync(path.join(dst,'浏览器实测.json'),JSON.stringify(evidence,null,2)+'\n');
  console.log(JSON.stringify({browser:evidence.browser,complete:evidence.checks.length,totalMs:evidence.totalMs,sampleCount:evidence.samples.length}));
 }catch(err){console.error(err);process.exitCode=1}
 finally{
  if(browser)await browser.close();
  if(proc&&proc.exitCode===null)proc.kill();
 }
})();

