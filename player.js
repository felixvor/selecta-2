const audio=new Audio();
const meta=i=>tracks[i].url?tracks[i]:media.get(tracks[i].name)||{};
const clock=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');
const positions=new Map();
let playing=null,pending=null,offset=0,failed=false,frame;

function addTrack(parent,i){
 const title=tracks[i].name,[artist,...parts]=title.split(' - ');
 const button=document.createElement('button');
 button.dataset.id=i;button.onclick=()=>preview(i);
 if(meta(i).art){
  const img=new Image();img.src=meta(i).art;img.alt='';button.append(img)
 }
 cell(button,'▶');
 const name=document.createElement('div');name.className='name';
 const line=cell(name,'',title,'line');
 cell(line,parts.join(' - ')||artist,title);
 if(parts.length)cell(line,artist,artist,'artist');
 cell(line,'','','time');
 const wave=document.createElement('canvas');
 wave.samples=atob(meta(i).wave||'');
 wave.tabIndex=0;
 wave.setAttribute('role','slider');wave.setAttribute('aria-label','Preview · '+title);
 wave.onpointerdown=e=>{
  if(e.button!==0)return;
  wave.setPointerCapture(e.pointerId);
  preview(i,e.offsetX/wave.clientWidth)
 };
 wave.onpointermove=e=>{
  const fraction=Math.max(0,Math.min(1,e.offsetX/wave.clientWidth));
  document.body.style.setProperty('--cursor',fraction*100+'%');
  if(wave.hasPointerCapture(e.pointerId))preview(i,fraction)
 };
 wave.onpointerleave=wave.onpointercancel=()=>document.body.style.removeProperty('--cursor');
 wave.onkeydown=e=>{
  if(e.key==='Enter'){e.preventDefault();parent.querySelector('.take')?.click();return}
  if(e.code==='Space'){e.preventDefault();preview(i)}
  if(['ArrowLeft','ArrowRight'].includes(e.key)){
   e.preventDefault();
   const pos=positions.get(i);
   const seconds=e.key==='ArrowRight'?10:-10;
   if(pos?.duration)preview(i,pos.fraction+seconds/pos.duration);
   else preview(i,0,seconds)
  }
 };
 name.append(wave);parent.prepend(button,name)
}

function draw(button){
 const i=+button.dataset.id,on=i===playing,live=on&&!audio.paused;
 const parent=button.parentNode,wave=parent.querySelector('canvas');
 const pos=positions.get(i),fraction=pos?.fraction||0;
 const d=devicePixelRatio,W=wave.clientWidth,H=wave.clientHeight;
 const g=wave.getContext('2d');
 if(wave.width!==Math.round(W*d)||wave.height!==Math.round(H*d)){
  wave.width=Math.round(W*d);wave.height=Math.round(H*d)
 }
 g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,W,H);
 const samples=wave.samples;
 for(let x=0;x<W;x+=3){
  const v=samples.charCodeAt(Math.floor(x/W*samples.length))||0,h=Math.max(2,H*v/255);
  g.fillStyle=x<fraction*W?'#76efbf':on?'#86b4c6':parent.id==='current'?'#65b79e':'#647787';
  g.fillRect(x,(H-h)/2,2,h)
 }
 if(pos){
  g.fillStyle='#fff';g.fillRect(fraction*(W-2),0,2,H)
 }
 const pct=Math.round(fraction*100);
 if(wave.getAttribute('aria-valuenow')!==String(pct))wave.setAttribute('aria-valuenow',pct);
 const time=parent.querySelector('.time');
 const display=on&&failed?'Audio unavailable':live&&pos?.duration?clock(fraction*pos.duration)+' / '+clock(pos.duration):'';
 if(time.textContent!==display)time.textContent=display;
 if(button.dataset.live===String(live))return;
 button.dataset.live=live;
 parent.classList.toggle('playing',live);
 button.lastChild.textContent=live?'Ⅱ':'▶';
 button.title=(live?'Pause':'Preview')+' · '+tracks[i].name;
 button.setAttribute('aria-label',button.title)
}

function savePosition(){
 if(playing!==null&&pending===null&&audio.duration){
  positions.set(playing,{fraction:audio.ended?0:audio.currentTime/audio.duration,duration:audio.duration})
 }
}
function tick(){
 cancelAnimationFrame(frame);
 savePosition();
 const buttons=document.querySelectorAll('[data-id="'+playing+'"]');
 buttons.forEach(draw);
 if(!audio.paused&&buttons.length)frame=requestAnimationFrame(tick)
}
function refreshPlayers(){
 document.body.style.removeProperty('--cursor');
 const main=document.querySelector('main');
 if($('decks'))$('decks').style.paddingRight=(main.offsetWidth-main.clientWidth)+'px';
 // Stop a preview that no longer has a visible control after reranking.
 if(playing!==null&&!document.querySelector('[data-id="'+playing+'"]')){
  savePosition();pending=null;playing=null;audio.pause()
 }
 document.querySelectorAll('[data-id]').forEach(draw);
 tick()
}
function startPreview(){
 const id=playing;
 if(pending!==null&&audio.duration){
  audio.currentTime=Math.max(0,Math.min(audio.duration,audio.duration*pending+offset));pending=null
 }
 audio.play().catch(e=>{
  if(id===playing&&e.name!=='AbortError'){failed=true;tick()}
 })
}
function preview(i,fraction,seconds=0){
 const seek=fraction!==undefined;
 if(playing===i&&!failed&&!seek&&(!audio.paused||pending!==null)){
  pending=null;audio.pause();tick();return
 }
 const reload=playing!==i||failed;
 if(reload){
  savePosition();audio.pause();
  const old=document.querySelectorAll('[data-id="'+playing+'"]');
  playing=i;failed=false;
  old.forEach(draw);
  audio.src=tracks[i].url||baseAudio+encodeURIComponent(tracks[i].name+'.mp3');
  audio.load()
 }
 if(seek||reload){
  offset=seconds;
  pending=Math.max(0,Math.min(.99999,fraction??positions.get(i)?.fraction??0));
  positions.set(i,{...positions.get(i),fraction:pending})
 }
 if(audio.readyState>=1)startPreview();
 tick()
}
audio.onloadedmetadata=()=>{if(pending!==null)startPreview()};
audio.onerror=()=>{failed=true;pending=null;tick()};
audio.onended=audio.onplay=audio.onpause=audio.onseeked=tick;
audio.volume=+$('volume').value;$('volume').oninput=e=>audio.volume=+e.target.value;
window.addEventListener('resize',refreshPlayers);
render();
