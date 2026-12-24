const tracks=[];
let left,right,loaded='',pendingKey='',epoch=0,revision=0,bridgeApi;
function desktopPair(i,j){
 if(i===a)return [left[j],left[j+tracks.length]];
 if(j===b)return [right[i],right[i+tracks.length]];
 throw Error('Selection has changed')
}
function desktopRender(){
 if(!tracks.length)return false;
 const key=epoch+'/'+a+'/'+b;
 if(key===loaded){pendingKey='';return true}
 if(key!==pendingKey){
  pendingKey=key;
  const unpack=s=>new Float32Array(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);
  bridgeApi.compare(a,b).then(([x,y])=>{
   if(key!==epoch+'/'+a+'/'+b)return;
   left=unpack(x);right=y&&unpack(y);
   loaded=key;pendingKey='';render();window.desktopReady=true
  }).catch(problem)
 }
 return false
}
function problem(e){
 pendingKey='';
 $('progress').textContent=String(e);
 if(!$('library').open)$('library').showModal()
}
async function reloadCatalog(){
 const current=tracks[a]?.url,goal=tracks[b]?.url;
 const list=await bridgeApi.catalog();
 audio.pause();playing=null;pending=null;positions.clear();historyA=[];
 tracks.length=0;for(const t of list)tracks.push(t);
 epoch++;
 a=Math.max(0,tracks.findIndex(t=>t.url===current));
 b=tracks.findIndex(t=>t.url===goal);
 if(b<0||b===a)b=null;
 threshold=lift=0;
 document.body.classList.toggle('empty',!tracks.length);
 $('count').textContent=tracks.length+' tracks';
 $('query').disabled=!tracks.length;
 if(!tracks.length){
  $('list').replaceChildren();
  window.desktopReady=true;
  if(!$('library').open)$('library').showModal()
 }else render()
}
let libraryItems=[],completed={};
function coverageLabel(count,total){
 const pct=total?Math.min(count===total?100:99,Math.round(100*count/total)):0;
 return count+' / '+total+' analyzed · '+pct+'%'
}
function showCoverage(){
 let count=0,total=0;
 for(const f of libraryItems){
  if(!f.online)continue;
  const done=Math.min(f.total,f.count+(completed[f.id]||0));
  $('folder-'+f.id).textContent=coverageLabel(done,f.total);
  if(f.active){count+=done;total+=f.total}
 }
 $('coverage').textContent=total?coverageLabel(count,total):hasFolders?'No MP3s in selected folders':'Select a folder to get started';
 $('coverageBar').value=total?100*count/total:0
}
async function folders(){
 libraryItems=await bridgeApi.folders();
 completed={};
 hasFolders=libraryItems.some(f=>f.active&&f.online);
 $('folders').replaceChildren();
 for(const f of libraryItems){
  const div=cell($('folders'),'','','folder');
  const label=document.createElement('label');
  const box=document.createElement('input');box.type='checkbox';box.checked=f.active;
  label.append(box,' '+f.path);
  const info=document.createElement('small');info.id='folder-'+f.id;
  label.append(info);div.append(label);
  box.onchange=()=>editFolder('toggle',f.id);
  if(!f.online){
   info.textContent='Folder unavailable';
   const locate=document.createElement('button');locate.textContent='Locate folder';
   locate.title='Find the same tracks after moving this folder';
   locate.onclick=()=>editFolder('move',f.id);
   div.append(locate)
  }
  const btn=document.createElement('button');
  btn.className='trash';btn.title='Remove from library · '+f.path;btn.setAttribute('aria-label',btn.title);
  btn.innerHTML='<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" fill="none"><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/></svg>';
  btn.onclick=()=>{if(confirm('Remove '+f.path+' and its saved analysis from Selecta? Your MP3s will stay on disk.'))editFolder('remove',f.id)};
  div.append(btn)
 }
 showCoverage()
}
async function editFolder(action,id=null){
 try{
  $('progress').textContent=action==='move'?'Choose a folder to verify its tracks…':'Updating folders…';
  if(await bridgeApi.folder(action,id))await reloadCatalog();
  await folders();paintDevice();$('progress').textContent=''
 }catch(e){problem(e)}
}
let hw=null,busy=false,hasFolders=false,preferGPU=true,failure=false,checking=false;
function paintDevice(){
 const enabled=!!hw?.gpu&&preferGPU;
 const ready=!!hw?.models&&(enabled?hw.cuda:hw.cpu);
 $('accelerate').checked=enabled;
 $('accelerate').disabled=busy||!hw?.gpu||checking;
 $('devicePanel').classList.toggle('warn',!!hw&&(!enabled||failure||!ready));
 $('hardware').textContent=enabled?hw.gpu:hw?'CPU · slower':'Detecting device…';
 $('deviceHint').textContent=hw&&!hw.models?'Missing models. Extract the ZIP again.':
  hw&&!enabled?(hw.gpu?'GPU acceleration is off. CPU analysis may take hours.':'No NVIDIA GPU detected. CPU analysis may take hours.'):'';
 $('refreshDevice').hidden=busy||!hw||(ready&&!failure);
 $('setupGpu').hidden=!hw||(ready&&!failure)||busy||!hw.models;
 $('setupGpu').textContent=enabled?'Set up GPU':'Set up CPU';
 $('analyze').hidden=busy||!!hw&&!ready;
 $('analyze').disabled=!ready||!libraryItems.some(f=>f.active&&f.total)||checking;
 $('refreshDevice').disabled=busy||checking;
 $('addFolder').disabled=busy;
 $('folders').querySelectorAll('button,input').forEach(el=>el.disabled=busy)
}
async function inspect(){
 if(busy||checking)return;
 $('progress').textContent='';
 checking=true;failure=false;paintDevice();
 try{hw=await bridgeApi.devices()}
 finally{checking=false;paintDevice()}
}
async function poll(){
 const s=await bridgeApi.status();
 busy=s.busy;failure=s.failure;
 completed=s.completed||{};
 if(busy)showCoverage();
 $('manage').textContent=busy?(s.total?s.done+' / '+s.total:'Analyzing…'):'Library';
 $('progress').textContent=s.message;
 $('bar').hidden=$('cancel').hidden=!busy;
 if(s.total){$('bar').max=s.total;$('bar').value=s.done}
 else $('bar').removeAttribute('value');
 if(s.revision!==revision){revision=s.revision;await folders();await reloadCatalog()}
 paintDevice();
 if(busy)setTimeout(()=>poll().catch(problem),750)
}
async function startJob(){
 if(busy||checking)return;
 busy=true;paintDevice();
 try{
  await folders();paintDevice();
  await bridgeApi.start('scan',!$('accelerate').checked);
  await poll()
 }catch(e){busy=false;paintDevice();problem(e)}
}
window.addEventListener('pywebviewready',async()=>{
 bridgeApi=window.pywebview.api;
 $('manage').onclick=async()=>{
  $('library').showModal();
  if(busy)return;
  try{await folders();paintDevice();if(!hw||(!hw.cuda&&!hw.cpu))await inspect()}catch(e){problem(e)}
 };
 $('accelerate').onchange=()=>{
  preferGPU=$('accelerate').checked;failure=false;$('progress').textContent='';paintDevice()
 };
 $('addFolder').onclick=()=>editFolder('add');
 $('analyze').onclick=startJob;
 $('database').onclick=()=>bridgeApi.reveal_database().catch(problem);
 $('refreshDevice').onclick=()=>inspect().catch(problem);
 $('setupGpu').onclick=()=>{
  $('progress').textContent='Click Check again when setup finishes.';
  $('refreshDevice').hidden=false;
  bridgeApi.setup(!$('accelerate').checked).catch(problem)
 };
 $('cancel').onclick=()=>bridgeApi.cancel();
 try{await folders();await reloadCatalog();if(!tracks.length)await inspect()}catch(e){problem(e)}
})
