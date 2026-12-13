const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
const {pathToFileURL}=require('node:url');
// Les captures de contrôle restent dans les artefacts locaux du projet.
process.chdir(__dirname);
const revision=process.argv.includes('--r04')?'R04':'R03';
require('node:fs').mkdirSync('../../artifacts/iss-conception', {recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 try {
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith('file:')) errors.push(r.url())});
 await page.goto(pathToFileURL(path.resolve('../../docs/ISS/'+revision+'/ISS-atlas.html')).href);
 const capture='../../artifacts/iss-conception/'+revision.toLowerCase()+'-';
 assert.deepEqual(errors,[]);await page.screenshot({path:capture+'desktop.png'});
 await page.setDefaultTimeout(4600);
 const save=async name=>page.screenshot({path:capture+name+'.png',fullPage:true});
 if(revision==='R04'){
   assert((await page.textContent('#rPanel')).includes('Leonardo'));
   for(let i=0;i<3;i++){
     await page.selectOption('#podChoice',String(i));
     for(const kind of ['accès','A','B']){
       await page.click('[data-planroute="'+kind+'"]');
       const count=kind==='accès'?1:2;
       assert.equal(await page.locator('#rInfo details.track').count(),count);
       assert.equal(await page.locator('#fig [data-track]').count(),count*2);
     }
     const numbers=(await page.textContent('#rPanel')).replace(/\s/g,'');
     for(const s of ['63662,8kg','670135','27721','3867','5546','42/194','755,5s','15min']){
       assert(numbers.includes(s),s);
     }
     await page.click('#landing summary');
     assert.equal(await page.locator('#landing dl > div').count(),6);
     if(i===1)await save('air');
   }
   await page.click('[data-planroute="accès"]');
   await page.click('[data-view="8"]');
 }
 assert.equal(await page.locator('#allCams option').count(),54);
 for(let i=0;i<54;i++){
   await page.selectOption('#allCams',String(i));
   const name=await page.textContent('#rPanel .codebox');
   assert(name.startsWith('ISS CAM-'+String(i+1).padStart(2,'0')+' '));
   assert.equal(await page.locator('#camkeys button').count(),9);
   assert.equal(await page.getAttribute('#camkeys button[aria-pressed=true]','data-shot'),String(i));
 }
 await page.selectOption('#camPage','1');
 await page.click('#camkeys button[data-shot="11"]');await page.click('[data-scope]');
 await save('zoom');
 for(let i=0;i<3;i++){
    await page.click('nav button[data-view="9"]');await page.selectOption('#podChoice',String(i));
    assert((await page.textContent('#rPanel h2')).startsWith('CS0'+(i+1)));
    if(i===2)await save('hangar');
    await page.click('#rPanel [data-feed="'+(46+i*3)+'"]');
    assert.equal(await page.locator('#allCams').inputValue(),String(46+i*3));
 }
 await page.click('nav button[data-view="9"]');
 for(let i=1;i<=2;i++){
   await page.click('[data-diagram="'+i+'"]');
   const parts=await page.evaluate(()=>{
     const ids=new Set();
     const limit=podView===1?7:8;
     for(let j=-limit;j<=limit;j++){
       cut=j;draw();
       for(const el of document.querySelectorAll('g[data-part]'))ids.add(el.dataset.part);
     }cut=0;draw();
     return [ids.size,rescue.capsule.pieces.length]
   });
   assert.equal(parts[0],parts[1]);
   await page.locator('[data-part]').first().click();assert((await page.textContent('#rInfo')).includes('Origine'));
   if(i===1)await save('cabin');
 }
 await page.click('[data-diagram="3"]');await save('ship3d');
 await page.click('[data-yaw]');await page.click('[data-bottom]');
 assert(await page.locator('#fig polygon[data-part]').count()>300);
 await page.click('nav button[data-view="0"]');
 const names=await page.locator('#picker option').evaluateAll(l=>l.map(o=>[o.value,o.textContent.split('·')[1].trim()]));
 assert.equal(names.length,22);
 for(const [k,n] of names){
    await page.selectOption('#picker',k);
    assert.equal(await page.textContent('#module'),n);
    assert.equal(await page.textContent('#code'),k);
    assert.equal(await page.locator('#path button').last().getAttribute('data-key'),k);
    assert.equal(await page.locator('#path button').first().getAttribute('data-key'),'U');
 }
 await page.click('#rotate');await page.click('#flip');await page.click('#zoom');
 assert.equal(await page.textContent('#zoom'),'Reculer');await page.click('#zoom');await page.click('#flip');
 for(let i=0;i<3;i++)await page.click('#rotate');
 for(let i=1;i<=5;i++){
    await page.click('nav button[data-view="'+i+'"]');
    assert(await page.locator('#fig svg').count());
    assert.equal(await page.locator('#fig .room[aria-pressed=true]').count(),1);
    if(i===1||i===3)await page.locator('#stage').screenshot({path:capture+'view'+i+'.png'});
 }
 await page.click('#fig [data-key=V]');assert.equal(await page.textContent('#module'),'Cupola');
 await page.locator('#fig [data-key=T]').focus();await page.keyboard.press('Enter');assert.equal(await page.textContent('#module'),'Tranquility');await page.click('#path [data-key=U]');
 await page.selectOption('#picker','J');assert.equal(await page.locator('#path button').count(),6);
 await page.click('[data-view="6"]');
 const totals=await page.evaluate(()=>{
    let all=0,lieux=0,v=0,fen=0;
    for(const k of Object.keys(M)){
      pick(k);
      for(let b=0;b<5;b++){
        document.querySelector('[data-layer="'+b+'"]').click();
        const t=[...document.querySelectorAll('.voxel')].map(c=>c.dataset.info);
        all+=t.length;lieux+=t.filter(n=>n.includes('Lit ')).length;v+=t.filter(n=>n.includes('Évent')).length;fen+=t.filter(n=>n.includes('Baie')).length;
      }
    }
    return [all,lieux,v,fen];
 });
 assert.deepEqual(totals,[4025,7,22,7]);console.log('Cellules / lits / évents / vitres',totals);
 await page.selectOption('#picker','H');await page.locator('.voxel[data-info*="Lit 1"]').click();
 assert((await page.textContent('#status')).includes('-1 / 15 / 0'));
 await page.locator('#stage').screenshot({path:capture+'slice.png'});
 await page.click('[data-view="7"]');
 await page.selectOption('#picker','J');
 await page.locator('#stage').screenshot({path:capture+'circuit.png'});
 for(const [k,n] of names){
   await page.selectOption('#picker',k);
   assert.equal(await page.locator('#routes details').count(),2);
   const [a,b]=await page.locator('#routes details').evaluateAll(l=>l.map(t=>[...t.querySelectorAll('.steps div')].map(d=>d.lastChild.textContent.trim())));
   assert.deepEqual(a.filter(p=>b.includes(p)),[a.at(-1)]);
   assert.equal(a.at(-1),b.at(-1));
   assert((await page.textContent('#gasbox')).includes(a.at(-1)));
 }
 for(const b of ['B','A','AB']){
   await page.click('button[data-bank="'+b+'"]');
   assert.equal(await page.locator('svg polyline').count(),b.length);
   await page.click('#orient');
 }
 await page.click('summary >> nth=0');
 await page.setViewportSize({width:375,height:812});await page.selectOption('#picker','N');
 await page.screenshot({path:capture+'mobile.png',fullPage:true});
 for(let i=0;i<10;i++){
   await page.click('button[data-view="'+i+'"]');
   if(i===9||i===8)await save('mobile-'+i);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Débordement, vue '+i);
 }
 assert.deepEqual(errors,[]);console.log('22 fiches, 10 vues, 54 caméras, 3 capsules, 32 coupes de capsule, 44 tracés et 110 coupes, clavier et souris, pivots, parcours intérieur, mobile, hors ligne OK')
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
