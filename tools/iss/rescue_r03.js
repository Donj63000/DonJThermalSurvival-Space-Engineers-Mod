let selectedCam=0, selectedBay=0, podView=0, cut=0, selectedPart='', closeUp=false;
const trimNum=n=>n.toLocaleString('fr-FR',{maximumFractionDigits:2});
const kv=pairs=>'<dl>'+pairs.map(([label,value])=>'<div><dt>'+label+'</dt><dd>'+value+'</dd></div>').join('')+'</dl>';
const btn=(action,v,label,on)=>'<button data-'+action+'="'+v+'" aria-pressed="'+(!!on)+'">'+label+'</button>';
const selectList=(id,labels,index,title)=>'<select aria-label="'+title+'" id="'+id+'">'+labels.map((v,i)=>'<option value="'+i+'"'+(i===index?' selected':'')+'>'+v+'</option>').join('')+'</select>';
const marker=(xx,yy,r,c,s='#0a2638')=>'<circle cx="'+xx+'" cy="'+yy+'" r="'+r+'" fill="'+c+'" stroke="'+s+'" stroke-width="'+(r*.17)+'"/>';
const legendR=rows=>rows.map(([t,c])=>'<span><i style="background:'+c+'"></i>'+t+'</span>').join('');
const gasC='#60e2c7',selC='#ffb15e',dimC='#becfdd';
function overview(c,targetBay){
 const d=c?.sens||'+X',A=d.endsWith('Z')?[1,2]:[0,1];
 const project=p=>[p[A[0]],-p[A[1]]];
 const spot=c?c.pos:targetBay.axe;
 const [x,y]=project(spot);
 const origin=project([0,0,0]),v=project([0,1,2].map(n=>d[1]==='XYZ'[n]?(d[0]==='+'?1:-1):0));
 let str='',marks='';
 const groupBox=(o,col,edge,rad=.18)=>{
    const [a,b]=project(o.lo),[u,w]=project(o.hi);
    return rect(a-.47,w-.47,u-a+.94,b-w+.94,col,edge,.09,rad);
 };
 for(let obj of data.exterieur){
    let ty=obj.type;
    const col=ty==='Voilure'||ty==='Solaire russe'?'#224c70':ty==='Radiateur'?'#7693a5':ty==='Treillis'?'#49718b':'#986844';
    str+=groupBox(obj,col,'#6589a0');
    if(ty==='Voilure'&&A[1]===1){
      let a=obj.lo[0],b=-obj.hi[1]-.5;
      for(let j=1;j<13;j+=2)str+=line([a+j-.5,b],[a+j-.5,b+40],'#427196',.09);
      for(let j=4;j<40;j+=4)str+=line([a-.5,b+j],[a+12.5,b+j],'#6084a2',.1);
      str+=line([a+6,b],[a+6,b+40],'#e2a353',.43);
    }
 }
 for(const m of Object.values(M).sort((a,b)=>a.center[2]-b.center[2])){
    str+=groupBox(m,C[m.kind]+'eb','#b6d6e0',.85);
 }
 for(let pts of Object.values(data.bras)){
    for(let i=1;i<pts.length;i++)str+=line(project(pts[i-1]),project(pts[i]),'#adbac8',.54);
 }
 for(const b of rescue.hangars){
    const focus=b.id===targetBay?.id;
    const [u,v]=project(b.axe);
    str+=groupBox(b,focus?selC:'#975332','#ffcf95');
    if(A[1]===1){
      str+=textAt(u-4.5*b.signe,v+.61,b.id,focus?'#142e3f':'white',1.9);
      if(!c){
        let X=b.signe*66;
        str+=line([u,v],[X,v],focus?selC:'#bd8b61',focus?.55:.23);
        str+=line([X-3*b.signe,v-1.6],[X,v],selC,.38)+line([X-3*b.signe,v+1.6],[X,v],selC,.38);
      }
    }
 }
 if(!c)return typeof evacuationMap==='function'?evacuationMap(str,targetBay,project):svg([-70,-52,140,96],str);
 const L=closeUp?12:19, width=L*Math.tan(Math.PI/6),end=[x+v[0]*L,y+v[1]*L];
 let fan=[[x,y],[end[0]-v[1]*width,end[1]+v[0]*width],[end[0]+v[1]*width,end[1]-v[0]*width]];
 str+='<polygon points="'+fan.map(p=>p.join(',')).join(' ')+'" fill="#ffb15e3d" stroke="#ffc783" stroke-width=".19"/>'+line([x,y],end,'#fff1c8',.25);
 const target=project(c.cible);
 if(Math.hypot(target[0]-x,target[1]-y)<L+3)str+=marker(...target,.51,'#fff');
 let sorted=rescue.cameras.map((item,i)=>({item,i})).sort((a,b)=>+(a.item.page===c.page)-+(b.item.page===c.page));
 for(const {item,i} of sorted){
   if(i===selectedCam)continue;
   const [u,vv]=project(item.pos),same=item.page===c.page;
   const radius=closeUp?(same?.68:.33):(same?1.52:.48);
   marks+='<g data-shot="'+i+'"><title>'+item.nom+'</title>'+marker(u,vv,radius,same?gasC:'#97b9d1')+(same?textAt(u,vv+radius*.42,item.touche,'#153142',radius*1.25):'')+'</g>';
 }
 let r=closeUp?.92:1.94;
 marks+=marker(x,y,r,selC,'white')+textAt(x,y+r*.42,c.touche,'#1c3446',r*1.24);
 let vb=closeUp?[x-19+v[0]*5,y-14+v[1]*5,38,28]:A[1]===1?[-77,-55,154,111]:[-58,-38,116,85];
 return svg(vb,str+marks);
}
function monitor(){
 let c=rescue.cameras[selectedCam];
 $('rTools').innerHTML=selectList('camPage',rescue.pages.map((p,i)=>(i+1)+' · '+p),c.page-1,'Barre de raccourcis')+
   btn('scope',1,closeUp?'Vue générale':'Agrandir le secteur',closeUp);
 $('fig').innerHTML=overview(c);
 $('caption').textContent=c.id+'    /    '+c.secteur.toUpperCase()+'     •     '+(c.sens[1]==='Z'?'PROFIL Y / Z':'PLAN X / Y');
 $('status').textContent='Barre '+c.page+'   /   touche '+c.touche+'     ·     Axe '+c.sens+'     ·     Cône de calcul de 60°';
 $('key').innerHTML=legendR([['Caméra sélectionnée',selC],['Même barre',gasC],['Autres caméras','#97b9d1'],['Hangars','#975332']]);
 let keys=rescue.cameras.map((o,i)=>o.page===c.page?btn('shot',i,'<b>'+o.touche+'</b><span>'+o.secteur+'</span>',selectedCam===i):'').join('');
 $('rInfo').innerHTML='<small>Barre '+c.page+' · '+c.groupe+' · Cupola et Zvezda</small><div id="camkeys">'+keys+'</div><p class="hint">Le cône illustre la direction de visée dans la projection. Sa longueur est indicative. Certaines positions se superposent. Les neuf touches permettent toujours une sélection précise.</p>';
 $('rPanel').innerHTML='<label class="small" for="allCams">54 caméras fixes</label>'+
  selectList('allCams',rescue.cameras.map(o=>o.nom),selectedCam,'Caméra de la station')+
  '<h2>'+c.secteur+'</h2><p class="hint">Nom à reprendre dans le terminal</p><div class="codebox">'+c.nom+'</div><div class="callout">'+c.mission+'</div>'+
  kv([['Emplacement X / Y / Z',pt(c.pos)],['Appui arrière',pt(c.support)],['Support',c.ancrage],['Orientation',c.sens],['Point visé',pt(c.cible)],['Écart à l’axe',trimNum(c.angle_deg)+'°']])+
  '<h3>Commandes identiques aux deux postes</h3>'+kv(rescue.postes.map(p=>[p.nom,pt(p.pos)]))+
  '<p class="hint">Prévoir l’action « Voir » sur la barre '+c.page+', touche '+c.touche+'. Une vue active par joueur. Le plan ne diffuse aucune vidéo. Contrôler les angles morts et les masques mobiles sur le prototype.</p>'+
  '<h3>Accès rapide</h3>'+btn('shot',(selectedCam+53)%54,'Précédente')+btn('shot',(selectedCam+1)%54,'Suivante')+btn('view',9,'Voir les capsules');
}
function shipSlice(){
 const top=podView===1,axis=top?1:2,depth=top?2:1,items=rescue.capsule.pieces;
 let points='',labels='',outline='',mid=top?9:8;
 const visible=items.filter(o=>o.lo[depth]<=cut&&o.hi[depth]>=cut);
 const names={'Pilotage':'PIL','Kit de survie':'KIT','Siège 1':'1','Siège 2':'2','Siège 3':'3',
   'Vivres et secours':'REP','Glace et pièces':'GL','Prise de recharge':'R','Antenne':'A'};
 const tag=o=>names[o.nom]||(o.nom.includes('H₂')?'H₂':o.nom.startsWith('O₂')?'O₂':o.nom.includes('Portance')?'↑':o.nom.startsWith('Batterie')?'B':o.nom.startsWith('Porte')?'SAS':o.nom.startsWith('Évent')?'V':o.nom.startsWith('Parachute')?'T':o.nom.startsWith('Générateur')?'G':'');
 const room=(x,y,w,h)=>rect(x,mid-y,w,h,'#37657a40','#5c9ab7',.035,.13);
 if(Math.abs(cut)<=2)outline+=room(-.5,top?3.5:2.5,7,top?7:6);
 if((top&&cut>=-3&&cut<=4)||(!top&&Math.abs(cut)<=5))outline+=room(5.5,top?5.5:4.5,14,top?11:8);
 for(let i=0;i<25;i++){
  for(let j=-(mid-1);j<=mid-1;j++){
    outline+=rect(i-.48,mid-j-.48,.96,.96,'#16384b33','#466074',.012);
  }
  if(i%2===0)labels+=textAt(i,mid*2+.18,i,dimC,.47);
 }
 for(let j=1-mid;j<mid;j+=2)labels+=textAt(-1.35,mid-j+.15,j,dimC,.47);
 for(let o of visible){
   const x=o.lo[0]-.48,y=mid-o.hi[axis]-.48,w=o.hi[0]-o.lo[0]+.96,h=o.hi[axis]-o.lo[axis]+.96;
   let selected=o.ref===selectedPart;
   points+='<g data-part="'+o.ref+'"><title>'+o.nom+'   ·   '+pt(o.lo)+'</title>'+rect(x,y,w,h,selected?selC:rescue.capsule.couleurs[o.categorie],selected?'white':'#bbdfeb',selected?.09:.028,.085)+textAt(x+w/2,y+h/2+.18,tag(o),selected?'#172d44':'white',Math.min(w*.41,.63))+'</g>';
 }
 labels+=textAt(3,.24,'POUPE',gasC,.51)+textAt(21,.24,'NEZ  +i',gasC,.51);
 return svg([-2,-.33,27.2,mid*2+1],outline+points+labels);
}
let craftAngle=0, craftUp=1;
function capsuleIso(){
 const theta=(36+craftAngle*90)*Math.PI/180,cs=Math.cos(theta),sn=Math.sin(theta);
 const eye=[sn*.85,-cs*.85,.527*craftUp],proj=([x,y,z])=>[x*cs+y*sn,(x*sn-y*cs)*.527*craftUp-z*.85];
 const pieces=rescue.capsule.pieces,lookup=new Map(),faces=[],points=[];
 const sign=eye.map(Math.sign);
 for(const e of pieces){
   for(let i=e.lo[0];i<=e.hi[0];i++)for(let j=e.lo[1];j<=e.hi[1];j++)for(let k=e.lo[2];k<=e.hi[2];k++)lookup.set([i,j,k].join(),[e,[i,j,k]]);
 }
 for(let [e,p] of lookup.values())for(let a=0;a<3;a++){
   const q=p.slice();q[a]+=sign[a];
   if(lookup.has(q.join()))continue;
   const b=(a+1)%3,c=(a+2)%3;
   const side=[[0,0],[1,0],[1,1],[0,1]].map(([u,v])=>{
     const x=p.slice();x[a]+=sign[a]*.5;x[b]+=u-.5;x[c]+=v-.5;
     const r=proj(x);points.push(r);return r;
   });
   const palettes={'Peau':'#d7e3e5','Conduite':'#629293','Structure':'#8199a8','Gaz':'#6192bf','Sécurité':'#d47c56','Électricité':'#756fb5'};
   let base=palettes[e.categorie]||rescue.capsule.couleurs[e.categorie];
   if(e.bloc==='SmallWindow3x3Flat')base='#3998a6';
   if(e.bloc==='SmallBlockSolarPanel')base='#295591';
   if(e.bloc==='SmallBlockArmorBlock'&&(p[0]===6||p[0]===18))base='#ef9150';
   if(e.ref===selectedPart)base='#ffd179';
   const tone=shade(base,[.81,.68,1.05][a]);
   const poly='<polygon data-part="'+e.ref+'" points="'+side.map(z=>z.map(fn).join(',')).join(' ')+'" fill="'+tone+'" stroke="'+shade(tone,.79)+'" stroke-width=".029"><title>'+e.ref+' · '+e.nom+'</title></polygon>';
   faces.push([p.reduce((t,v,i)=>t+v*eye[i],0)+Math.abs(eye[a])*.5,poly]);
 }
 return svg(bounds(points,1.2),faces.sort((a,b)=>a[0]-b[0]).map(f=>f[1]).join(''));
}

function ships(){
 const bay=rescue.hangars[selectedBay],s=rescue.capsule,f=rescue.calcul;
 const n=bay.vaisseau,kind=['Implantation','Coupe horizontale','Coupe de profil','Vaisseau 3D'][podView];
 $('rTools').innerHTML=selectList('podChoice',rescue.hangars.map(b=>b.vaisseau+' · '+b.nom),selectedBay,'Capsule')+
 ['Hangars','Dessus','Profil','Vaisseau 3D'].map((name,i)=>btn('diagram',i,name,podView===i)).join('');
 $('caption').textContent=n+'    /    '+kind.toUpperCase()+'     •     '+(podView===3?'PETITE GRILLE':podView===0?bay.id+'   '+bay.direction:(podView===1?'k':'j')+' = '+cut);
 $('fig').innerHTML=podView===3?capsuleIso():podView?shipSlice():overview(null,bay);
 $('status').textContent=podView?'Choisis un bloc pour afficher son repère et sa position.':'Sortie dans l’axe, vol sans rotation jusqu’au dégagement.';
 $('key').innerHTML=podView?legendR(Object.entries(s.couleurs)):legendR([['Baie sélectionnée',selC],['Autres baies','#975332'],['Trajets de départ','#c98742']]);
 let next='';
 if(podView){
   const max=podView===1?7:8;
   let part=s.pieces.find(o=>o.ref===selectedPart);
   next=(podView===3?'<div>'+btn('yaw',1,'Tourner de 90°')+btn('bottom',1,craftUp===1?'Voir le dessous':'Voir le dessus')+'</div>':'<div class="row"><small>Couche '+(podView===1?'k':'j')+' = '+cut+'</small><div>'+btn('step',-1,'−')+' '+btn('step',0,'Centre')+' '+btn('step',1,'+')+'</div></div><input id="depth" type="range" min="-'+max+'" max="'+max+'" value="'+cut+'" aria-label="Couche de la capsule">')+
      (part?'<p><b>'+part.ref+' · '+part.nom+'</b></p>'+kv([['Bloc',part.bloc],['Origine i / j / k',pt(part.lo)],['Extrémité',pt(part.hi)],['Orientation',part.sens||'—'],['Raccord',part.tap?pt(part.tap):'—'],...(part.axes?[['Axes du modèle',part.axes]]:[])]):'<p class="hint">Les coordonnées sont locales à la capsule. L’axe i va de la poupe vers le nez. Un bloc mesure 0,50 m.</p>');
 }else{
    next='<small>Embarquement · '+bay.id+'</small><p>'+bay.trajet.map(k=>M[k]?.name||k).join(' → ')+' → '+bay.nom+'</p>'+
    '<p class="hint">Accès par une baie pressurisée. Les pressions des deux grilles sont indépendantes. Garder le casque fermé durant le passage du sas. Le connecteur sert au ravitaillement.</p>';
 }
 $('rInfo').innerHTML=next+(typeof routeTools==='function'&&!podView?routeTools(bay):'');
 $('rPanel').innerHTML='<small>'+bay.id+'  /  '+M[bay.parent].name+'</small><h2>'+n+' · '+bay.nom+'</h2><div class="statrow"><span>4 places</span><span>24 h</span><span>500 km</span></div>'+
 '<p class="hint">Pilote et trois passagers. Objectif local vers une planète habitable repérée, au plus 1 g avec atmosphère. Aucun point d’arrivée réel n’est enregistré.</p>'+
 '<h3>Accès et sortie · grande grille</h3>'+kv([['Porte module',pt(bay.porte)],['Porte hangar',pt(bay.entree)],['Prise de recharge',pt(bay.connecteur)],['Seuil de départ',pt(bay.axe)],['Dégagement',pt(bay.sortie)]])+
 '<p>'+['Embarquement','Sortie','Dégagement'].map((t,i)=>btn('feed',45+3*selectedBay+i,t)).join('')+'</p>'+
 '<h3>Budget de mission par capsule</h3>'+kv([['Masse à vide',trimNum(s.masse_nue)+' kg'],['Masse plafond','75 000 kg'],['H₂ prévu / au départ',trimNum(f.H2_budget_L)+' / 900 000 L'],['O₂ prévu / au départ',trimNum(f.O2_budget_L)+' / 90 000 L'],['Énergie / au départ',trimNum(f.consommation_kWh)+' / '+trimNum(f.batterie_depart_kWh)+' kWh'],['Coût',trimNum(s.pcu)+' PCU']])+
 '<div class="callout">Les 24 h incluent le vol. La croisière se fait sur inertie. Le budget prévoit '+(f.temps_gravite_s/60)+' min sous gravité. Ces chiffres restent à confirmer en vol.</div>'+
 (typeof landingPanel==='function'?landingPanel(s,f,bay):'')+
 '<details><summary>Caméras de bord · barre 2</summary>'+kv(s.pieces.filter(o=>o.categorie==='Caméra').map(o=>[n+' '+o.nom+' | '+o.sens,pt(o.lo)]))+'</details>'+
 '<details><summary>Alertes et parachutes</summary>'+rescue.alertes.map(([a,b,c,t])=>'<p class="hint"><b>'+a+' · '+c+'</b> '+t+'</p>').join('')+'</details>'+
 '<details><summary>Procédure complète</summary><ol>'+rescue.procedures.map(([a,b,c,t])=>'<li><b>'+b+'</b> '+t+'</li>').join('')+'</ol></details>';
}
function rescueView(){
 const yes=view>=8;
 $('rPanel').hidden=$('rInfo').hidden=$('rTools').hidden=!yes;
 $('base').hidden=document.querySelector('.route').hidden=yes;
 document.querySelector('section').classList.toggle('inspect',yes);
 if(view===8)monitor();
 if(view===9)ships();
 return yes;
}
document.addEventListener('click',e=>{
 const hit=e.target.closest('[data-shot],[data-diagram],[data-scope],[data-step],[data-part],[data-feed],[data-yaw],[data-bottom]');
 if(!hit)return;
 const d=hit.dataset;
 if(d.shot!==undefined)selectedCam=+d.shot;
 if(d.feed!==undefined){selectedCam=+d.feed;closeUp=true;view=8}
 if(d.scope!==undefined)closeUp=!closeUp;
 if(d.diagram!==undefined){podView=+d.diagram;cut=0;selectedPart=''}
 if(d.step!==undefined){const lim=podView===1?7:8;cut=+d.step?Math.max(-lim,Math.min(lim,cut+Number(d.step))):0;selectedPart=''}
 if(d.yaw)craftAngle=(craftAngle+1)%4;
 if(d.bottom)craftUp=-craftUp;
 if(d.part)selectedPart=d.part;
 draw();
});
document.addEventListener('change',e=>{
 const id=e.target.id,v=Number(e.target.value);
 if(id==='camPage')selectedCam=v*9;
 else if(id==='allCams')selectedCam=v;
 else if(id==='podChoice')selectedBay=v;
 else if(id==='depth'){cut=v;selectedPart=''}
 else return;
 draw();$(id)?.focus({preventScroll:true});
});
