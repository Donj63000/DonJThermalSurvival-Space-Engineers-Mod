// Les dimensions de la station restent celles des enveloppes de la R04.
// Les nervures, treillis ajourés et parements ne sont que l’habillage de la vue extérieure.
const ext=plan.exterieur;
const bayById=id=>bays.find(b=>b.id===id);
const bay=()=>bays[state.bay];
const room=()=>mods[state.room];
const cam=()=>cams[state.cam];
const hue=b=>[col.sea,col.gold,col.lilac][bays.indexOf(b)];
const mount=(b,t,u,v)=>add(b.porte,[t*b.signe,u*b.signe,v]);
const podPoint=(b,p)=>mount(b,2.6+p[0]/5,p[1]/5,.4+p[2]/5);
const flightPos=()=>mul([bay().signe,0,0],motion().dist/2.5);
const category=o=>({Gaz:col.blue,Propulsion:col.orange,Électricité:col.lilac,Habitat:col.sea,
  Sécurité:col.red,Caméra:col.gold,Transit:col.green,Conduite:col.gold,Peau:col.skin,Structure:col.rail})[o.categorie];
function frames(o){
  const k='XYZ'.indexOf(o.axis),s=extent(o),p=center(o),ll=s[k],r=Math.min(...s.filter((_,i)=>i!==k))/2;
  const accent=({recherche:col.blue,russe:col.copper,axe:col.sea,sas:col.gold,vie:col.rail})[o.kind];
  const base=o.kind==='russe'?mix(col.silver,col.gold,.1):o.kind==='sas'?col.silver:col.skin;
  group(o.id);
  const a=(k+1)%3,b=(k+2)%3;
  const at=(d,u=0,v=0)=>shift(shift(shift(p,k,d),a,u),b,v);
  const flatten=o.id==='V';
  const ends=flatten?.67:.78;
  tube(p,k,ll-.85,r*.917,base,16);
  for(const sign of [-1,1]){
    const crown=flatten&&sign<0?col.glass:col.steel;
    beam(at(sign*(ll/2-.5)),at(sign*(ll/2-.19)),r*.92,base,16,r*ends);
    tube(at(sign*(ll/2-.14)),k,.28,r*ends,crown,16);
    tube(at(sign*(ll/2-.6)),k,.24,r*.96,col.rail,16);
    tube(at(sign*(ll/2-.61)),k,.115,r*.97,accent,16);
    tube(at(sign*(ll/2-.036)),k,.085,r*.52,col.silver,14);
    tube(at(sign*(ll/2-.012)),k,.06,r*.41,col.steel,14);
    if(ll>5)tube(at(sign*(ll/2-.97)),k,.09,r*.945,col.white,16);
  }
  for(let j=2;j<ll-1;j+=1.55){
    tube(at(-ll/2+j),k,.055,r*.929,col.rail,16);
    tube(at(-ll/2+j+.085),k,.095,r*.947,col.white,16);
  }
  for(const sign of [-1,1]){
    slab(at(0,sign*r*.922,0),k,ll-1.6,.15,.45,col.rail);
    slab(at(0,sign*r*.957,.05),k,ll-1.63,.068,.14,col.silver);
    slab(at(0,0,sign*r*.922),k,ll-1.7,.45,.14,col.silver);
    for(let i=1.37;i<ll-1;i+=2.2){
      slab(at(i-ll/2,.77,sign*r*.875),k,.92,.4,.18,col.white);
      slab(at(i-ll/2,.77,sign*r*.912),k,.63,.24,.14,accent);
    }
  }
  if(o.id==='V'){
    for(const window of plan.vitres){
      const offset=sub(window,p),axis=offset.findIndex(v=>Math.abs(v)>=1.5);
      if(axis===-1)continue;
      const n=mul(AX[axis],Math.sign(offset[axis]));
      tube(add(window,mul(n,.26)),axis,.29,.63,col.white,8);
      tube(add(window,mul(n,.42)),axis,.095,.47,col.glass,8);
    }
  }
}
function truss(o){
  const p=center(o),[x,y,z]=p,[l,w,h]=extent(o);
  if(l<4 && o.id!=='P5' && o.id!=='S5'){box(p,[l,w*.94,h*.84],col.rail);return}
  const a=x-l/2,b=x+l/2,m=w*.43,n=h*.43;
  box(p,[l,.82,.76],col.steel);
  for(const s of [-1,1]){
    for(const t of [-1,1])bar([a,y+s*m,z+t*n],[b,y+s*m,z+t*n],.23,col.white);
    const segments=Math.max(1,Math.round(l/2));
    for(let j=0;j<=segments;j++){
      const u=a+l*j/segments,v=a+l*(j+1)/segments;
      bar([u,y+s*m,z-n],[u,y+s*m,z+n],.15,col.silver);
      bar([u,y-m,z+s*n],[u,y+m,z+s*n],.15,col.silver);
      if(j===segments)continue;
      bar([u,y+s*m,z-n],[v,y+s*m,z+n],.165,col.skin);
      bar([u,y+s*m,z+n],[v,y+s*m,z-n],.16,col.silver);
      bar([u,y-m,z+s*n],[v,y+m,z+s*n],.18,col.white);
      bar([u,y+m,z+s*n],[v,y-m,z+s*n],.15,col.silver);
    }
    box([x+s*(l/2-.15),y,z],[.32,w*.93,h*.96],col.rail);
  }
  if(['P4','S4','P6','S6'].includes(o.id)){
    tube([Math.sign(x)*(Math.abs(x)>39?50:36),y,z],0,1.7,1.64,col.silver,10);
  }
}
function array(o){
  const [x,y,z]=center(o),[l,w]=extent(o),large=o.type==='Voilure';
  const cells=plan.panneaux.filter(p=>p[5]===o.id);
  for(const [a,b,c,dx,dy] of cells){
    const p=[a+dx/2-.5,b+dy/2-.5,c];
    box(p,[dx-.054,dy-.054,.178],(a+b)%3===0?col.panel2:col.panel);
    // Fines barres des cellules, sur les deux faces de chaque panneau.
    box(p,[.03,dy-.05,.193],col.cell);
    for(let j=-1;j<2;j++)box(shift(p,1,j),[dx-.05,.034,.195],col.cell);
  }
  if(large){
    bar([x,y-w/2,z],[x,y+w/2,z],.55,col.copper);
    box([x,y,z+.25],[.16,w,.15],col.gold);
    for(const s of [-1,1]){
      const mid=x+3.5*s;
      box([mid,y,z],[6.06,w+.025,.106],col.copper);
      for(const q of [-1,1]){
        box([mid+q*2.99,y,z],[.109,w,.25],col.gold);
        box([mid,y+q*(w/2-.09),z],[6,.2,.26],col.copper);
      }
      for(let j=4;j<w;j+=4)box([mid,y-w/2+j-.01,z],[6,.069,.222],col.copper);
    }
    for(let j=0;j<=w;j+=2)box([x,y-w/2+j,z],[1.04,.16,.29],col.skin);
    tube([x,y+(y<8?1:-1)*(w/2-.36),z],1,1.18,.87,col.rail,10);
  }else{
    box([x,y,z],[l,w,.108],col.silver);
    for(const s of [-1,1])box([x,y+s*1.98,z],[l,.11,.25],col.silver);
    for(let j=0;j<=l;j+=2)box([x-l/2+j,y,z],[.11,w,.26],col.white);
  }
}
function hardware(o){
  group(o.id);
  const p=center(o),[x,y,z]=p,[l,w,h]=extent(o);
  if(o.type==='Treillis' && o.id!=='Z1')return truss(o);
  if(o.type==='Voilure'||o.type==='Solaire russe')return array(o);
  if(o.type==='Radiateur'){
    box(p,[l*.96,w,.18],col.rail);
    for(let j=0;j<8;j++){
      const u=y-w/2+1.5+j*3;
      box([x,u,z],[l-.2,2.92,.31],j%2?col.silver:col.skin);
      for(const i of [-1.24,-.41,.41,1.24])box([x+i,u,z],[.05,2.8,.352],col.rail);
      box([x,u-1.39,z],[l-.09,.09,.43],col.white);
    }
    box([x,y,z],[.15,w,.5],col.steel);
  }else if(o.type.startsWith('Accostage')){
    const normal=dir(plan.connecteurs[Number(o.id.slice(1))-1][2]);
    beam(add(p,mul(normal,-.5)),p,.53,col.steel,12,.43);
    beam(p,add(p,mul(normal,.4)),.43,col.silver,12,.56);
    beam(add(p,mul(normal,.4)),add(p,mul(normal,.45)),.36,col.shadow,12);
  }else{
    box([x,y,z-h*.2],[l-.06,w-.06,h*.59],col.rail);
    for(let i=0;i<l;i+=2)for(let j=0;j<w;j+=2){
      const a=Math.min(2,l-i),b=Math.min(2,w-j);
      const q=[x-l/2+i+a*.5,y-w/2+j+b*.5,z+h*.185];
      box(q,[a-.18,b-.18,h*.46],(i+j)%3?col.skin:col.silver);
      box(shift(q,2,h*.2),[a*.51,b*.48,h*.12],(i+j)%3?col.rail:col.gold);
    }
  }
}
function arm(name,points){
  group(name);
  for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i];
    beam(a,b,.246,col.white,9);
    for(const t of [.1,.86])beam(lerp(a,b,t),lerp(a,b,t+.045),.28,col.shadow,9);
    tube(b,2,.75,.49,col.rail,9);
    tube(shift(b,2,.37),2,.09,.34,col.gold,9);
  }
}
function hangar(b,open){
  group(b.id);
  const q=(t,u,v)=>mount(b,t,u,v),c=hue(b);
  box(q(5.5,0,-1.98),[9.94,6.99,1],col.rail);
  for(const s of [-1,1]){
    box(q(5.5,s*3,.5),[9.83,.92,4.99],col.skin);
    box(q(5.5,s*3.47,.5),[9.37,.08,.56],c);
    for(let i=1;i<=10;i+=2)box(q(i,s*3.48,.5),[.11,.05,4.9],col.rail);
    box(q(10,s*3,.5),[.82,.97,5.92],c);
  }
  box(q(1,0,.5),[.99,6.84,5.9],col.silver);
  box(q(1.51,0,0),[.05,.975,.98],col.sea);
  box(b.connecteur,[.94,.98,.98],col.steel);
  for(const v of [-2,3])box(q(10,0,v),[.98,5,.95],col.steel);
  if(!open){
    box(q(5.5,0,3),[9.77,6.95,.95],col.skin);
    for(let j=0;j<4;j++)box(q(2+j*2.08,0,3.47),[1.87,6.5,.1],j%2?col.silver:col.white);
    box(q(5.6,0,3.55),[8.45,1.26,.08],c);
    for(let j=-2;j<=2;j++)box(q(10,j,.5),[.77,.97,3.94],col.rail);
  }else{
    for(const e of b.air)box(e.vent,[.83,.86,.72],col.blue);
    for(const [name,p] of b.equipement)box(p,[.43,.5,.5],name.startsWith('Feu')?col.gold:col.steel);
  }
}
function doors(b){
  for(const s of [-1,1])for(const leaf of [0,1])mesh(()=>{
    group(b.id);
    for(let j=-2;j<=2;j++){
      box(mount(b,10,j,.5+s*(.5+leaf)),[.69,.975,.98],col.rail);
      if(!leaf)box(mount(b,10.36,j,.5+s*.22),[.07,.965,.18],col.gold);
    }
  },()=>[0,0,(2-leaf)*s*motion().door]);
}
function cameraBlock(c){
  group(c.id);
  const p=c.pos,d=dir(c.sens);
  // Les coins d’une enveloppe cubique peuvent dépasser le cylindre de présentation.
  // Une petite console relie dans ce cas la prise à la surface du module.
  const support=mods[c.ancrage]||ext.find(o=>o.id===c.ancrage);
  if(support){
    const foot=c.support.map((q,i)=>q+clamp(center(support)[i]-q,-.79,.79));
    bar(foot,add(p,mul(d,-.36)),.16,col.silver);
  }
  box(add(p,mul(d,-.28)),[.44,.44,.44],col.rail);
  beam(add(p,mul(d,-.2)),add(p,mul(d,.26)),.27,col.gold,8);
  beam(add(p,mul(d,.26)),add(p,mul(d,.39)),.182,col.glass,8);
}
function contact(m,p){
  return m.doors.some(d=>d.every((v,i)=>v===p[i])) ||
    bays.some(b=>b.parent===m.id&&b.porte.every((v,i)=>v===p[i])) ||
    plan.issues[m.id]?.every((v,i)=>v===p[i]);
}
function clipped(lo,hi){
  const k=state.plane;
  if(lo[k]>state.depth)return null;
  const end=hi.slice();end[k]=Math.min(end[k],state.depth);
  return [mul(add(lo,end),.5),sub(end,lo).map(x=>x+1)];
}
function furnishings(m){
  for(const [index,e] of plan.equipements[m.id].entries()){
    const [p,d]=clipped(e.pos,add(e.pos,e.size.map(x=>x-1)))||[];
    if(!p)continue;
    group('equip'+index);
    const name=e.item,size=mul(d,.88);
    if(name.startsWith('O2')||name==='H2'){
      const paint=name==='H2'?col.gold:col.blue;
      tube(p,2,size[2],.425,paint);
      for(const s of [-1,1])tube(shift(p,2,s*size[2]*.32),2,.09,.455,col.silver);
    }else if(name.startsWith('Lit')){
      box(shift(p,2,-.18),[.82,.94,.46],col.rail);
      box(shift(p,2,.07),[.75,.87,.16],col.ice);
      box(add(p,[0,.24,.18]),[.64,.27,.15],col.white);
      box(add(p,[0,-.17,.145]),[.74,.51,.08],col.blue);
    }else if(name==='Siège'||name==='Commande'){
      box(shift(p,2,-.29),[.62,.75,.32],col.steel);
      box(shift(p,1,-.28),[.67,.18,.81],col.rail);
      box(add(p,[0,.31,.06]),[.79,.16,.37],col.glass);
      box(add(p,[0,.3,.26]),[.68,.125,.045],col.sea);
    }else{
      const color=name==='Évent'?col.sea:name.startsWith('Survie')?col.red:col.silver;
      box(p,size,color);
      for(const i of [-.23,0,.23])box(shift(shift(p,2,size[2]*.5),1,i),[.67,.095,.035],col.steel);
      box(add(p,[0,-size[1]*.5,.1]),[.51,.045,.22],col.glass);
    }
  }
}
function roomHull(m){
  const vents=new Set(plan.jonctions.map(p=>p.join()));
  const glass=new Set(plan.vitres.map(p=>p.join()));
  for(let i=m.lo[0];i<=m.hi[0];i++)for(let j=m.lo[1];j<=m.hi[1];j++)for(let k=m.lo[2];k<=m.hi[2];k++){
    const p=[i,j,k];
    if(p[state.plane]>state.depth||!p.some((v,q)=>v===m.lo[q]||v===m.hi[q]))continue;
    const port=contact(m,p),side=p.findIndex((v,i)=>v===m.lo[i]||v===m.hi[i]);
    if(port){
      group('porte');
      for(const s of [-1,1]){
        const a=(side+1)%3,b=(side+2)%3;
        slab(shift(p,a,s*.44),side,.92,.105,.95,col.sea);
        slab(shift(p,b,s*.44),side,.92,.75,.105,col.gold);
      }
    }else{
      const pane=glass.has(p.join()),pipe=vents.has(p.join());
      group(pane?'vitre':pipe?'paroi-gaz':'coque');
      box(p,[.979,.979,.979],pane?col.glass:pipe?col.gold:k===m.lo[2]?col.rail:col.skin);
      if(pane)box(p,dims(side,1,.72,.72),col.blue);
    }
  }
  furnishings(m);
}
function capsule(b=null){
  const flying=Boolean(b), s=flying?.2:1, sign=b?.signe||1;
  for(const e of parts){
    if(!flying && state.net && !e.tap && e.categorie!=='Conduite')continue;
    const [m,dim]=flying?[center(e),extent(e)]:clipped(e.lo,e.hi)||[];
    if(!m)continue;
    const p=flying?podPoint(b,m):m, size=mul(dim.map(v=>v-.034),s);
    const offset=(x,y,z)=>add(p,mul([x*sign,y*sign,z],s));
    const paint=category(e);
    group(flying?b.vaisseau:e.ref);
    if(!flying && e.bloc==='PassengerSeatSmall' && dim[2]===3){
      box(offset(-.95,0,0),[.67,2.38,2.9],col.steel);
      box(offset(0,0,-.96),[2.62,2.54,.8],col.rail);
      box(offset(-.52,0,.36),[.28,1.9,1.99],col.sea);
      box(offset(.44,0,-.5),[1.64,1.96,.28],col.sea);
      for(const t of [-1,1])box(offset(0,t*1.1,-.38),[2.33,.24,.54],col.silver);
    }else if(e.bloc.endsWith('Thrust')){
      const u=dir(e.sens),a=u.findIndex(v=>v!==0);
      if(!dim.every((v,i)=>i===a||v===dim[(a+1)%3])){box(p,size,paint);continue}
      const n=[u[0]*sign,u[1]*sign,u[2]],radius=.48*s*dim[(a+1)%3];
      beam(add(p,mul(n,size[a]*.48)),add(p,mul(n,-size[a]*.39)),radius*.88,col.rail,10,radius);
      beam(add(p,mul(n,-size[a]*.39)),add(p,mul(n,-size[a]*.44)),radius,col.orange,10);
      beam(add(p,mul(n,-size[a]*.44)),add(p,mul(n,-size[a]*.475)),radius*.77,col.shadow,10);
      beam(add(p,mul(n,-size[a]*.475)),add(p,mul(n,-size[a]*.5)),radius*.45,col.ice,10);
    }else if(e.bloc==='SmallBlockSolarPanel'){
      box(p,size,col.panel);
      for(let i=1;i<dim[0];i++)box(offset(i-dim[0]/2,0,0),[.056*s,1*s,size[2]],col.cell);
      for(let i=1;i<dim[2];i++)box(offset(0,0,i-dim[2]/2),[size[0],s,.052*s],col.cell);
    }else if(e.bloc==='SmallHydrogenTank'||e.bloc==='OxygenTankSmall'){
      if(dim[0]!==dim[1]){box(p,size,paint);continue}
      tube(p,2,size[2],size[0]*.5,paint);
      for(const t of [-1,1])tube(shift(p,2,t*size[2]*.33),2,.15*s,size[0]*.507,col.white);
    }else if(e.bloc==='SmallWindow3x3Flat'||e.nom==='Pilotage'){
      box(p,size,col.glass);
      box(offset(dim[0]*.49,0,0),[.037*s,size[1]*.8,size[2]*.7],col.blue);
      if(e.nom==='Pilotage')box(shift(p,2,size[2]/2),[1.92*s,size[1]*.65,.025*s],col.sea);
    }else{
      box(p,size,paint);
      if(e.bloc==='SmParachute')box(offset(0,0,.48),[.61*s,.61*s,.04*s],col.white);
      if(e.bloc==='SmallDoor')box(p,[s,size[1]*.65,size[2]*.96],col.rail);
    }
  }
}
function lifeLines(){
  const nodes=[...plan.jonctions,...plan.conduites],unique=new Set(nodes.map(p=>p.join()));
  const picked=bayById(state.air),vent=picked?picked.air[state.inlet]:mods[state.air];
  const paths=picked?vent.trajets:plan.zones[state.air].trajets;
  const marked=new Map();
  for(const bank of state.circuit){
    for(const p of paths[bank])marked.set(p.join(),bank);
  }
  group('air');
  for(const p of nodes){
    const key=p.join(),color=marked.has(key)?(marked.get(key)==='A'?col.sea:col.gold):col.rail;
    box(p,[.42,.42,.42],color);
    for(let i=0;i<3;i++){
      const q=shift(p,i,1);
      if(unique.has(q.join()))bar(p,q,.17,col.rail);
    }
  }
  for(const bank of state.circuit){
    const path=paths[bank],paint=bank==='A'?col.sea:col.gold;
    for(let i=1;i<path.length;i++)bar(path[i-1],path[i],.34,paint);
    box(path[0],[1,1,1],paint);
  }
  for(const m of Object.values(mods).concat(bays.flatMap(b=>b.air))){
    group('air');
    box(m.vent,[.83,.83,.83],m===vent?col.red:col.skin);
    bar(m.vent,m.tap,.26,col.sea);
  }
}
function makeScene(){
  scene=[];tags=[''];tagMap=new Map();
  const mode=state.mode;
  if(mode==='ship'){mesh(()=>capsule());return}
  if(mode==='room'){mesh(()=>roomHull(room()));return}
  if(mode==='air'){mesh(lifeLines);return}
  if(mode==='station'&&state.focus&&state.sel!=='all'){
    const id=state.sel,b=bayById(id);
    mesh(()=>{
      if(b){hangar(b,true);capsule(b)}
      else if(mods[id])frames(mods[id]);
      else if(plan.bras[id])arm(id,plan.bras[id]);
      else hardware(ext.find(o=>o.id===id));
      for(const c of cams)if(c.ancrage===id)cameraBlock(c);
    });
    return;
  }
  const evacuate=mode==='flight';
  mesh(()=>{
    for(const o of ext){
      if(evacuate && (o.type==='Treillis'||o.type==='Voilure'||o.type==='Radiateur'||o.type==='Chape'||o.lo[2]>=7))continue;
      hardware(o);
    }
    for(const m of Object.values(mods))frames(m);
    for(const [name,pts] of Object.entries(plan.bras))if(!evacuate||name==='ERA')arm(name,pts);
    for(const b of bays)hangar(b,evacuate&&b===bay());
    for(const c of cams){
      if(evacuate&&!mods[c.ancrage]&&!bayById(c.ancrage))continue;
      cameraBlock(c);
    }
  });
  if(evacuate){
    doors(bay());
    mesh(()=>capsule(bay()),flightPos);
  }
}
