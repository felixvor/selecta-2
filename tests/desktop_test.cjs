const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true,args:['--mute-audio','--disable-background-networking']});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.setDefaultTimeout(5000);
  await page.goto(pathToFileURL(path.resolve('local/ui/desktop.html')).href);
  await page.evaluate(()=>{
   window.testHw={gpu:'',cuda:false,cpu:false,wsl:false,models:true};
   window.pywebview={api:{catalog:async()=>[],folders:async()=>[],devices:async()=>testHw}};
   window.dispatchEvent(new Event('pywebviewready'))
  });
  const gpu=page.locator('#accelerate');
  await page.waitForFunction(()=>window.desktopReady&&hw!==null);
  assert(await gpu.isDisabled()&&!(await gpu.isChecked()));
  assert.equal(await page.textContent('#setupGpu'),'Set up CPU');
  await page.evaluate(async()=>{
   window.testHw={gpu:'NVIDIA GeForce RTX 3080',cuda:true,cpu:true,wsl:true,models:true};
   window.pywebview.api.folders=async()=>[{id:1,path:'D:/Music/Crates',active:true,count:1322,total:1500,online:true}];
   await folders();await inspect()
  });
  assert(await gpu.isChecked()&&await page.locator('#analyze').isEnabled());
  assert.equal(await page.textContent('#hardware'),'NVIDIA GeForce RTX 3080');
  assert.equal(await page.textContent('#deviceHint'),'');
  assert(!await page.isVisible('#refreshDevice'));
  assert.equal(await page.textContent('#coverage'),'1322 / 1500 analyzed · 88%');
  assert.equal(await page.locator('.trash').count(),1);
  assert.equal(await page.locator('#folders button').count(),1);
  assert.doesNotMatch(await page.innerText('#library'),/Float32|WSL|MuQ|Discogs|Ubuntu/);
  assert.equal(await page.locator('#fullScan,#repair,#checkGpu,details').count(),0);
  await page.screenshot({path:'local/library-ui.png'});
  await gpu.uncheck();
  assert.match(await page.textContent('#deviceHint'),/is off/);
  assert.deepEqual(errors,[]);
  console.log('Library OK')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
