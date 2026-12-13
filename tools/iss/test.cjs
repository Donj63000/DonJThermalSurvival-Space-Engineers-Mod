const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
const {pathToFileURL}=require('node:url');
// Les captures de contrôle restent dans les artefacts locaux du projet.
process.chdir(__dirname);
require('node:fs').mkdirSync('../../artifacts/iss-conception', {recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 try {
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith('file:')) errors.push(r.url())});
 await page.goto(pathToFileURL(path.resolve('../../docs/ISS/R02/ISS-atlas.html')).href);
 assert.deepEqual(errors,[]);await page.screenshot({path:'../../artifacts/iss-conception/r02-desktop.png'});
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
    await page.click('button[data-view="'+i+'"]');
    assert(await page.locator('#fig svg').count());
    assert.equal(await page.locator('#fig .room[aria-pressed=true]').count(),1);
    if(i===1||i===3)await page.locator('#stage').screenshot({path:'../../artifacts/iss-conception/r02-view'+i+'.png'});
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
 await page.locator('#stage').screenshot({path:'../../artifacts/iss-conception/r02-slice.png'});
 await page.click('[data-view="7"]');
 await page.selectOption('#picker','J');
 await page.locator('#stage').screenshot({path:'../../artifacts/iss-conception/r02-circuit.png'});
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
 await page.screenshot({path:'../../artifacts/iss-conception/r02-mobile.png',fullPage:true});
 for(let i=0;i<8;i++){
   await page.click('button[data-view="'+i+'"]');
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Débordement, vue '+i);
 }
 assert.deepEqual(errors,[]);console.log('22 fiches, 8 vues, 44 tracés et 110 coupes, clavier et souris, pivots, parcours intérieur, mobile, hors ligne OK')
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
