// Renders the README screenshots from the real UI with a fictional library.
// Run `python build_windows.py --ui` first.
const {chromium}=require('playwright-core');
const path=require('node:path'),{pathToFileURL}=require('node:url');

(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 const page=await browser.newPage({viewport:{width:1360,height:820}});
 await page.goto(pathToFileURL(path.resolve('local/ui/desktop.html')).href);
 await page.evaluate(()=>{
  let seed=7;
  const rnd=()=>(seed=(seed*48271)%2147483647)/2147483647;
  const names=['Mira Solvent - Tidal Memory','Oskar Vale - Night Ferry','Pale Circuit - Soft Machines',
   'Juno Harbor - Low Orbit','Kessa - Glasshouse','Northbound Relay - Signal Path','Ada Fenn - Copper Sky',
   'The Quiet Division - Halflight','Rui Cardoso - Maré Alta','Vanta Bloom - Pollen','Sable Unit - Freight',
   'Ilse Morrow - Paper Lanterns','Deep Parcel - Undertow','Noor Atlas - Meridian','Cold Harvest - Rye',
   'Lumen Drift - Afterimage','Teo Kallas - Basement Weather','Orla Quinn - Static Garden'];
  const keys=['8m','9m','7m','8d','10m','3m'];
  const art=i=>{
   const h=(i*67)%360;
   return 'data:image/svg+xml,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128"><rect width="128" height="128" fill="hsl(${h},45%,28%)"/><circle cx="${30+i*13%70}" cy="${40+i*29%60}" r="${28+i%4*9}" fill="hsl(${(h+50)%360},65%,62%)"/></svg>`);
  };
  const catalog=names.map((name,i)=>{
   const wave=Array.from({length:960},(_,x)=>{
    const part=x<120||x>860?.35:x>430&&x<520?.45:1;
    return String.fromCharCode(Math.round(255*part*(.45+.55*rnd())))
   }).join('');
   return {name,uid:String(i),url:'file:///demo/'+i+'.mp3',art:art(i),wave:btoa(wave),
    bpm:i?120+Math.round(rnd()*10):124,key:i?keys[Math.floor(rnd()*keys.length)]:'8m',est:i%7===3,
    energy:i?.42+rnd()*.3:.55,release:(2022+i%5)+'-0'+(1+i%9)}
  });
  const pack=i=>{
   const x=new Float32Array(catalog.length*2);
   for(let k=0;k<x.length;k++){
    const j=k%catalog.length,group=k<catalog.length?17:31;
    x[k]=j===i?1:.35+.62*((Math.sin((i+1)*(j+1)*group)+1)/2)
   }
   return btoa(String.fromCharCode(...new Uint8Array(x.buffer)))
  };
  window.pywebview={api:{
   catalog:async()=>catalog,folders:async()=>[{id:1,path:'D:\\Music\\Crates',active:true,count:18,total:18,online:true}],
   devices:async()=>({gpu:'NVIDIA GeForce RTX 3080',cuda:true,cpu:true,wsl:true,models:true}),
   compare:async(i,j)=>[pack(i),j===null?null:pack(j)],status:async()=>({busy:false,revision:0})}};
  window.dispatchEvent(new Event('pywebviewready'))
 });
 await page.waitForFunction(()=>window.desktopReady&&document.querySelector('#list .row'));
 const shot=async name=>{await page.waitForTimeout(300);await page.screenshot({path:`docs/${name}.png`})};
 await shot('ranking');
 await page.evaluate(()=>{b=5;step=0;render()});
 await page.waitForFunction(()=>!document.querySelector('#route').hidden&&document.querySelector('#list .row.bridge'));
 await shot('transition');
 await page.evaluate(()=>{b=null;render()});
 await page.click('#manage');
 await page.waitForFunction(()=>document.querySelector('#coverage').textContent&&hw);
 await shot('library');
 await browser.close();
})().catch(e=>{console.error(e);process.exitCode=1});
