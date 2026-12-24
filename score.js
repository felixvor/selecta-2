'use strict';
const defaults=[7,4,3,2,3,1], labels=['Sound','Groove','BPM','Key','Energy','Release'];
const DAY=86400000;
function fresh(s,now){
 if(!s)return .5;
 const t=Date.parse(s+(s.length===4?'-07-01':s.length===7?'-15':''));
 return !Number.isFinite(t)||t>now+31*DAY?.5:2**(-Math.max(0,now-t)/(540*DAY));
}
function key(s){
 const m=/^(1[0-2]|[1-9])([abmd])$/i.exec(s);
 if(!m){
  const note=/^([A-Ga-g])([#♯b♭]?)(m|min|minor|maj|major|M)?$/.exec((s??'').trim().replaceAll(' ',''));
  if(!note)return null;
  const minor=['m','min','minor'].includes(note[3]);
  const pc=({C:0,D:2,E:4,F:5,G:7,A:9,B:11})[note[1].toUpperCase()]+(/[#♯]/.test(note[2])?1:/[b♭]/.test(note[2])?-1:0);
  return [((pc+(minor?3:0)+12)*7)%12,minor]
 }
 return [(+m[1]+(/[ab]/i.test(m[2])?4:11))%12,/[am]/i.test(m[2])];
}
function harmony(x,y){
 const a=key(x.key),b=key(y.key);
 if(!a||!b)return .5;
 const gap=Math.abs(a[0]-b[0]),d=Math.min(gap,12-gap);
 const v=([1,.88,.62,.43,.28,.16,.08][d])*(a[1]===b[1]?1:.87);
 return .5+(v-.5)*(x.est||y.est?.65:1);
}
function parts(i,j){
 const x=tracks[i],y=tracks[j],idx=i*tracks.length+j;
 const pair=typeof desktopPair==='function'?desktopPair(i,j):null;
 const timbre=pair?pair[0]:(.8*sound.charCodeAt(idx)+.2*transition.charCodeAt(idx))/255;
 const tempo=2**(-((Math.log2(x.bpm/y.bpm)/.06)**2));
 const energy=2**(-(((x.energy-y.energy)/.10)**2));
 return [timbre,pair?pair[1]:rhythm.charCodeAt(idx)/255,tempo,harmony(x,y),energy];
}
// p is the share of the destination in the musical preference.
function priority(step){
 const tail=2**(-1-Math.min(4,Math.abs(step)));
 return step>0?1-tail:tail;
}
function bridgeFit(x,y,p){
 // At centre: 80% weaker and 20% stronger side. Moving the slider
 // never makes improving either leg harmful.
 return (1-p)*x+p*y-.6*Math.min(p,1-p)*Math.abs(x-y);
}
function rank(a,b,w,now=Date.now(),step=0){
 if(w.length!==6||!w.every(v=>Number.isFinite(v)&&v>=0))throw Error('Invalid ranking weights');
 const total=w.reduce((x,y)=>x+y,0);
 if(!total)throw Error('Set at least one ranking weight');
 const norm=total-w[5];
 const mix=v=>v.reduce((sum,z,k)=>sum+w[k]*z,0);
 const rows=[];
 for(let i=0;i<tracks.length;i++){
  if(i===a)continue;
  const left=parts(a,i),right=b===null||i===b?left:parts(i,b);
  const x=mix(left),y=mix(right),release=fresh(tracks[i].release,now);
  const value=x===y?x:bridgeFit(x,y,priority(step));
  rows.push({i,score:100*(value+w[5]*release)/total,
   l:norm?100*x/norm:null,r:norm?100*y/norm:null,why:[...(x<=y?left:right),release]});
 }
 return rows.sort((u,v)=>v.score-u.score||u.i-v.i);
}
