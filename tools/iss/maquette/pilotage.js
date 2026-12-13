const state={mode:'station',sel:'all',room:'H',bay:0,cam:0,air:'U',circuit:'AB',inlet:0,
  plane:2,depth:0,net:false,labels:true,follow:false,progress:0,zoom:1,yaw:16*rad,pitch:52*rad,
  pan:[0,0,0],focus:false,detail:''};
const fr=x=>x.toLocaleString('fr-FR',{maximumFractionDigits:2});
const nice=o=>o.name.split(' •')[0];
const coords=p=>p.map(fr).join(' / ');
const metric=(v,r)=>v.map(n=>fr(n*r)).join(' × ')+' m';
const idObj=k=>mods[k]||bayById(k)||ext.find(o=>o.id===k)||cams.find(o=>o.id===k);
let labels=[],playing=false,last=0,dirty=false,settle=0,drag=null,hover='',useQuick=false;
const mps=plan.acceleration;
// Les états préparatoires sont illustratifs. Le mouvement après séparation
// intègre les deux paires d’ions, avec accélération puis freinage symétriques.
function sequence(){
  const path=bay().marche;
  const boarding=(path.length-1)*2.5/1.6;
  const phases=[
    ['Départ',1/mps,mps],['Passage du seuil',20-.5/mps,0],
    ['Accélération',4/mps,mps],['Dégagement',(195-20-12/mps-12.5/mps)/5,0],
    ['Freinage',5/mps,-mps]
  ];
  return {boarding,phases,total:boarding+12+phases.reduce((v,row)=>v+row[1],0)};
}
function motion(){
  const g=sequence(),time=g.total*state.progress;
  const dt=time-g.boarding;
  const out={time,door:clamp((dt-6)/4,0,1),dist:0,v:0,phase:'Trajet vers le sas'};
  if(dt<0){
    const j=time*1.6/2.5,i=Math.min(Math.floor(j),bay().marche.length-2);
    out.person=lerp(bay().marche[i],bay().marche[i+1],j-i);
  }else if(dt<6)out.phase='Isolement et récupération de l’air';
  else if(dt<10)out.phase='Ouverture du portail';
  else if(dt<12)out.phase='Séparation';
  else{
    let rest=dt-12;
    for(const [name,duration,acc] of g.phases){
      const seconds=Math.min(rest,duration);
      out.phase=name;
      out.dist+=out.v*seconds+.5*acc*seconds*seconds;
      out.v+=acc*seconds;
      rest-=seconds;
      if(rest<=0)break;
    }
  }
  if(state.progress>=1){out.phase='Axe dégagé';out.v=0;out.dist=195}
  return out;
}
function bounds(obj){
  const v=[];
  for(const x of [obj.lo[0]-.5,obj.hi[0]+.5])for(const y of [obj.lo[1]-.5,obj.hi[1]+.5])
    for(const z of [obj.lo[2]-.5,obj.hi[2]+.5])v.push([x,y,z]);
  return v;
}
const stationPts=[...ext,...Object.values(mods),...bays].flatMap(bounds).concat(Object.values(plan.bras).flat());
function anchor(id){
  const obj=idObj(id);
  return obj?.pos|| (obj?center(obj):plan.bras[id]?.[1]) || zero;
}
function airData(){
  const b=bayById(state.air),vent=b?b.air[state.inlet]:mods[state.air];
  return {vent,paths:b?vent.trajets:plan.zones[state.air].trajets};
}
function fieldOfView(c){
  const d=dir(c.sens),u=unit(cross(d,d[2]?AX[1]:AX[2])),v=cross(d,u);
  const len=Math.min(17,Math.hypot(...sub(c.cible,c.pos))),end=add(c.pos,mul(d,len));
  return Array.from({length:29},(_,i)=>add(end,mul(add(mul(u,cos(i*pi/14)),mul(v,sin(i*pi/14))),len*Math.tan(pi/6))));
}
function focusPoints(){
  const s=state;
  if(s.mode==='room')return bounds(room());
  if(s.mode==='ship')return bounds({lo:[0,-8,-7],hi:[24,8,7]});
  if(s.mode==='air'){
    const a=airData();
    if(s.focus)return [...s.circuit].flatMap(k=>a.paths[k]).concat([a.vent.vent]);
    return [ ...plan.jonctions,...plan.conduites ];
  }
  if(s.mode==='flight'){
    const b=bay();
    if(s.follow){
      const step=motion();
      const p=step.person||add(mount(b,5,0,.4),flightPos());
      return [add(p,[-6,-4,-3]),add(p,[6,4,3])];
    }
    if(s.focus)return bounds(b);
    return [...b.marche,...bounds(b),b.gps,add(b.gps,[4*b.signe,0,0]),...[...b.trajet.slice(0,-1)].flatMap(k=>bounds(mods[k]))];
  }
  if(s.mode==='camera'&&s.focus){
    const c=cam();
    return [add(c.pos,[-5,-4,-4]),add(c.pos,[5,4,4]),...fieldOfView(c)];
  }
  if(s.focus&&s.sel!=='all'){
    const o=idObj(s.sel);
    return o?.lo?bounds(o):(plan.bras[s.sel]||[anchor(s.sel)]);
  }
  return stationPts;
}
function setupView(){
  camera();
  const pts=focusPoints();
  const xx=pts.map(p=>dot(p,R)),yy=pts.map(p=>dot(p,U));
  const l=Math.min(...xx),r=Math.max(...xx),top=Math.max(...yy),bottom=Math.min(...yy);
  const gap=state.focus?.74:state.mode==='station'?.935:.855;
  scale=state.zoom*gap*Math.min(width/Math.max(r-l,4),height/Math.max(top-bottom,4));
  origin=add(add(mul(R,(l+r)/2),mul(U,(top+bottom)/2)),state.pan);
}
function stroke(path,color,weight=1,dash=[]){
  ctx.strokeStyle=color;ctx.lineWidth=weight;ctx.setLineDash(dash);ctx.beginPath();
  path.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();ctx.setLineDash([]);
}
function ring(x,y,r,fill,border,l=1.5){
  ctx.beginPath();ctx.arc(x,y,r,0,pi*2);ctx.fillStyle=fill;ctx.fill();
  if(border){ctx.lineWidth=l;ctx.strokeStyle=border;ctx.stroke()}
}
function route3(path,paint,w=2.8){
  const pts=path.map(screen);
  stroke(pts,css(col.space),w+2);stroke(pts,css(paint),w);
  for(const [x,y] of [pts[0],pts.at(-1)])ring(x,y,3.8,css(paint),css(col.space));
}
function font(size=12,bold=false){
  ctx.font=(bold?'500 ':'400 ')+size+'px '+getComputedStyle(root).fontFamily;
}
function annotation(p,name,color=col.focus,hint=[1,-1],forced=false,id=null){
  if(!state.labels&&!forced)return;
  const [x,y]=screen(p);
  if(x<0||y<0||x>width||y>height)return;
  const fs=width<480?11:12;
  font(fs,true);
  const w=Math.ceil(ctx.measureText(name).width)+19,h=fs+11,v=width<480?21:34;
  const [a,b]=hint;
  for(const [sx,sy,dy] of [[a,b,1],[-a,b,1],[a,-b,1],[-a,-b,1],[a,b,1.9],[-a,b,1.9],[a,-b,1.9],[-a,-b,1.9]]){
    const l=clamp(x+sx*v-(sx<0?w:0),4,Math.max(4,width-w-4)),t=y+sy*v*dy-h/2;
    if(t<4||t+h>height-4||labels.some(q=>l+w+5>q.l&&l<q.l+q.w+5&&t+h+3>q.t&&t<q.t+q.h+3))continue;
    const edge=sx>0?l:l+w;
    stroke([[x,y],[edge-sx*7,t+h/2],[edge,t+h/2]],css(col.space),2.6);
    stroke([[x,y],[edge-sx*7,t+h/2],[edge,t+h/2]],css(color),1.25);
    ring(x,y,3.2,css(color),css(col.space),1.25);
    ctx.fillStyle=css(mix(col.space,col.paper,.44));ctx.strokeStyle=css(mix(col.space,color,.55));
    ctx.beginPath();ctx.roundRect(l,t,w,h,4);ctx.fill();ctx.lineWidth=1;ctx.stroke();
    ctx.fillStyle=css(col.ink);ctx.textAlign='left';ctx.textBaseline='middle';ctx.fillText(name,l+9,t+h/2+.5);
    labels.push({l,t,w,h,id});return;
  }
}
function compass(){
  const x=42,y=height-42,n=22;
  labels=[{l:0,t:height-83,w:88,h:83},{l:width-116,t:height-53,w:116,h:53}];
  ctx.textAlign='center';ctx.textBaseline='middle';font(11,true);
  const names=state.mode==='ship'?'ijk':'XYZ';
  for(let k=0;k<3;k++){
    const dx=R[k],dy=-U[k];
    if(Math.hypot(dx,dy)<.1)continue;
    const paint=[col.amber,col.focus,col.aux][k];
    stroke([[x,y],[x+n*dx,y+n*dy]],css(paint),2);
    const length=(n+10)/Math.hypot(dx,dy);
    // Quand le regard suit un axe, les deux graduations voisines peuvent se confondre.
    let extra=0;
    if(k===2){
      for(let j=0;j<2;j++)if(Math.abs(R[j])<.45 && U[j]>.2)extra=R[j]<0?13:-13;
    }
    ctx.fillStyle=css(col.ink);ctx.fillText(names[k],x+dx*length+extra,y+dy*length);
  }
  ring(x,y,2.4,css(col.ink));
  const unit=state.mode==='ship'?.5:2.5,raw=(width<400?52:78)*unit/scale;
  const base=10**Math.floor(Math.log10(raw)),value=(raw/base>=5?5:raw/base>=2?2:1)*base;
  const r=width-18,l=r-value*scale/unit,t=height-18;
  stroke([[l,t-4],[l,t],[r,t],[r,t-4]],css(col.ink),1.25);
  ctx.fillStyle=css(col.ink);ctx.fillText(fr(value)+' m',Math.min(r-17,(l+r)/2),t-14);
}
function isVisible(id,p,reach){
  const tag=tagMap.get(id);
  if(!tag)return false;
  const [x,y]=screen(p),cx=Math.round(x*dpr),cy=Math.round(y*dpr);
  const radius=Math.min(100,Math.ceil(reach*scale*dpr));
  for(let j=Math.max(0,cy-radius);j<=Math.min(H-1,cy+radius);j+=2){
    for(let i=Math.max(0,cx-radius);i<=Math.min(W-1,cx+radius);i+=2)
      if(ids[j*W+i]===tag)return true;
  }
  return false;
}
function annotate(){
  ctx.save();ctx.scale(dpr,dpr);ctx.lineJoin='round';ctx.lineCap='round';compass();
  const s=state;
  if(s.mode==='station'){
    const id=hover||s.sel;
    if(id!=='all' && idObj(id))annotation(anchor(id),titleOf(id),col.focus,[1,-1],true,id);
    if(!s.focus){
      for(const b of bays)annotation(center(b),b.id+' · '+b.nom,col.amber,[b.signe,b===bays[2]?1:-1],false,b.id);
      const points=width<500?['U','W']:['U','K','W','J','H'];
      for(const k of points)if(k!==id)annotation(center(mods[k]),nice(mods[k]),col.focus,k==='K'||k==='W'||k==='V'?[-1,-1]:[1,1],false,k);
    }
  }
  if(s.mode==='flight'){
    const b=bay(),m=motion(),shipPos=add(mount(b,5,0,.4),flightPos());
    route3(b.marche,col.focus,2.25);
    const line=[b.axe,b.gps].map(screen);
    stroke(line,css(col.amber),1.65,[5,4]);
    if(m.person){
      const [x,y]=screen(m.person);ring(x,y,6,css(col.amber),css(col.space),2);
    }
    if(m.dist>0){
      const [x,y]=screen(shipPos);
      if(!s.follow){ctx.strokeStyle=css(col.amber);ctx.lineWidth=1.8;ctx.beginPath();ctx.arc(x,y,Math.max(9,scale*3.5),0,pi*2);ctx.stroke()}
    }
    annotation(shipPos,b.vaisseau+' · '+b.nom,col.amber,[1,-1]);
    annotation(b.gps,'Pilote · 185 m',col.amber,[-b.signe,1]);
    annotation(zero,'Unity',col.focus,[-1,1]);
    for(const k of b.trajet.slice(1,-1))annotation(center(mods[k]),nice(mods[k]),col.focus);
  }
  if(s.mode==='air'){
    const {paths,vent}=airData();
    for(const b of s.circuit){
      const paint=b==='A'?col.focus:col.amber;
      route3([...paths[b],vent.vent],paint);
      annotation(paths[b][0],b==='A'?'A · Tranquility':'B · Zvezda',paint,[-1,1]);
    }
    annotation(vent.vent,'Évent · '+s.air,col.aux);
  }
  if(s.mode==='camera'){
    const c=cam(),ringPts=fieldOfView(c).map(screen);
    if(!s.focus)for(const item of cams){
      const [x,y]=screen(item.pos);ring(x,y,2.4,css(item.page===c.page?col.focus:col.ink),css(col.space),1);
    }
    const a=screen(c.pos);
    ctx.globalAlpha=.72;stroke(ringPts,css(col.amber),1.5);
    for(let j=0;j<28;j+=7)stroke([a,ringPts[j]],css(col.amber),1.4);
    ctx.globalAlpha=1;
    const length=Math.hypot(...sub(c.cible,c.pos));
    stroke([a,screen(lerp(c.pos,c.cible,Math.min(1,17/length)))],css(col.focus),1.8,[4,3]);
    ring(a[0],a[1],5,css(col.amber),css(col.space));
    annotation(c.pos,c.id+' · '+c.sens,col.amber,[1,-1]);
  }
  if(s.mode==='room'){
    const equip=plan.equipements[s.room];
    for(const [i,e] of equip.entries()){
      if(e.pos[s.plane]>s.depth||!isVisible('equip'+i,e.pos,.97))continue;
      annotation(add(e.pos,mul(e.size.map(n=>n-1),.5)),e.item,col.focus,[i%2?-1:1,-1],false,'equip'+i);
    }
    for(const p of room().doors)if(p[s.plane]<=s.depth&&isVisible('porte',p,.74))annotation(p,'Passage',col.amber,[-1,1]);
  }
  if(s.mode==='ship'){
    const selected=parts.find(o=>o.ref===s.detail);
    if(selected)annotation(center(selected),selected.ref+' · '+selected.nom,col.amber,[1,-1],true);
    for(const o of parts)if(['Pilotage','Kit de survie','Porte extérieure','H₂ proue','H₂ poupe','Siège 2','Évent Sas','Évent Cabine A','Prise de recharge','Parachute D16','O₂ G','Batterie G2','Frein ionique D','Panneau G','Portance G2'].includes(o.nom)){
      const cut=clipped(o.lo,o.hi);
      if(!cut||o===selected||!isVisible(o.ref,cut[0],Math.max(...cut[1])*.61))continue;
      annotation(cut[0],o.nom,col.focus,[o.lo[0]<10?-1:1,o.lo[1]<0?1:-1],false,o.ref);
    }
  }
  ctx.restore();
}
function titleOf(id){
  const b=bayById(id),o=idObj(id);
  if(b)return b.id+' · '+b.nom;
  if(mods[id])return nice(mods[id]);
  if(o?.secteur)return o.id+' · '+o.secteur;
  if(o)return o.id+' · '+o.type;
  return id==='all'?'ISS · R04':id;
}
function selected(){
  if(state.mode==='station')return state.sel;
  if(state.mode==='flight')return '';
  if(state.mode==='camera')return cam().id;
  return state.detail;
}
function frame(quick=false){
  if(!root.isConnected)return;
  sizeBuffer(quick?1:Math.max(1.75,Math.min(2.5,devicePixelRatio*1.95)));
  setupView();
  const hot=state.mode==='station'&&state.focus?0:tagMap.get(selected())||0;
  for(const item of scene)renderMesh(item,hot);
  if(!quick)shadeEdges();
  ctx.putImageData(bitmap,0,0);
  backdrop();annotate();
}
function request(quick=false){
  useQuick=quick||playing;
  if(quick&&!playing){clearTimeout(settle);settle=setTimeout(()=>request(false),145)}
  if(dirty)return;
  dirty=true;
  requestAnimationFrame(()=>{dirty=false;frame(useQuick)});
}
function viewInfo(){
  const s=state;
  let name='',info='';
  if(s.mode==='station'){
    const id=s.sel,obj=idObj(id);
    name=titleOf(id);
    info=id==='all'?'302,5 m d’envergure · 22 modules · 3 hangars':obj?.lo?metric(extent(obj),2.5):obj?.pos?'XYZ  '+coords(obj.pos):'Bras articulé';
    if(mods[id])info=mods[id].role+' · '+info;
  }else if(s.mode==='camera'){
    name=cam().nom;
    info='Barre '+cam().page+' · touche '+cam().touche+' · écart '+fr(cam().angle_deg)+'°';
  }else if(s.mode==='air'){
    name='Air · '+titleOf(s.air);
    const a=airData();
    info=[...s.circuit].map(k=>k+' · '+a.paths[k].length+' jonctions').join('   /   ');
  }else if(s.mode==='flight'){
    name=bay().id+' · '+bay().nom+' · '+nice(mods[bay().parent]);
    info='Vue dégagée · temps accéléré ×6';
  }else if(s.mode==='ship'){
    const e=parts.find(o=>o.ref===s.detail);
    name=e?e.ref+' · '+e.nom:bay().vaisseau+' · '+bay().nom;
    info=e?'i j k  '+coords(e.lo)+(e.tap?' · prise  '+coords(e.tap):''):
      s.net?'194 jonctions · 42 raccordements':'12,5 × 8,5 × 7,5 m · 1 313 blocs';
  }else{
    const e=plan.equipements[s.room][Number(s.detail.replace('equip',''))];
    name=nice(room())+' · '+room().role;
    info=s.detail.startsWith('equip')&&e?e.item+' · XYZ  '+coords(e.pos):metric(extent(room()),2.5)+' · '+plan.zones[s.room].cellules+' cellules libres';
  }
  el('name').textContent=name;
  el('data').textContent=info;
}
function updateFlight(){
  const x=motion();
  el('play').textContent=playing?'Pause':state.progress===1?'Rejouer':state.progress>0?'Reprendre':'Simuler le départ';
  el('clock').value=Math.round(state.progress*1000);
  el('step').textContent=x.phase+' · '+fr(Math.round(x.time))+' s'+(x.dist>0?' · '+fr(x.v)+' m/s':'')+
    (x.dist>=10?' · pilote à '+fr(x.dist-10)+' m':'');
}
function choices(){
  const modules=Object.keys(mods).map(k=>[k,mods[k].name]);
  const baysList=bays.map((b,i)=>[String(i),b.vaisseau+' · '+b.nom]);
  const stations=bays.map(b=>[b.id,titleOf(b.id)]);
  switch(state.mode){
    case 'station':return [['all','Toute la station'],...modules,...stations,
      ...ext.map(o=>[o.id,titleOf(o.id)]),...Object.keys(plan.bras).map(k=>[k,k])];
    case 'room':return modules;
    case 'ship':case 'flight':return baysList;
    case 'air':return [...modules,...stations];
    case 'camera':return cams.map((c,i)=>[String(i),c.id+' · '+c.secteur]);
  }
}
function key(){return {station:'sel',ship:'bay',flight:'bay',air:'air',room:'room',camera:'cam'}[state.mode]}
function limits(){
  const k=state.plane;
  return state.mode==='room'?[room().lo[k],room().hi[k]]:[[0,24],[-8,8],[-7,7]][k];
}
function setupSlice(reset){
  const s=state,k=s.plane,[lo,hi]=limits();
  if(reset)s.depth=s.mode==='room'?hi-1:hi;
  s.depth=clamp(s.depth,lo,hi);
  el('depth').min=lo;el('depth').max=hi;el('depth').value=s.depth;
  el('section').textContent=s.depth===hi?'Volume entier':'Coupe '+(s.mode==='ship'?'ijk':'XYZ')[k]+' = '+s.depth;
}
function update(rebuild=true){
  const s=state,m=s.mode;
  el('mode').value=m;
  el('obj').replaceChildren(...choices().map(([k,t])=>new Option(t,k)));
  el('obj').value=String(s[key()]);
  el('target').hidden=m==='room'||m==='ship';
  el('target').disabled=m==='station'&&s.sel==='all';
  el('target').textContent=m==='flight'?'Hangar':m==='camera'?'Caméra':m==='air'?'Trajet':'Isoler';
  el('slicing').hidden=!['ship','room'].includes(m);
  el('netbox').hidden=m!=='ship';
  el('cycle').hidden=m!=='flight';
  el('bank').hidden=m!=='air';
  el('inlets').hidden=!bayById(s.air);
  el('label').checked=s.labels;el('net').checked=s.net;el('follow').checked=s.follow;
  el('plane').value=s.plane;el('circuit').value=s.circuit;el('inlet').value=s.inlet;
  if(['room','ship'].includes(m))setupSlice(false);
  if(m==='flight')updateFlight();
  viewInfo();
  if(rebuild)makeScene();
  request();
}
function centerView(focus=false){
  state.pan=[0,0,0];state.zoom=1;state.focus=focus;state.follow=false;
}
function pose(kind){
  const s=state;
  [s.yaw,s.pitch]=({top:[0,90],side:[90,0],base:[0,-90],iso:
    s.mode==='room'?[21,67]:s.mode==='ship'?[26,34]:s.mode==='air'?[47,50]:
    s.mode==='flight'?[-11,50]:[16,52]})[kind].map(v=>v*rad);
}
function pause(){
  playing=false;
  if(state.mode==='flight')updateFlight();
}
function save(){
  if(!window.openai?.setWidgetState)return;
  window.openai.setWidgetState({modelContent:{vue:el('mode').selectedOptions[0].textContent,
     selection:el('name').textContent},privateContent:{version:4,...state}}).catch(()=>{});
}
function restore(snapshot){
  const o=snapshot?.privateContent;
  if(!o||o.version!==4||!['station','room','flight','ship','air','camera'].includes(o.mode))return false;
  if(!(o.room in mods)||!(o.air in mods||bayById(o.air))||!bays[o.bay]||!cams[o.cam])return false;
  if(![0,1,2].includes(o.plane)||![0,1].includes(o.inlet)||!['AB','A','B'].includes(o.circuit))return false;
  if(!Array.isArray(o.pan)||o.pan.length!==3||![...o.pan,o.depth,o.zoom,o.progress,o.pitch,o.yaw].every(Number.isFinite))return false;
  if(o.zoom<=0||o.progress<0||o.progress>1||typeof o.detail!=='string')return false;
  pause();
  for(const k of Object.keys(state))if(Object.hasOwn(o,k))state[k]=o[k];
  update();
  return true;
}
function switchTo(mode){
  pause();
  const prior=state.mode;
  if(mode==='room'&&mods[state.sel])state.room=state.sel;
  if(mode==='air'&& (mods[state.sel]||bayById(state.sel)))state.air=state.sel;
  if((mode==='flight'||mode==='ship')&&prior==='station'&&bayById(state.sel))state.bay=bays.indexOf(bayById(state.sel));
  state.mode=mode;state.detail='';state.progress=0;state.plane=2;state.net=false;
  centerView(mode==='camera');pose('iso');
  if(mode==='station')state.sel='all';
  if(mode==='ship'||mode==='room')setupSlice(true);
  update();save();
}
function choose(v,focus=false){
  pause();
  const s=state,k=key();
  s[k]=['cam','bay'].includes(k)?Number(v):v;
  s.detail='';s.progress=0;
  centerView(focus||s.mode==='camera');
  if(s.mode==='room')setupSlice(true);
  update(!['camera','ship'].includes(s.mode));save();
}
function pick(x,y){
  const l=labels.find(t=>t.id && x>=t.l&&x<=t.l+t.w&&y>=t.t&&y<=t.t+t.h);
  if(l)return l.id;
  const i=Math.round(x*dpr),j=Math.round(y*dpr);
  return tags[ids[Math.max(0,Math.min(H-1,j))*W+Math.max(0,Math.min(W-1,i))]]||'';
}
function selectAt(p,twice=false){
  const id=pick(...p),s=state;
  if(s.mode==='camera'){
    const nearest=cams.map((c,i)=>[i,Math.hypot(...sub(screen(c.pos),[...p,0]).slice(0,2))]).sort((a,b)=>a[1]-b[1])[0];
    if(nearest[1]<12)choose(nearest[0],true);
  }else if(s.mode==='station'){
    if(id.startsWith('CAM-')){s.cam=cams.findIndex(c=>c.id===id);switchTo('camera');return}
    if(!id||!choices().some(row=>row[0]===id))return;
    const close=twice||id===s.sel;
    if(close)centerView(true);
    s.sel=id;update(close);save();
  }else if(s.mode==='flight' && bayById(id) && id!==bay().id)choose(bays.indexOf(bayById(id)));
  else if(['ship','room'].includes(s.mode)){s.detail=id;viewInfo();request();save()}
}
function zoom(factor,x=width/2,y=height/2){
  const old=state.zoom;
  state.zoom=clamp(old*factor,.38,28);
  const a=(1-old/state.zoom)/scale;
  state.pan=add(state.pan,add(mul(R,(x-width/2)*a),mul(U,(height/2-y)*a)));
  request(true);
}
function pan(dx,dy){
  state.pan=add(state.pan,add(mul(R,-dx/scale),mul(U,dy/scale)));
}
function rotate(dx,dy){
  state.yaw-=dx*.008;
  state.pitch=clamp(state.pitch+dy*.008,-pi*.5,pi*.5);
}
function point(e){
  const b=canvas.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top];
}
const pointers=new Map();
canvas.addEventListener('pointerdown',e=>{
  if(e.button>2)return;
  hover='';const p=point(e);
  pointers.set(e.pointerId,p);canvas.setPointerCapture(e.pointerId);
  drag={start:p,moved:pointers.size>1,pan:e.button!==0||e.shiftKey};
});
canvas.addEventListener('pointermove',e=>{
  const p=point(e),q=pointers.get(e.pointerId);
  if(!q||!drag){
    if(state.mode==='station'&&e.pointerType==='mouse'){
      const id=pick(...p);
      if(id!==hover){hover=id;request(true)}
    }
    return;
  }
  if(Math.hypot(p[0]-drag.start[0],p[1]-drag.start[1])>3)drag.moved=true;
  if(!drag.moved)return;
  if(pointers.size===2){
    const t=[...pointers].find(a=>a[0]!==e.pointerId)[1];
    const dist=a=>Math.hypot(a[0]-t[0],a[1]-t[1]);
    if(dist(q)>3)zoom(dist(p)/dist(q),(p[0]+t[0])/2,(p[1]+t[1])/2);
    pan((p[0]-q[0])/2,(p[1]-q[1])/2);
  }else if(drag.pan)pan(p[0]-q[0],p[1]-q[1]);
  else rotate(p[0]-q[0],p[1]-q[1]);
  pointers.set(e.pointerId,p);request(true);
});
function endPointer(e){
  if(!pointers.has(e.pointerId))return;
  pointers.delete(e.pointerId);
  if(drag&&!drag.moved&&e.type==='pointerup'&&e.button===0)selectAt(point(e));
  if(!pointers.size){drag=null;request();save()}
}
for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,endPointer);
canvas.addEventListener('pointerleave',()=>{if(hover){hover='';request()}});
canvas.addEventListener('contextmenu',e=>e.preventDefault());
canvas.addEventListener('wheel',e=>{
  e.preventDefault();zoom(Math.exp(clamp(-e.deltaY*.0017,-.6,.6)),...point(e));save();
},{passive:false});

el('mode').onchange=e=>switchTo(e.target.value);
el('obj').onchange=e=>choose(e.target.value,state.mode==='station'&&e.target.value!=='all');
el('label').onchange=e=>{state.labels=e.target.checked;request();save()};
el('target').onclick=()=>{centerView(true);update(state.mode==='station');save()};
el('frame').onclick=()=>{
  centerView();pose('iso');state.detail='';
  if(state.mode==='station')state.sel='all';
  update(state.mode==='station');save();
};
el('left').onclick=()=>{state.yaw-=pi/8;request();save()};
el('right').onclick=()=>{state.yaw+=pi/8;request();save()};
el('in').onclick=()=>{zoom(1.36);save()};
el('out').onclick=()=>{zoom(1/1.36);save()};
root.querySelectorAll('[data-pose]').forEach(b=>b.onclick=()=>{pose(b.dataset.pose);request();save()});
el('circuit').onchange=e=>{state.circuit=e.target.value;update();save()};
el('inlet').onchange=e=>{state.inlet=Number(e.target.value);update();save()};
el('plane').onchange=e=>{
  state.plane=Number(e.target.value);setupSlice(true);state.depth=Math.floor((+el('depth').max + +el('depth').min)/2);
  if(state.plane===0)pose('side');
  else if(state.plane===1){state.yaw=pi;state.pitch=0}
  else pose('top');
  state.detail='';update();save();
};
el('depth').oninput=e=>{state.depth=Number(e.target.value);state.detail='';setupSlice(false);makeScene();viewInfo();request(true)};
el('depth').onchange=save;
el('net').onchange=e=>{state.detail='';state.net=e.target.checked;update();save()};
el('follow').onchange=e=>{centerView();state.follow=e.target.checked;request();save()};
el('clock').oninput=e=>{state.progress=Number(e.target.value)/1000;pause();request(true)};
el('clock').onchange=save;
function step(now){
  if(!playing||!root.isConnected)return;
  const dt=clamp((now-last)/1000,0,.2);last=now;
  state.progress=Math.min(1,state.progress+6*dt/sequence().total);
  if(state.progress>=1){pause();save()}
  updateFlight();request(playing);
  if(playing)requestAnimationFrame(step);
}
el('play').onclick=()=>{
  if(playing){pause();request();save();return}
  if(state.progress===1)state.progress=0;
  if(state.focus&&!state.follow){state.follow=true;el('follow').checked=true}
  playing=true;last=performance.now();updateFlight();requestAnimationFrame(step);
};
document.addEventListener('visibilitychange',()=>{if(document.hidden&&playing){pause();save()}});
function scheme(){
  colors();background=null;makeScene();request();
}
const resizer=new ResizeObserver(()=>request());
resizer.observe(canvas.parentElement);
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',scheme);
new MutationObserver(scheme).observe(document.documentElement,{attributes:true,attributeFilter:['class','style','data-theme']});
window.addEventListener('openai:set_globals',e=>restore(e.detail?.globals?.widgetState));
colors();
if(!restore(window.openai?.widgetState))update();
