/** Authored, rigged residents following the inspected Sub2 0.5 character sheet. */
import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

const profiles=[
 {coat:'#854E3C',shirt:'#444542',pants:'#41484A',hair:'#292A29',width:.96,stature:.97,style:'jacket',haircut:'short'},
 {coat:'#465B65',shirt:'#AAA18A',pants:'#41464A',hair:'#75766E',width:1.17,stature:1.04,style:'workwear',haircut:'crop',beard:true},
 {coat:'#9B7D47',shirt:'#C0B6A2',pants:'#636659',hair:'#5F3D2E',width:.92,stature:.99,style:'skirt',haircut:'bob'},
 {coat:'#616548',shirt:'#A69C83',pants:'#3F494B',hair:'#302D27',width:.91,stature:1.06,style:'overcoat',haircut:'short',glasses:true},
 {coat:'#646F73',shirt:'#888979',pants:'#6C706B',hair:'#B6B7B0',width:.96,stature:.97,style:'overcoat',haircut:'bun',scarf:true},
 {coat:'#665646',shirt:'#BDB39A',pants:'#514A3E',hair:'#3E352C',width:1.06,stature:1.02,style:'waistcoat',haircut:'curly',beard:true},
 {coat:'#69433E',shirt:'#68716D',pants:'#454E50',hair:'#312E2B',width:.95,stature:1.03,style:'overcoat',haircut:'long'},
 {coat:'#71614B',shirt:'#625E52',pants:'#686656',hair:'#5D5546',width:1.06,stature:1,style:'jacket',haircut:'cap',beard:true},
 {coat:'#3D505C',shirt:'#5F625C',pants:'#9E8054',hair:'#414543',width:.95,stature:.98,style:'sweater',haircut:'crop'}
];
const ages={
 infant:{height:.66,hip:.22,shoulder:.43,head:.545,headRadius:.111,width:.65},
 toddler:{height:.93,hip:.41,shoulder:.65,head:.80,headRadius:.112,width:.74},
 child:{height:1.23,hip:.61,shoulder:.94,head:1.095,headRadius:.114,width:.81},
 teen:{height:1.62,hip:.87,shoulder:1.28,head:1.475,headRadius:.121,width:.91},
 adult:{height:1.81,hip:.99,shoulder:1.46,head:1.655,headRadius:.128,width:1},
 elder:{height:1.73,hip:.93,shoulder:1.38,head:1.575,headRadius:.129,width:1}
};

export function createResident(index,stage,author){
 const {part,box,cylinder,material}=author,profile=profiles[index],age=ages[stage];
 const p=[],root=new THREE.Group(),bones=[];
 const width=age.width*profile.width,scale=profile.stature;
 const shoulder=age.shoulder,hip=age.hip,head=age.head,arm=.173*age.height,forearm=.153*age.height;
 const thigh=(hip-.08)*.52,shin=(hip-.08)*.48,armX=.235*width,legX=.10*width;
 const skin=index===1?'#B7997D':index===5?'#B09072':index===7?'#B49C80':'#C6AA8E';
 const hair=stage==='elder'?'#B6B7AC':profile.hair;
 const definitions=[['root',-1,0,0,0],['hips',0,0,hip,0],['spine',1,0,shoulder-hip-.045,0],['head',2,0,head-shoulder+.045,0],
  ['upperArmL',2,armX,.018,0],['lowerArmL',4,0,-arm,0],['handL',5,0,-forearm,0],
  ['upperArmR',2,-armX,.018,0],['lowerArmR',7,0,-arm,0],['handR',8,0,-forearm,0],
  ['upperLegL',1,legX,0,0],['lowerLegL',10,0,-thigh,0],['footL',11,0,-shin,0],
  ['upperLegR',1,-legX,0,0],['lowerLegR',13,0,-thigh,0],['footR',14,0,-shin,0]];
 for(const [name,parent,x,y,z] of definitions){const b=new THREE.Bone();b.name=name;b.position.set(x*scale,y*scale,z*scale);bones.push(b);if(parent>=0)bones[parent].add(b);}
 const ellipsoid=(r,x,y,z,c,sx=1,sy=1,sz=1,joint=3,rz=0)=>part(p,new THREE.SphereGeometry(r,14,10),c,x,y,z,sx,sy,sz,0,0,rz,joint);
 const panel=(w,h,d,x,y,z,c,joint=2,rz=0)=>part(p,new THREE.BoxGeometry(w,h,d),c,x,y,z,1,1,1,0,0,rz,joint);
 const body=(rings,color,joint=2,depth=.65)=>part(p,new THREE.LatheGeometry([...rings].sort((a,b)=>a[1]-b[1]).map(([radius,y])=>new THREE.Vector2(radius*width,y)),14),color,0,0,0,1,1,depth,0,0,0,joint);
 if(stage==='infant'){
  body([[.10,.10],[.15,.16],[.145,.32],[.11,.43]],profile.coat,1,.70);
  panel(.12,.24,.018,0,.29,.102,'#B4AB98',1,-.12);
  ellipsoid(.044,-.095,.36,.025,skin,.8,1,.75,6);ellipsoid(.044,.095,.36,.025,skin,.8,1,.75,9);
 }else{
  const torsoBottom=hip-.035,torsoTop=shoulder+.035;
  body([[.148,torsoBottom],[.172,hip+.09],[.152,hip+(shoulder-hip)*.53],[.215,shoulder-.065],[.20,torsoTop]],profile.coat);
  // Distinct clothing silhouettes, including open coats, collars and shoulder seams.
  if(profile.style!=='sweater'){
   panel(.16*width,torsoTop-hip-.005,.028,0,(torsoTop+hip)/2,.133,profile.shirt);
   for(const sign of [-1,1])panel(.065*width,.22*age.height/1.81,.026,sign*.082*width,shoulder-.105,.145,profile.coat,2,sign*.19);
   for(let i=0;i<3;i++)ellipsoid(.009*age.width,.04*width,shoulder-.17-i*.076,.148,'#B2A289',.8,1,.5,2);
  }
  if(profile.style==='overcoat'&&stage!=='toddler'){
   for(const [sign,joint] of [[-1,13],[1,10]]){
    part(p,new THREE.CylinderGeometry(.125*width,.158*width,age.height*.23,9,1,true),profile.coat,sign*.105*width,hip-age.height*.11,-.016,1,1,.75,0,0,sign*.035,joint);
    panel(.095*width,.035,.022,sign*.158*width,hip+.055,.118,'#4B5049',2,sign*.12);
   }
  }
  if(profile.style==='skirt')body([[.155,hip+.025],[.19,hip-.11],[.265,hip-thigh-shin*.56]],profile.pants,1,.68);
  body([[.158,hip-.055],[.17,hip+.05]],profile.pants,1,.75);
  panel(.30*width,.026,.025,0,hip+.035,.128,'#3D3F39',1);
  panel(.037,.036,.03,.015,hip+.035,.146,'#A79B79',1);
  for(const [sign,upper,lower,hand] of [[1,4,5,6],[-1,7,8,9]]){
   const x=sign*armX,upperY=shoulder-.026;
   ellipsoid(.077*width,x,upperY-.02,0,profile.coat,.91,1.2,.91,upper);
   cylinder(p,.073*width,.057*width,arm,x,upperY-arm/2,0,profile.style==='waistcoat'?profile.shirt:profile.coat,10,upper);
   ellipsoid(.057*width,x,upperY-arm,0,profile.coat,.96,1.02,.94,lower);
   cylinder(p,.057*width,.041*width,forearm,x,upperY-arm-forearm/2,0,profile.style==='waistcoat'?skin:profile.coat,10,lower);
   const handY=upperY-arm-forearm-.035*age.width;
   ellipsoid(.044*age.width,x,handY,.008,skin,.77,1.34,.53,hand);
   ellipsoid(.017*age.width,x-sign*.031*age.width,handY+.012,.029,skin,.7,1.5,.7,hand,sign*.36);
   panel(.09*width,.032*age.width,.09*width,x,upperY-arm-forearm+.015,0,profile.shirt,lower);
  }
  for(const [x,upper,lower,foot] of [[legX,10,11,12],[-legX,13,14,15]]){
   cylinder(p,.096*width,.073*width,thigh,x,hip-thigh/2,0,profile.pants,12,upper);
   ellipsoid(.074*width,x,hip-thigh,0,profile.pants,1,1.10,1,lower);
   cylinder(p,.074*width,.052*width,shin,x,hip-thigh-shin/2,0,profile.pants,12,lower);
   panel(.113*width,.05,.125,x,.11,-.005,'#373C3A',foot);
   ellipsoid(.081*width,x,.06,.046,'#333938',.73,.62,1.64,foot);
   panel(.12*width,.024,.218,x,.022,.043,'#282E2D',foot);
  }
  cylinder(p,.053*age.width,.065*age.width,head-shoulder-.015,0,(head+shoulder)/2-.025,0,skin,10,3);
 }
 const hr=age.headRadius;
 ellipsoid(hr,0,head,0,skin,.77,1.08,.82,3);
 ellipsoid(hr*.70,0,head-hr*.43,.019,skin,.86,.61,.94,3);
 for(const sign of [-1,1])ellipsoid(hr*.19,sign*hr*.77,head-.005,0,skin,.46,1,.65,3);
 // Small eyes, brows, a shaped nose and jaw avoid the old large-eyed toy face.
 for(const sign of [-1,1]){
  ellipsoid(.015*age.width,sign*hr*.32,head+hr*.10,hr*.743,'#8E8172',1.13,.45,.35,3);
  ellipsoid(.006*age.width,sign*hr*.32,head+hr*.105,hr*.765,'#2D3432',.95,.88,.4,3);
  panel(hr*.36,.008*age.width,.008,sign*hr*.34,head+hr*.22,hr*.748,hair,3,sign*.08);
 }
 ellipsoid(.027*age.width,0,head-.007,hr*.82,skin,.42,.78,.95,3);
 ellipsoid(.017*age.width,0,head-.028,hr*.88,skin,.8,.42,.62,3);
 panel(hr*.40,.0065*age.width,.007,0,head-hr*.43,hr*.75,'#896F62',3);
 if(profile.beard&&['adult','elder'].includes(stage)){
  ellipsoid(hr*.67,0,head-hr*.50,.021,stage==='elder'?'#979C93':'#635F50',.9,.60,.94,3);
  panel(hr*.46,.012,.015,0,head-hr*.35,hr*.755,'#675C4E',3);
 }
 part(p,new THREE.SphereGeometry(hr*1.045,14,10,0,Math.PI*2,0,1.64),hair,0,head+.02,-.014,.84,1.03,.90,0,0,.035,3);
 if(['short','bob','long','bun'].includes(profile.haircut)){
  const length=profile.haircut==='long'?.16:profile.haircut==='bob'?.095:.057;
  for(const sign of [-1,1])ellipsoid(hr*.70,sign*hr*.64,head-.012,-.042,hair,.34,1+length/hr,.65,3,sign*.08);
  ellipsoid(hr*.79,-hr*.15,head+hr*.64,.045,hair,.95,.37,.50,3,-.33);
 }
 if(profile.haircut==='bun')ellipsoid(hr*.48,0,head+.039,-hr*.92,hair,.9,1,.78,3);
 if(profile.haircut==='curly')for(let i=0;i<17;i++){
  const a=i*2.3999,r=hr*(.28+.47*(i%4)/3);
  ellipsoid(hr*.25,Math.cos(a)*r,head+hr*.61+(i%3)*.018,Math.sin(a)*r-.007,hair,1,.95,1,3);
 }
 if(profile.haircut==='cap'){
  ellipsoid(hr*1.06,0,head+hr*.67,-.006,'#665F4E',1,.35,.96,3,-.07);
  ellipsoid(hr*.84,0,head+hr*.52,hr*.71,'#625A4A',1.10,.10,.54,3);
 }
 if(profile.glasses&&stage!=='infant'){
  for(const sign of [-1,1])part(p,new THREE.TorusGeometry(hr*.275,.005*age.width,5,12), '#343D39',sign*hr*.34,head+hr*.10,hr*.81,1,.70,1,0,0,0,3);
  panel(hr*.23,.006,.007,0,head+hr*.12,hr*.81,'#343D39',3);
 }
 if(profile.scarf&&stage!=='infant'){
  cylinder(p,.085*width,.085*width,.07*age.width,0,shoulder+.045,0,'#8F9586',12,2);
  panel(.09*width,.26*age.height/1.81,.035,.075*width,shoulder-.12,.152,'#8F9586',2,-.07);
 }
 const geometry=mergeGeometries(p);geometry.scale(scale,scale,scale);
 const bodyMesh=new THREE.SkinnedMesh(geometry,material);bodyMesh.name='resident';bodyMesh.add(bones[0]);root.add(bodyMesh);
 root.updateMatrixWorld(true);bodyMesh.bind(new THREE.Skeleton(bones));
 root.userData={artVersion:'tide-lane-painterly-0.5',identity:index,stage,atlas:'art/paint-atlas.webp'};
 const animations=[];
 function clip(name,poses,duration=1){
  const tracks=[];
  for(const [bone,values] of Object.entries(poses)){
   const times=values.map((_,i)=>i/(values.length-1)*duration),qs=[];
   for(const [x,y,z] of values){const q=new THREE.Quaternion().setFromEuler(new THREE.Euler(x,y,z));qs.push(q.x,q.y,q.z,q.w);}
   tracks.push(new THREE.QuaternionKeyframeTrack(bone+'.quaternion',times,qs));
  }
  animations.push(new THREE.AnimationClip(name,duration,tracks));
 }
 const lean=stage==='elder'?.08:0;
 clip('idle',{spine:[[lean,0,-.007],[lean+.01,0,.007],[lean,0,-.007]],head:[[0,-.04,0],[.02,.04,0],[0,-.04,0]]},4.2);
 clip('walk',{spine:[[lean,0,.012],[lean,0,-.012],[lean,0,.012]],upperLegL:[[-.37,0,0],[.37,0,0],[-.37,0,0]],upperLegR:[[.37,0,0],[-.37,0,0],[.37,0,0]],
  lowerLegL:[[.32,0,0],[.02,0,0],[.32,0,0]],lowerLegR:[[.02,0,0],[.32,0,0],[.02,0,0]],
  upperArmL:[[.27,0,.015],[-.27,0,.015],[.27,0,.015]],upperArmR:[[-.27,0,-.015],[.27,0,-.015],[-.27,0,-.015]]},stage==='elder'?1.03:.88);
 const seated={upperLegL:[[-1.32,0,0],[-1.32,0,0]],upperLegR:[[-1.32,0,0],[-1.32,0,0]],lowerLegL:[[1.35,0,0],[1.35,0,0]],lowerLegR:[[1.35,0,0],[1.35,0,0]]};
 clip('sit',seated,2);
 clip('eat',{...seated,upperArmR:[[-.7,0,-.18],[-1.15,0,-.12],[-.7,0,-.18]],lowerArmR:[[-1.1,0,0],[-1.7,0,0],[-1.1,0,0]]},2.2);
 clip('chat',{upperArmL:[[0,0,.03],[-.31,.08,.19],[0,0,.03]],lowerArmL:[[-.1,0,0],[-.62,0,0],[-.1,0,0]],head:[[0,-.1,0],[.045,.12,0],[0,-.1,0]]},2.5);
 clip('work',{spine:[[.08,0,0],[.14,0,0],[.08,0,0]],upperArmL:[[-.6,0,.08],[-.9,0,.08],[-.6,0,.08]],upperArmR:[[-.85,0,-.08],[-.55,0,-.08],[-.85,0,-.08]]},1.1);
 clip('sleep',{root:[[Math.PI/2,0,0],[Math.PI/2,0,0]],head:[[0,0,.1],[0,0,.1]]},3);
 clip('care',{spine:[[.15,0,0],[.22,0,0],[.15,0,0]],upperArmL:[[-.95,0,.12],[-1.03,0,.12],[-.95,0,.12]],upperArmR:[[-.95,0,-.12],[-1.03,0,-.12],[-.95,0,-.12]]},2.2);
 clip('study',{...seated,head:[[.15,0,0],[.23,0,0],[.15,0,0]],upperArmL:[[-.65,0,0],[-.7,0,0],[-.65,0,0]]},2);
 return {root,animations};
}
