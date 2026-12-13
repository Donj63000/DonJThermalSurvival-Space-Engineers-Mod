// Je vérifie les deux modes d’affichage dans Edge sans lancer Space Engineers.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const out=path.resolve(__dirname,'../../../artifacts/iss-conception');
const viewer=path.resolve(__dirname,'../../../docs/ISS/ISS-maquette-R04.html');
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 try {
 const errors=[];
 const page=await browser.newPage({viewport:{width:1380,height:902}});
 page.setDefaultTimeout(5000);
 page.on('pageerror',e=>{errors.push(e.message);console.log(String(e.stack).slice(0,400))});
 // Le conteneur de prévisualisation propose une police d'icônes facultative.
 // Je bloque tout chargement distant, y compris cette ressource du conteneur.
 await page.route(/^https?:/,route=>{
   const url=route.request().url();
   if(!page.url().endsWith('visu3d.html') || !url.startsWith('https://unpkg.com/lucide@'))errors.push('Requête externe '+url);
   return route.abort();
 });
 const open=async f=>{await page.goto(pathToFileURL(f).href)};
 const save=async name=>page.screenshot({path:path.join(out,'modele-'+name+'.png'),fullPage:true});
 const ready=async surface=>{
   await surface.locator('#im-canvas').evaluate(async c=>{
     await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
   });
   assert.deepEqual(errors,[]);
 };
 await open(viewer);
 await ready(page);
 await save('station');
 console.log('Station',await page.locator('#im-canvas').evaluate(c=>[c.width,c.height]));
 const signature=async surface=>surface.locator('#im-canvas').evaluate(c=>{
   const v=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
   let hash=0;for(let i=0;i<v.length;i+=448)hash=(Math.imul(hash,31)+v[i]+3*v[i+1])|0;
   return hash;
 });
 const terrain=await page.locator('#im-canvas').boundingBox();
 const x=terrain.x+terrain.width/2,y=terrain.y+terrain.height/2;
 const first=await signature(page);
 await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+95,y+48,{steps:5});await page.mouse.up();
 await ready(page);
 const second=await signature(page);
 assert.notEqual(first,second);
 await page.mouse.wheel(0,-360);await ready(page);assert.notEqual(second,await signature(page));
 await page.mouse.down({button:'right'});await page.mouse.move(x+140,y);await page.mouse.up({button:'right'});
 await page.click('#im-frame');
 await page.selectOption('#im-obj','H02');await ready(page);await save('bay');
 assert.match(await page.textContent('#im-name'),/Boréale/);
 await page.click('#im-frame');await ready(page);
 assert.equal(await page.inputValue('#im-obj'),'all');
 for(const mode of ['room','ship','flight','air','camera']){
   await page.selectOption('#im-mode',mode);
   await ready(page);
   await save(mode);
   if(mode==='room'){
     assert.equal(await page.locator('#im-obj option').count(),22);
     for(const id of ['U','T','L','W','N','V','H']){
       await page.selectOption('#im-obj',id);await ready(page);
       assert((await page.textContent('#im-data')).includes('cellules'));
     }
   }
   if(mode==='ship'){
     const setDepth=async value=>page.locator('#im-depth').evaluate((e,v)=>{
       e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));
     },value);
     for(const k of ['0','1','2']){
       await page.selectOption('#im-plane',k);
       await setDepth(0);await ready(page);
       assert.match(await page.textContent('#im-section'),/ = 0/);
     }
     await save('cabine');
     await page.locator('#im-canvas').click();
     assert.match(await page.textContent('#im-name'),/B[0-9]{4}/);
     await setDepth(7);await page.check('#im-net');await ready(page);
     assert.match(await page.textContent('#im-data'),/194/);
   }
   if(mode==='flight'){
     for(const k of ['0','1','2']){
       await page.selectOption('#im-obj',k);
       await page.locator('#im-clock').fill('1000');await ready(page);
       assert.match(await page.textContent('#im-step'),/185 m/);
     }
     await page.selectOption('#im-obj','1');
     await page.click('#im-play');await page.waitForFunction(()=>+document.getElementById('im-clock').value>0);
     await page.click('#im-play');assert.equal(await page.textContent('#im-play'),'Reprendre');
     await page.check('#im-follow');
     await page.locator('#im-clock').fill('620');await ready(page);await save('sortie');
     assert.match(await page.textContent('#im-name'),/Leonardo/);
   }
   if(mode==='air'){
     assert.equal(await page.locator('#im-obj option').count(),25);
     await page.selectOption('#im-obj','H02');
     await page.selectOption('#im-inlet','1');
     for(const bank of ['A','B','AB']){
       await page.selectOption('#im-circuit',bank);await ready(page);
       assert((await page.textContent('#im-data')).startsWith(bank[0]));
     }
   }
   if(mode==='camera'){
     assert.equal(await page.locator('#im-obj option').count(),54);
     for(const k of [4,5,21,25,45,48,53]){
       await page.selectOption('#im-obj',String(k));await ready(page);
       assert.match(await page.textContent('#im-name'),new RegExp('CAM-'+String(k+1).padStart(2,'0')));
     }
   }
 }
 await page.setViewportSize({width:375,height:812});
 for(const m of ['ship','room','camera','air','flight','station']){
   await page.selectOption('#im-mode',m);await ready(page);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Affichage mobile '+m);
 }
 await save('mobile');
 if(!process.argv.includes('--integre')){
   assert.deepEqual(errors,[]);
   console.log('Six modes vérifiés sur ordinateur et mobile.');
   return;
 }
 await page.setViewportSize({width:736,height:760});
 await open(path.join(out,'visu3d.html'));
 const inline=page.frameLocator('iframe');
 await ready(inline);
 await save('inline');
 await inline.locator('#im-mode').selectOption('flight');
 await inline.locator('#im-obj').selectOption('2');
 await inline.locator('#im-clock').fill('1000');
 await ready(inline);
 assert.match(await inline.locator('#im-step').textContent(),/185 m/);
 for(const m of ['room','ship','flight','camera','air','station']){
   await page.setViewportSize({width:352,height:840});
   await inline.locator('#im-mode').selectOption(m);await ready(inline);
   assert(await inline.locator('#iss-v04').evaluate(r=>r.scrollWidth<=r.clientWidth+1),'Vue compacte '+m);
 }
 console.log('Rotation, zoom, déplacements, commandes, coupes, 3 départs, capteurs, circuits, affichages mobile et intégré validés.');
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
