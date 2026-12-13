// Le chemin de marche, les conduites et les axes de départ sont trois tracés distincts.
let overlayBay = 'accès';
function evacuationMap(str,bay,project){
  const tracks = overlayBay==='accès' ? [bay.marche] : bay.air.map(e=>e.trajets[overlayBay]);
  for(const [i,t] of tracks.entries()){
    const color=i?'#fff095':gasC;
    const points=t.map(p=>project(p).join(',')).join(' ');
    for(const [stroke,width] of [['#092c43',1.22],[color,.63]]){
      str+='<polyline data-track="'+i+'" points="'+points+'" fill="none" stroke="'+stroke+'" stroke-linejoin="round" stroke-width="'+width+'"/>';
    }
    str+=marker(...project(t[0]),1.2,color)+marker(...project(t.at(-1)),1.05,color);
  }
  return svg([-70,-52,140,96],str);
}

function routeTools(bay){
  let controls=['accès','A','B'].map((key,i)=>btn('planroute',key,['Trajet à pied','Air · Tranquility','Air · Zvezda'][i],overlayBay===key)).join(' ');
  let legend=overlayBay==='accès'?'De Unity au seuil. Les trois parcours quittent Unity par des portes différentes.':
      'Arrivées du banc '+overlayBay+' vers les deux évents du hangar. Les portions superposées se lisent en coordonnées X / Y / Z.';
  const tracks=overlayBay==='accès'?[bay.marche]:bay.air.map(e=>e.trajets[overlayBay]);
  return '<div>'+controls+'</div><p class="hint">'+legend+'</p>'+tracks.map((path,i)=>
     '<details class="track"><summary>'+(overlayBay==='accès'?'Passage intérieur':'Évent '+(i+1))+' · '+path.length+
     ' cellules</summary><p class="hint">'+path.map(p=>pt(p)).join(' → ')+'</p></details>').join('');
}

function landingPanel(ship,f,bay){
  return '<h3>Départ et freinage</h3>'+kv([['Repère pilote local',pt(bay.gps)],
    ['Ions avant / frein','2 / 2'],['Arrêt à 5 m/s',trimNum(f.arret_ions_m['5'])+' m'],
    ['Raccords / conduites',ship.raccords+' / '+ship.conduites]])+
    '<p class="hint">Rester à 1 m/s dans le portail. Une fois la poupe sortie, garder au moins 45 m libres à 5 m/s. Franchir le repère pilote et contrôler la poupe avant de pivoter.</p>'+
    '<details id="landing"><summary>Descente · '+trimNum(f.profil_s)+' s</summary>'+
    kv(f.profil.map(r=>[trimNum(r.fin_m)+' m',trimNum(r.sortie_m_s)+' m/s']))+
    '<p class="hint">Vitesse visée à la fin de chaque palier. Marge de '+trimNum(f.marge_s)+' s. Prévoir une approche verticale stabilisée avant l’ouverture des dix parachutes.</p></details>';
}

document.addEventListener('click',event=>{
  const hit=event.target.closest('[data-planroute]');
  if(hit){overlayBay=hit.dataset.planroute;draw()}
});
selectedBay=1;
