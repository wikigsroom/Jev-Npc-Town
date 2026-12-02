/** Ten distinct, cutaway-compatible buildings derived from rework-town.png. */
import * as THREE from 'three';

const houses=[
 {wall:0,roof:11,h:2.85,rise:1.3,shape:'gable',trim:'#657875',windows:'#5E747A'},
 {wall:2,roof:12,h:3.05,rise:.35,shape:'parapet',trim:'#737B73',windows:'#5D736E'},
 {wall:0,roof:11,h:3.25,rise:1.65,shape:'gable',trim:'#5D737B',windows:'#6A8588'},
 {wall:1,roof:5,h:2.8,rise:1.25,shape:'hip',trim:'#75745A',windows:'#647570'},
 {wall:14,roof:11,h:2.8,rise:1.85,shape:'mansard',trim:'#798075',windows:'#698485'},
 {wall:13,roof:12,h:3.05,rise:.3,shape:'parapet',trim:'#7B7460',windows:'#7C8880'},
 {wall:0,roof:5,h:2.75,rise:1.25,shape:'double',trim:'#6A7B70',windows:'#6F817C'}
];

export function createBuilding(w,d,kind,variant,{part,box,cylinder,mesh}){
 const cfg=kind==='house'?houses[variant]:kind==='workshop'?{wall:14,roof:12,h:3.5,rise:1.3,shape:'saw',trim:'#5A6B69',windows:'#899E9E'}:
  kind==='cafe'?{wall:13,roof:11,h:3.45,rise:.4,shape:'parapet',trim:'#647475',windows:'#92A6A0'}:
  {wall:1,roof:5,h:3.05,rise:1.2,shape:'gable',trim:'#735848',windows:'#758A85'};
 const h=cfg.h,root=new THREE.Group(),floor=[],front=[],back=[],left=[],right=[],roof=[];
 const wall=(parts,ww,hh,dd,x,y,z,tile=cfg.wall)=>box(parts,ww,hh,dd,x,y,z,'#FFFFFF',0,null,tile);
 const beam=(parts,ww,hh,dd,x,y,z,c=cfg.trim,rz=0)=>part(parts,new THREE.BoxGeometry(ww,hh,dd),c,x,y,z,1,1,1,0,0,rz);
 const tri=(parts,a,b,c,tile)=>{
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([...a,...b,...c,...c,...b,...a],3));g.computeVertexNormals();
  part(parts,g,'#FFFFFF',0,0,0,1,1,1,0,0,0,null,tile);
 };
 wall(floor,w,.14,d,0,-.07,0,kind==='house'?6:4);
 wall(back,w,h,.20,0,h/2,-d/2);wall(left,.20,h,d,-w/2,h/2,0);wall(right,.20,h,d,w/2,h/2,0);
 for(const sign of [-1,1])wall(front,(w-1.65)/2,h,.20,sign*(w+1.65)/4,h/2,d/2);
 wall(front,1.65,h-2.2,.20,0,(h+2.2)/2,d/2);
 for(const sign of [-1,1])beam(front,.13,2.27,.29,sign*.89,1.135,d/2+.04);
 beam(front,1.92,.14,.33,0,2.23,d/2+.04);
 // Foundations, cornices, patched corners and downpipes distinguish wall surfaces.
 for(const [parts,axis,sign] of [[front,'z',1],[back,'z',-1],[left,'x',-1],[right,'x',1]]){
  const length=axis==='z'?w:d;
  if(parts!==front)wall(parts,axis==='z'?length:.27,.34,axis==='z'?.27:length,axis==='x'?sign*w/2:0,.17,axis==='z'?sign*d/2:0,2);
  else for(const sx of [-1,1])wall(parts,(w-1.95)/2,.34,.27,sx*(w+1.95)/4,.17,d/2,2);
  beam(parts,axis==='z'?length+.18:.28,.14,axis==='z'?.28:length+.18,axis==='x'?sign*w/2:0,h-.11,axis==='z'?sign*d/2:0);
 }
 for(const sign of [-1,1]){
  beam(front,.065,h,.065,sign*(w/2-.19),h/2,d/2+.19,'#4E615F');
  for(let y=.45;y<h-.3;y+=.4)wall(front,.45,.20,.03,sign*(w/2-.23),y,d/2+.12,(variant+1)%3);
 }
 const window=(parts,x,y,z,ww,hh,side=0,shutters=false)=>{
  const thick=.08;
  const add=(pw,ph,pd,px,py,pz,c)=>box(parts,side?pd:pw,ph,side?pw:pd,side?z+pz:x+px,y+py,side?x+px:z+pz,c);
  add(ww+.17,hh+.17,.09,0,0,.12,cfg.trim);add(ww,hh,.016,0,0,.174,cfg.windows);
  add(.048,hh,.032,0,0,.198,'#B0AA94');add(ww,.044,.032,0,.03,.198,'#B0AA94');
  add(ww+.28,.10,.29,0,-hh/2-.08,.19,'#8F8B78');
  add(ww+.23,.08,.19,0,hh/2+.08,.14,'#ABA693');
  if(shutters)for(const sign of [-1,1]){
   add(.24,hh+.08,.045,sign*(ww/2+.23),0,.155,cfg.trim);
   for(let j=0;j<5;j++)add(.20,.025,.014,sign*(ww/2+.23),-.38+j*.18,.182,'#A1A18A');
  }
 };
 if(kind==='workshop'){
  for(const x of [-w*.35,w*.35])window(front,x,2.03,d/2,2.35,1.85);
  for(const z of [-3,0,3])window(right,z,2.03,w/2,2.2,1.65,1);
 }else{
  const tall=kind==='cafe'||variant===2;
  for(const x of [-w*.30,w*.30])window(front,x,tall?1.68:1.57,d/2,kind==='house'?1.35:2.2,tall?1.66:1.28,0,kind==='house'&&[0,3,6].includes(variant));
  for(const z of [-d*.28,d*.24])window(right,z,1.64,w/2,1.1,1.35,1);
 }
 const roofPlate=(x,y,z,ww,dd,angle=0,tile=cfg.roof)=>part(roof,new THREE.BoxGeometry(ww,.13,dd),'#FFFFFF',x,y,z,1,1,1,0,0,angle,null,tile);
 const pitched=(x,width,rise,base=h,depth=d+.62)=>{
  const half=width/2,angle=Math.atan2(rise,half),span=Math.hypot(half,rise);
  roofPlate(x-half/2,base+rise/2,0,span+.15,depth,angle);roofPlate(x+half/2,base+rise/2,0,span+.15,depth,-angle);
  for(const z of [-d/2,d/2])tri(roof,[x-half,base,z],[x,base+rise,z],[x+half,base,z],cfg.wall);
  beam(roof,.14,.13,depth+.04,x,base+rise+.035,0,'#747A70');
 };
 if(cfg.shape==='gable')pitched(0,w+.45,cfg.rise);
 else if(cfg.shape==='double'){pitched(-w/4,w/2+.22,cfg.rise);pitched(w/4,w/2+.22,cfg.rise*.86);}
 else if(cfg.shape==='parapet'){
  roofPlate(0,h+.08,0,w+.24,d+.24);
  for(const sign of [-1,1]){
   wall(roof,w+.25,.42,.22,0,h+.22,sign*d/2,2);
   wall(roof,.22,.42,d,sign*w/2,h+.22,0,2);
   beam(roof,w+.48,.09,.36,0,h+.45,sign*d/2,'#9D9C8D');
  }
  box(roof,1.5,.34,1.25,-w*.21,h+.29,-d*.17,'#677572');
 }else if(cfg.shape==='mansard'){
  const angle=.82,span=1.50;
  for(const sign of [-1,1])roofPlate(sign*(w/2-.53),h+.64,0,span,d+.6,-sign*angle);
  pitched(0,w-2.2,.66,h+1.22,d+.45);
  for(const z of [-d/2,d/2]){
   tri(roof,[-w/2,h,z],[-w/2+1.1,h+1.22,z],[w/2-1.1,h+1.22,z],cfg.wall);
   tri(roof,[-w/2,h,z],[w/2-1.1,h+1.22,z],[w/2,h,z],cfg.wall);
  }
 }else if(cfg.shape==='saw'){
  const span=w/3;
  for(let i=0;i<3;i++){
   const x=-w/2+(i+.5)*span;roofPlate(x,h+.57,0,Math.hypot(span,1.2),d+.6,.27);
   beam(roof,.06,1.2,d,x+span/2,h+.6,0,'#6E8485');
   for(const z of [-d/2,d/2])tri(roof,[x-span/2,h,z],[x+span/2,h+1.2,z],[x+span/2,h,z],2);
  }
 }else{
  pitched(0,w+.3,cfg.rise,h,d-.8);
  for(const sign of [-1,1])part(roof,new THREE.BoxGeometry(w+.4,.13,1.4),'#FFFFFF',0,h+.23,sign*(d/2-.1),1,1,1,sign*.30,0,0,null,cfg.roof);
 }
 // Chimneys, skylights and modest signboards give every address its silhouette.
 const chimneyX=w*(variant%2?-.25:.28),chimneyZ=kind==='workshop'?-d*.33:-d*.2;
 wall(roof,kind==='workshop'?.85:.63,kind==='workshop'?3.2:1.55,kind==='workshop'?.85:.60,chimneyX,h+cfg.rise+.28,chimneyZ,2);
 beam(roof,kind==='workshop'?1.02:.80,.13,kind==='workshop'?1.02:.77,chimneyX,h+cfg.rise+(kind==='workshop'?1.94:1.08),chimneyZ,'#5C6967');
 if(kind==='house'&&[0,2,4,6].includes(variant)){
  const x=variant%2?-1.1:1.3;
  beam(roof,1.28,.80,.85,x,h+.72,d*.17,'#6B7A77');
  beam(roof,1.06,.54,.025,x,h+.72,d*.17+.44,'#8DA0A0');
  beam(roof,.04,.58,.035,x,h+.72,d*.17+.46,'#B2AE98');
  roofPlate(x,h+1.17,d*.17,1.6,1.20,.08);
 }
 if(kind!=='house'){
  const width=kind==='workshop'?3.5:w*.9;
  const canopy=kind==='shop'?'#794B40':kind==='cafe'?'#596C65':'#5B6461';
  part(front,new THREE.BoxGeometry(width,.055,1.25),canopy,0,2.52,d/2+.66,1,1,1,.12,0,0);
  beam(front,width,.16,.065,0,2.43,d/2+1.28,canopy);
  beam(front,Math.min(width-1,4),.48,.12,0,2.97,d/2+.21,'#384E50');
  for(const sign of [-1,1])beam(front,.045,.92,.05,sign*(width/2-.13),2.03,d/2+.62,'#4E5D58',sign*.45);
 }else if([0,5].includes(variant)){
  part(front,new THREE.BoxGeometry(2.4,.09,.95),'#FFFFFF',0,2.51,d/2+.4,1,1,1,.12,0,0,null,11);
 }
 if(kind!=='house'||variant%2===1)wall(front,.62,.92,.025,-w*.45,1.28,d/2+.135,15);
 root.add(mesh(floor,'floor'),mesh(front,'wall-front'),mesh(back,'wall-back'),mesh(left,'wall-left'),mesh(right,'wall-right'),mesh(roof,'roof'));
 root.userData={artVersion:'tide-lane-painterly-0.5',variant,kind,atlas:'art/paint-atlas.webp'};
 return root;
}
