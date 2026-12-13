// Projection orthographique en coordonnées du plan. Toutes les cotes sont en blocs.
const pi=Math.PI, rad=pi/180, cos=Math.cos, sin=Math.sin;
const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const mul=(a,k)=>[a[0]*k,a[1]*k,a[2]*k];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const unit=a=>mul(a,1/(Math.hypot(...a)||1));
const lerp=(a,b,t)=>add(a,mul(sub(b,a),t));
const center=o=>mul(add(o.lo,o.hi),.5), extent=o=>sub(o.hi,o.lo).map(x=>x+1);
const AX=[[1,0,0],[0,1,0],[0,0,1]],zero=[0,0,0];
const dir=s=>mul(AX['XYZijk'.indexOf(s[1])%3],s[0]==='-'?-1:1);
const shift=(p,k,n)=>add(p,mul(AX[k],n));
const dims=(k,x,y=x,z=x)=>[0,1,2].map(n=>n===k?x:n===(k+1)%3?y:z);
const clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
const pack=(r,g,b)=>(r<<16)|(g<<8)|b;
const mix=(a,b,f)=>pack(Math.round((a>>16)*(1-f)+(b>>16)*f),Math.round((a>>8&255)*(1-f)+(b>>8&255)*f),Math.round((a&255)*(1-f)+(b&255)*f));
const css=c=>'#'+c.toString(16).padStart(6,'0');
const probe=document.createElement('span');
probe.hidden=true;root.appendChild(probe);
const sample=document.createElement('canvas').getContext('2d');
sample.canvas.width=sample.canvas.height=1;
function token(name){
  probe.style.color='var(--'+name+',currentColor)';
  sample.fillStyle=getComputedStyle(probe).color;
  sample.fillRect(0,0,1,1);
  return pack(...sample.getImageData(0,0,1,1).data);
}
let col;
function colors(){
  const paper=token('background'),ink=token('foreground');
  const dark=(paper>>16)+(paper>>8&255)+(paper&255)<372;
  const tint=(a,f=.1)=>mix(a,dark?0x9bd6ff:0x344961,f);
  col={dark, ink, paper, fog:mix(paper,dark?0x183656:0xbad1e6,dark?.66:.43),
    space:mix(paper,dark?0x020817:0xd9e6f0,.8), rail:tint(0x687d96),
    skin:tint(0xdce5eb), silver:tint(0xb1c3d6), white:tint(0xffffff,.07),
    steel:tint(0x435369),shadow:tint(0x122338),glass:tint(0x0d344c),
    gold:tint(0xf4ac49),copper:tint(0xca7330),orange:tint(0xff8247),
    sea:tint(0x16bfb0),ice:tint(0x91e5f7),lilac:tint(0x9b85e4),
    panel:tint(0x173769,.045),panel2:tint(0x214882,.05),cell:tint(0x5886ac),
    blue:tint(0x3389cb),red:tint(0xec5168),green:tint(0x54b895),
    focus:dark?mix(0x56f3da,ink,.12):mix(0x00766b,ink,.14),
    amber:dark?mix(0xffb84f,ink,.08):mix(0xb45209,ink,.12),
    aux:dark?mix(0x90b9ff,ink,.11):mix(0x3458c6,ink,.12)};
}

// Triangles visibles et profondeur par pixel. Cette mémoire sert aussi au pointage.
let scene=[],batch,tag=0,tags=[''],tagMap=new Map();
function group(name){
  if(!tagMap.has(name)){tagMap.set(name,tags.length);tags.push(name)}
  tag=tagMap.get(name);
}
function mesh(build,translation=null){
  batch=[];tag=0;build();
  scene.push({arr:new Float32Array(batch),translation});
  batch=null;
}
function tri(a,b,c,normal,paint){
  batch.push(...a,...b,...c,...normal,paint,tag);
}
function quad(a,b,c,d,normal,paint){
  tri(a,b,c,normal,paint);tri(a,c,d,normal,paint);
}
function box(p,size,paint){
  const u=size.map(x=>Math.max(.0005,x*.5));
  for(let k=0;k<3;k++){
    const i=(k+1)%3,j=(k+2)%3;
    for(const s of [-1,1]){
      const a=shift(p,k,s*u[k]), b=shift(a,i,u[i]), c=shift(a,i,-u[i]);
      quad(shift(b,j,u[j]),shift(b,j,-u[j]),shift(c,j,-u[j]),shift(c,j,u[j]),mul(AX[k],s),paint);
    }
  }
}
function slab(p,k,len,w,h,paint){box(p,dims(k,len,w,h),paint)}
function beam(a,b,r,paint,count=6,r2=r,caps=true){
  const n=unit(sub(b,a)),u=unit(cross(n,Math.abs(n[2])>.94?AX[0]:AX[2])),v=cross(n,u);
  const step=2*pi/count;
  let prev=add(mul(u,cos(-.5*step)),mul(v,sin(-.5*step)));
  let lo=add(a,mul(prev,r)),hi=add(b,mul(prev,r2));
  for(let i=0;i<count;i++){
    const rotation=(i+.5)*step, w=add(mul(u,cos(rotation)),mul(v,sin(rotation)));
    const newLo=add(a,mul(w,r)),newHi=add(b,mul(w,r2));
    const normal=unit(add(mul(add(prev,w),.5),mul(n,(r-r2)/Math.hypot(...sub(a,b)))));
    quad(lo,newLo,newHi,hi,normal,paint);
    if(caps){tri(a,lo,newLo,mul(n,-1),paint);tri(b,hi,newHi,n,paint)}
    lo=newLo;hi=newHi;prev=w;
  }
}
function tube(p,k,len,r,paint,count=12,r2=r){
  beam(shift(p,k,-len/2),shift(p,k,len/2),r,paint,count,r2);
}
function bar(a,b,width,paint){
  const d=sub(b,a);
  if(d.filter(z=>Math.abs(z)>.00001).length<2)box(mul(add(a,b),.5),d.map(z=>Math.max(width,Math.abs(z))),paint);
  else beam(a,b,width*.56,paint,4,width*.56,false);
}
let width=1,height=1,W=0,H=0,dpr=1,R,U,V,scale,origin,depth,ids,pix,bitmap,background;
function camera(){
  const a=state.yaw,b=state.pitch;
  R=[cos(a),sin(a),0];U=[-sin(a)*sin(b),cos(a)*sin(b),cos(b)];
  V=cross(R,U);
}
function screen(p){
  const a=sub(p,origin);
  return [width*.5+dot(R,a)*scale,height*.5-dot(U,a)*scale,dot(V,a)];
}
function sizeBuffer(ratio){
  const b=canvas.parentElement.getBoundingClientRect();
  width=Math.max(1,b.width);height=Math.max(1,b.height);
  dpr=Math.min(ratio,Math.sqrt(4700000/(width*height)));
  const w=Math.round(width*dpr),h=Math.round(height*dpr);
  if(W===w && H===h){pix.fill(0);depth.fill(-1e6);ids.fill(0);return}
  canvas.width=W=w;canvas.height=H=h;
  bitmap=ctx.createImageData(W,H);pix=new Uint32Array(bitmap.data.buffer);
  depth=new Float32Array(W*H);depth.fill(-1e6);
  ids=new Uint16Array(W*H);background=null;
}
// Je balaie le triangle de haut en bas et j’interpole la profondeur aux centres des pixels.
function face(x,y,z,a,b,c,p,q,r,rgba,id){
  if(y>b){let t=x;x=a;a=t;t=y;y=b;b=t;t=z;z=c;c=t}
  if(b>q){let t=a;a=p;p=t;t=b;b=q;q=t;t=c;c=r;r=t}
  if(y>b){let t=x;x=a;a=t;t=y;y=b;b=t;t=z;z=c;c=t}
  const first=Math.max(0,Math.ceil(y)),last=Math.min(H,Math.ceil(q));
  if(last<=first || Math.max(x,a,p)<0 || Math.min(x,a,p)>=W)return;
  const sx=(p-x)/(q-y),sz=(r-z)/(q-y);
  const dist=a-x-(b-y)*sx;
  if(Math.abs(dist)<.00001)return;
  const dz=(c-z-(b-y)*sz)/dist;
  const sa=b>y?(a-x)/(b-y):0,sb=q>b?(p-a)/(q-b):0;
  for(let j=first;j<last;j++){
    const l=x+(j-y)*sx,t=j<b?x+(j-y)*sa:a+(j-b)*sb;
    const start=Math.max(0,Math.ceil(Math.min(l,t))),end=Math.min(W,Math.ceil(Math.max(l,t)));
    let dep=z+(j-y)*sz+(start-l)*dz;
    for(let i=start+j*W,k=end+j*W;i<k;i++,dep+=dz){
      if(dep>depth[i]){depth[i]=dep;pix[i]=rgba;ids[i]=id}
    }
  }
}
function renderMesh(item,hot){
  const t=item.arr,f=scale*dpr,o=sub(origin,item.translation?item.translation():zero);
  const offX=W*.5-dot(o,R)*f,offY=H*.5+dot(o,U)*f,offZ=-dot(o,V);
  const rx=R[0]*f,ry=R[1]*f,ux=-U[0]*f,uy=-U[1]*f,uz=-U[2]*f;
  const vx=V[0],vy=V[1],vz=V[2];
  const sun=unit([-.47,-.36,.81]),half=unit(add(V,sun));
  for(let i=0;i<t.length;i+=14){
    const nx=t[i+9],ny=t[i+10],nz=t[i+11],toEye=nx*vx+ny*vy+nz*vz;
    if(toEye<.00001)continue;
    const ax=t[i],ay=t[i+1],az=t[i+2],bx=t[i+3],by=t[i+4],bz=t[i+5],cx=t[i+6],cy=t[i+7],cz=t[i+8];
    const x=offX+ax*rx+ay*ry,a=offX+bx*rx+by*ry,p=offX+cx*rx+cy*ry;
    if(Math.max(x,a,p)<0||Math.min(x,a,p)>=W)continue;
    const y=offY+ax*ux+ay*uy+az*uz,b=offY+bx*ux+by*uy+bz*uz,q=offY+cx*ux+cy*uy+cz*uz;
    if(Math.max(y,b,q)<0||Math.min(y,b,q)>=H)continue;
    const id=t[i+13];
    const base=hot!==0 && id===hot?mix(t[i+12],col.sea,.46):t[i+12];
    const gloss=Math.max(0,nx*half[0]+ny*half[1]+nz*half[2]);
    const shine=33*gloss**22+10*(1-toEye)**3;
    const light=.54+.53*Math.max(0,nx*sun[0]+ny*sun[1]+nz*sun[2])+.07*nz+.085*toEye;
    const red=Math.min(255,(base>>16)*light+shine);
    const green=Math.min(255,(base>>8&255)*(light+.024)+shine+2);
    const blue=Math.min(255,(base&255)*(light+.055)+shine+5);
    const rgba=0xff000000|(blue<<16)|(green<<8)|red;
    face(x,y,offZ+ax*vx+ay*vy+az*vz,a,b,offZ+bx*vx+by*vy+bz*vz,p,q,offZ+cx*vx+cy*vy+cz*vz,rgba,id);
  }
}
function shadeEdges(){
  const k=Math.max(1,Math.round(dpr*1.6)),off=W*k;
  const cut=.8/scale;
  for(let y=k;y<H-k;y++){
    for(let i=y*W+k,end=y*W+W-k;i<end;i++){
      if(!pix[i])continue;
      const z=depth[i]+cut;
      const v=+(depth[i-k]>z)+ +(depth[i+k]>z)+ +(depth[i-off]>z)+ +(depth[i+off]>z);
      if(v){
        const m=1-.066*v,b=pix[i];
        pix[i]=0xff000000|(((b>>16&255)*m)<<16)|(((b>>8&255)*m)<<8)|((b&255)*m);
      }
    }
  }
}
function backdrop(){
  if(!background){
    background=document.createElement('canvas');background.width=W;background.height=H;
    const c=background.getContext('2d'),g=c.createRadialGradient(W*.51,H*.42,0,W*.5,H*.48,W*.78);
    g.addColorStop(0,css(col.fog));g.addColorStop(1,css(col.space));c.fillStyle=g;c.fillRect(0,0,W,H);
    let seed=127;
    const random=()=>{seed=seed*16807%2147483647;return seed/2147483647};
    c.fillStyle=css(col.ink);
    for(let i=0;i<width*height/950;i++){
      c.globalAlpha=(col.dark?.12:.045)*(1+random()*3);
      const r=dpr*(.32+.52*random());c.beginPath();c.arc(random()*W,random()*H,r,0,pi*2);c.fill();
    }
  }
  ctx.globalCompositeOperation='destination-over';ctx.drawImage(background,0,0);ctx.globalCompositeOperation='source-over';
}
