const $=id=>document.getElementById(id);
let a=0,b=null,w=defaults.slice(),historyA=[],active=0,rows=[];
const sameAudio=(i,j)=>i===j||Boolean(tracks[i].uid&&tracks[i].uid===tracks[j].uid);
function uniqueCandidates(candidates){
 const seen=new Set([tracks[a].uid,tracks[b]?.uid].filter(Boolean));
 return candidates.filter(r=>{
  const id=tracks[r.i].uid;
  if(!id)return true;
  if(seen.has(id))return false;
  seen.add(id);return true
 });
}
let step=0,lift=0,threshold=0,visible=[],direct=null;
const remember=(k,value)=>{try{localStorage.setItem('selecta2.busch.'+k,JSON.stringify(value))}catch{$('status').textContent='Browser storage is disabled'}};
function readWeights(k,fallback){
 try{
  const v=JSON.parse(localStorage.getItem('selecta2.busch.'+k));
  if(Array.isArray(v)&&v.length===6&&v.some(Boolean)&&v.every(x=>Number.isInteger(x)&&x>=0&&x<=10))return v
 }catch{}
 return fallback.slice()
}
w=readWeights('weights',readWeights('default',defaults));
$('guide').onclick=()=>$('tips').showModal();
const help=[
 'Sound matches tone and production, including how the end of one track fits the start of the next.',
 'Groove matches repeating rhythmic accents in the bass, mids and highs.',
 'BPM favors a similar tempo. The number below shows the difference from the current track.',
 'Key favors nearby keys on the circle of fifths. A tilde (~) marks an estimate.',
 'Energy favors similar intensity (0–100). The energy filter sets a hard limit even when this weight is zero.',
 'Release favors recent tracks. Its score halves every 540 days. Unknown dates get half credit.'
];
$('defaults').onclick=()=>{w=defaults.slice();active=0;$('status').textContent='Default ranking restored.';render()};
if(!$('library'))$('count').textContent=tracks.length+' tracks';
function choose(i){
 if(i===a)return;
 historyA.push([a,b,step,threshold,lift]);a=i;threshold=lift=0;
 if(b!==null&&sameAudio(a,b))b=null;
 render()
}
const query=$('query'),results=$('results');
let selected=0;
function closeSearch(){
 $('matches').hidden=true;
 query.setAttribute('aria-expanded','false');
 query.value='';query.blur()
}
function selectResult(index){
 results.children[selected]?.classList.remove('selected');
 selected=Math.max(0,Math.min(index,results.childElementCount-1));
 const item=results.children[selected];
 item?.classList.add('selected');
 item?.scrollIntoView({block:'nearest'})
}
function findTracks(){
 const terms=query.value.toLowerCase().trim().split(/\s+/);
 results.replaceChildren();
 $('matches').hidden=!terms[0];
 query.setAttribute('aria-expanded',!!terms[0]);
 if(!terms[0])return;
 for(const [i,t] of tracks.entries()){
  if(!terms.every(q=>t.name.toLowerCase().includes(q)))continue;
  const item=cell(results,'','','hit');
  const jump=document.createElement('button'),goal=document.createElement('button');
  jump.textContent=t.name;
  jump.onclick=()=>{closeSearch();choose(i)};
  goal.textContent='Set destination';goal.disabled=sameAudio(i,a);
  goal.onclick=()=>{closeSearch();b=i;step=0;render()};
  item.append(jump,goal);
  if(results.childElementCount===60)break
 }
 if(!results.childElementCount)results.textContent='No matches';
 selectResult(0)
}
query.oninput=findTracks;
query.onkeydown=e=>{
 if(e.key==='Escape'){e.preventDefault();e.stopPropagation();closeSearch()}
 if(e.key==='Enter'){
  e.preventDefault();results.children[selected]?.children[e.shiftKey?1:0].click()
 }
 if(['ArrowDown','ArrowUp'].includes(e.key)){
  e.preventDefault();
  if(!query.value){e.stopPropagation();query.blur();$('list').querySelector('.row')?.focus();return}
  selectResult(selected+(e.key==='ArrowDown'?1:-1))
 }
};
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#searchBox')&&!$('matches').hidden)closeSearch()});
$('searchBox').onfocusout=e=>{if(e.relatedTarget&&!$('searchBox').contains(e.relatedTarget))closeSearch()};
$('clear').onclick=()=>{b=null;render()};
$('back').onclick=()=>{if(historyA.length){[a,b,step,threshold,lift]=historyA.pop();render()}};
$('tune').onclick=()=>{
 $('panel').hidden=!$('panel').hidden;
 $('tune').setAttribute('aria-expanded',!$('panel').hidden);
 $('tune').textContent=$('panel').hidden?'Ranking':'Done'
};
function tempo(d){
 const x=tracks[a].bpm,values=[...new Set(tracks.map(t=>t.bpm))].sort((a,b)=>a-b);
 const cut=x+threshold;
 const next=d>0?values.find(n=>n>cut+.0001):values.reverse().find(n=>n<cut-.0001);
 if(next!==undefined)threshold=next-x;
 render();
}
$('slower').onclick=()=>tempo(-1);$('faster').onclick=()=>tempo(1);$('tempo').onclick=()=>{threshold=0;render()};
function shift(d){
 const current=energy(tracks[a]);
 const levels=[...new Set(tracks.map(energy))].sort((a,b)=>a-b);
 const index=levels.indexOf(current+lift);
 lift=(levels[index+d]??levels[index])-current;
 render()
}
$('up').onclick=()=>shift(1);$('down').onclick=()=>shift(-1);$('lift').onclick=()=>{lift=0;render()};
function selectable(row,button,i){
 button.className='take';
 button.replaceChildren(document.querySelector('header svg').cloneNode(true));
 button.title='Select · Enter · '+tracks[i].name;
 button.setAttribute('aria-label',button.title);
 button.onclick=e=>{if(e.detail<=1)choose(i)};
 row.ondblclick=e=>{if(!e.target.closest('button,canvas,input'))choose(i)};
 row.onkeydown=e=>{
  if(e.target===row&&e.key==='Enter'){e.preventDefault();choose(i)}
 }
}
function move(d){
 if(b===null||direct.l===null)return;
 step=Math.max(-4,Math.min(4,step+d));render();
}
$('towardA').onclick=()=>move(-1);
$('towardB').onclick=()=>move(1);
$('center').onclick=()=>move(-step);
$('priority').oninput=e=>move(+e.target.value-step);
function change(k,d){
 active=k;
 const old=w[k];w[k]=Math.max(0,Math.min(10,w[k]+d));
 if(!w.some(Boolean))w[k]=old;
 if($('panel').hidden)$('tune').click();
 render();
 $('status').textContent=help[k]
}
labels.forEach((s,k)=>{
 const el=document.createElement('div');el.className='weight';el.title=help[k];
 el.innerHTML='<small>'+s+'</small><div class="group"><button aria-label="'+s+' decrease">−</button><output></output><button aria-label="'+s+' increase">+</button></div>';
 el.onmouseenter=el.onfocusin=()=>$('status').textContent=help[k];
 el.querySelector('button').onclick=()=>change(k,-1);
 el.querySelector('button:last-child').onclick=()=>change(k,1);
 $('weights').append(el)
});
document.onkeydown=e=>{
 if($('tips').open||$('library')?.open||!tracks.length)return;
 if(e.ctrlKey&&e.key==='k'){e.preventDefault();query.select();query.focus();return}
 if(e.target===query||e.defaultPrevented)return;
 if(e.key==='Escape'&&!$('matches').hidden){closeSearch();return}
 if(!e.altKey&&!e.ctrlKey&&!e.metaKey&&e.target.tagName!=='INPUT'&&(e.key==='/'||/^\p{L}$/u.test(e.key))){
  e.preventDefault();query.focus();
  if(e.key!=='/'){query.value=e.key;findTracks()}
  return
 }
 if(e.key==='?'&&e.target.tagName!=='INPUT'){$('tips').showModal();return}
 if(!['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)&&!e.altKey&&!e.ctrlKey&&!e.metaKey){
  if(['ArrowUp','ArrowDown'].includes(e.key)){
   const all=[...document.querySelectorAll('#list .row')];
   if(b!==null)all.unshift($('route'));
   if(!all.length)return;
   e.preventDefault();
   const index=all.indexOf(document.activeElement.closest('#list .row,#route'));
   const next=all[Math.min(all.length-1,Math.max(0,index<0&&b!==null?1:index+(e.key==='ArrowDown'?1:-1)))];
   next.focus({preventScroll:true});next.scrollIntoView({block:'nearest'});return
  }
  if(e.code==='Space'&&e.target.matches('#list .row,#route')){e.preventDefault();preview(+e.target.firstChild.dataset.id);return}
 }
 if(e.code==='Space'&&e.target===document.body){e.preventDefault();preview(playing??a);return}
 if(e.target.matches('canvas')&&e.key!=='Escape')return;
 if((e.target.tagName==='INPUT'&&e.key!=='Escape')||e.ctrlKey||e.altKey)return;
 if(e.target.tagName==='SELECT')return;
 if(e.key===','||e.key==='.')tempo(e.key===','?-1:1);
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
  e.preventDefault();(b===null||e.shiftKey?shift:move)(e.key==='ArrowLeft'?-1:1);
 }
 if(e.key==='Escape'){
  if(!$('panel').hidden)$('tune').click();else if(b!==null)$('clear').click()
 }
 if(/^[1-6]$/.test(e.key))change(+e.key-1,0);
 if(['+','-'].includes(e.key)){e.preventDefault();change(active,e.key==='+'?1:-1)}
};
const fmtFit=x=>x==null?'–':x.toFixed(1);
const pitch=t=>(t.est?'~':'')+(t.key||'–');
const energy=t=>Math.round(t.energy*100);
const delta=n=>n>0?'+'+n:n<0?'−'+Math.abs(n):'±0';
function relation(x,y){
 const u=key(x.key),v=key(y.key);
 if(!u||!v)return 'unknown';
 const gap=Math.abs(u[0]-v[0]),d=Math.min(gap,12-gap);
 return !d?(u[1]===v[1]?'same':'relative'):d+' '+(d===1?'step':'steps')+(u[1]!==v[1]?'*':'')
}
function cell(parent,value,title='',cls=''){
 const el=document.createElement('div');el.textContent=value;el.title=title;el.className=cls;parent.append(el);return el
}
function metric(row,fit,text,detail,title,cls=''){
 const k=row.childElementCount-(b===null?3:5);
 if(!w[k])cls+=' off';
 const el=cell(row,text,title+' · '+(fit==null?'–':Math.round(fit*100)+'/100'),'metric '+cls);
 if(detail)el.append(Object.assign(document.createElement('small'),{textContent:detail}));
 if(fit!=null){
  el.style.setProperty('--fit',fit*100+'%');
  el.style.setProperty('--tone',fit>=.8?'#69e7b0':fit<.5?'#ffb56f':'#a6b9cf')
 }
}
function render(){
 if(typeof desktopRender==='function'&&!desktopRender())return;
 const oldFocus=document.activeElement?.classList.contains('row')?document.activeElement.firstChild.dataset.id:null;
 const route=b!==null,x=tracks[a];
 $('route').hidden=$('journey').hidden=!route;
 document.body.classList.toggle('routing',route);
 for(const [id,i,label] of [['current',a,'statsA'],['route',b,'statsB']]){
  const deck=$(id),t=tracks[i];
  deck.querySelectorAll('.name,[data-id]').forEach(node=>node.remove());
  if(!t)continue;
  addTrack(deck,i);
  $(label).textContent=t.bpm+' BPM   ·   '+pitch(t)+'   ·   Energy '+energy(t)
 }
 $('back').hidden=!historyA.length;
 remember('weights',w);
 const total=w.reduce((x,y)=>x+y);
 [...$('weights').children].forEach((el,k)=>{
  el.classList.toggle('active',active===k);
  el.querySelector('output').textContent=w[k];
  el.querySelector('button').disabled=!w[k]||total===1;
  el.querySelector('button:last-child').disabled=w[k]===10
 });
 const cut=x.bpm+threshold;
 $('tempo').textContent=threshold?(threshold>0?'≥ ':'≤ ')+Number(cut.toFixed(2))+' BPM':'Any BPM';
 const limit=energy(x)+lift;
 $('lift').textContent=lift?'Energy '+(lift>0?'≥ ':'≤ ')+limit:'Any energy';
 for(const id of ['lift','tempo']){
  const btn=$(id),on=id==='lift'?!!lift:!!threshold;
  btn.classList.toggle('filtered',on);
  btn.title=on?'Click to clear this filter':'Use − or + to filter'
 }
 $('down').disabled=!tracks.some(t=>energy(t)<limit);
 $('up').disabled=!tracks.some(t=>energy(t)>limit);
 rows=rank(a,b,w,Date.now(),route?step:0);
 direct=route?rows.find(r=>r.i===b):null;
 visible=uniqueCandidates(rows.filter(({i})=>{
  const t=tracks[i];
  return i!==b&&(!lift||(lift>0?energy(t)>=limit:energy(t)<=limit))&&
   (!threshold||(threshold>0?t.bpm>=cut-.0001:t.bpm<=cut+.0001))
 }));
 if(route){
  selectable($('route'),$('direct'),b);
  const p=priority(step),pct=n=>+(n*100).toFixed(3)+'%';
  $('priority').value=step;
  $('priority').disabled=$('center').disabled=direct.l===null;
  $('towardA').disabled=direct.l===null||step===-4;
  $('towardB').disabled=direct.l===null||step===4;
  $('towardA').textContent='← Start '+pct(1-p);
  $('towardB').textContent=pct(p)+' Destination →';
  $('priority').setAttribute('aria-valuetext','Start '+pct(1-p)+' · Destination '+pct(p));

 }
 const columns=$('columns'),list=$('list');
 columns.replaceChildren();list.replaceChildren();$('mainTitle').textContent=route?'Bridge tracks':'Next track';
 $('total').textContent=route&&direct.l===null?'Release only · no transition scores':visible.length?Math.min(40,visible.length)+' of '+visible.length:'No matches';
 columns.classList.toggle('bridge',route);
 cell(columns,'');cell(columns,'Track');cell(columns,'Score ↓','Weighted score out of 100. Both transitions count and release is included once.');
 if(route){
  cell(columns,'Start','Current track to suggestion, excluding release','left');
  cell(columns,'End','Suggestion to destination, excluding release','right')
 }
 labels.forEach((label,k)=>{
  const el=cell(columns,label,(route&&k<5?'Compared with the current track. ':'')+help[k]);
  el.tabIndex=0;
  cell(el,w[k]?Math.round(100*w[k]/total)+'%':'off')
 });
 cell(columns,'');
 if(!visible.length){
  const empty=cell(list,'No matches. ','','noMatches');
  if(lift||threshold){
   const reset=document.createElement('button');reset.textContent='Clear filters';
   reset.onclick=()=>{lift=threshold=0;render()};empty.append(reset)
  }else empty.append('Add more tracks to find a match.')
 }
 for(const [j,r] of visible.slice(0,40).entries()){
  const t=tracks[r.i],el=document.createElement('div');el.className=route?'row bridge':'row';el.tabIndex=0;
  addTrack(el,r.i);

  cell(el,fmtFit(r.score),'Rank '+(j+1),'score');
  if(route){
   cell(el,fmtFit(r.l),'Start → Track','left');
   cell(el,fmtFit(r.r),'Track → Destination','right')
  }
  const f=parts(a,r.i);
  metric(el,f[0],Math.round(f[0]*100),'','Sound match with current track');
  metric(el,f[1],Math.round(f[1]*100),'','Groove match with current track');
  metric(el,f[2],t.bpm,delta(+(t.bpm-x.bpm).toFixed(2)),'Tempo match with current track');
  metric(el,f[3],pitch(t),relation(x,t),'Key match with current track · steps on the circle of fifths · * major/minor change');
  metric(el,f[4],energy(t),delta(energy(t)-energy(x)),'Intensity match with current track');
  metric(el,r.why[5],t.release?.slice(0,4)||'–','',t.release||'Unknown date');
  const take=document.createElement('button');selectable(el,take,r.i);el.append(take);
  list.append(el)
 }
 refreshPlayers();
 $('list').parentNode.scrollTop=0;
 if(oldFocus!==null){
  const next=list.querySelector('[data-id="'+oldFocus+'"]')?.parentNode??list.firstElementChild;
  next?.focus()
 }
}
