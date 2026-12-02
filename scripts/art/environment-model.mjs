/** Authored streets, waterfront and skyline; solid scenery stays outside walkable lanes. */
import * as THREE from 'three';

export function createEnvironment({part,box,cylinder,mesh}){
 const p=[];
 const surface=(w,h,d,x,y,z,tile)=>box(p,w,h,d,x,y,z,'#FFFFFF',0,null,tile);
 const block=(w,h,d,x,y,z,color,ry=0)=>box(p,w,h,d,x,y,z,color,ry);
 const bar=(a,b,r,color)=>{
  const from=new THREE.Vector3(...a),to=new THREE.Vector3(...b),delta=to.clone().sub(from);
  const g=new THREE.CylinderGeometry(r,r,delta.length(),7);g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize()));
  part(p,g,color,...from.add(to).multiplyScalar(.5).toArray());
 };
 const ellipsoid=(r,x,y,z,color,sx=1,sy=1,sz=1)=>part(p,new THREE.IcosahedronGeometry(r,2),color,x,y,z,sx,sy,sz);
 // Muted earth, irregular growth and paved pockets let individual streets read clearly.
 surface(65,.8,66,0,-.45,0,2);
 for(let ix=0;ix<16;ix++)for(let iz=0;iz<16;iz++){
  const x=-30+ix*4,z=-30+iz*4;
  surface(4,.045,4,x,-.035,z,9);
 }
 const groundPatch=(x,z,rx,rz,tile)=>{
  const count=16;
  for(let i=0;i<count;i++){
   const point=k=>{const a=k/count*Math.PI*2,r=.88+.10*Math.sin(k*2.4+x);return [Math.cos(a)*r,Math.sin(a)*r];};
   const a=point(i),b=point((i+1)%count),g=new THREE.BufferGeometry();
   g.setAttribute('position',new THREE.Float32BufferAttribute([x,-.006,z,x+b[0]*rx,-.006,z+b[1]*rz,x+a[0]*rx,-.006,z+a[1]*rz],3));
   g.setAttribute('uv',new THREE.Float32BufferAttribute([.5,.5,b[0]*.5+.5,b[1]*.5+.5,a[0]*.5+.5,a[1]*.5+.5],2));g.computeVertexNormals();
   part(p,g,'#FFFFFF',0,0,0,1,1,1,0,0,0,null,tile);
  }
 };
 for(const patch of [[-22,-24,10,8],[-2,-25,9,6],[16,-25,11,7],[-24,-2,7,7],[-6,15,8,5],[14,22,10,8],[-25,23,6,8],[-7,9,3,3],[8,11,3,3]])groundPatch(...patch,10);
 surface(13,.016,26,21,.002,2,4);surface(18,.016,14,-1,.002,-5,3);
 const road=(points,width,tile=4)=>{
  const curve=new THREE.CatmullRomCurve3(points.map(([x,z])=>new THREE.Vector3(x,.022,z)),false,'centripetal');
  const count=Math.ceil(curve.getLength()/2.4),nodes=curve.getSpacedPoints(count);
  const pairs=nodes.map((v,i)=>{const t=curve.getTangent(i/count),n=new THREE.Vector3(t.z,0,-t.x).multiplyScalar(width/2);return [v.clone().add(n),v.clone().sub(n)];});
  for(let i=0;i<count;i++){
   const a=pairs[i][0],b=pairs[i][1],c=pairs[i+1][0],d=pairs[i+1][1];
   const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([...a,...b,...c,...b,...d,...c],3));
   g.setAttribute('uv',new THREE.Float32BufferAttribute([0,0,1,0,0,1,1,0,1,1,0,1],2));g.computeVertexNormals();
   part(p,g,'#FFFFFF',0,0,0,1,1,1,0,0,0,null,tile);
   for(const side of [0,1]){
    const u=pairs[i][side],v=pairs[i+1][side];bar([u.x,.035,u.z],[v.x,.035,v.z],.026,'#A5A18D');
   }
  }
 };
 road([[-12,31],[-11.5,22],[-12.7,12],[-11.3,4],[-12.0,-5],[-11.4,-15],[-10.7,-30]],3.1,4);
 road([[-30,6],[-19,6.5],[-11.7,5.8],[-2,5.1],[7,5.6],[13.2,6.6],[30,6]],3.0,3);
 road([[-30,-14],[-20,-13.9],[-11,-14.2],[-1,-14.7],[10,-13.8],[22,-14],[31,-14.5]],2.8,4);
 road([[12,-14],[13.7,-8],[13.4,-1],[12.7,7],[12.1,13.5]],3.3,3);
 road([[-30,28],[-21,27.8],[-12,27.1],[-2,28.2],[9,28],[22,28.8],[31,28]],3.8,4);
 road([[-11,14],[-4,15],[3,13.8],[10,14.4],[17,14.2],[30,15]],2.6,3);
 road([[0,30],[1,25],[.5,17]],2.4,4);
 for(const [x,z,endX,endZ] of [[-20,22,-20,28],[-21,3,-21,6],[-20,-17,-20,-14],[-3,-18,-3,-14],[14,-18,14,-14],[-3,25,-3,28],[14,25,14,28],[21,-3,14,-3],[21,11,21,14],[-1,0,-1,5]])road([[x,z],[endX,endZ]],2.0,4);
 // Quay wall, piers and a lower working harbor lie beyond the walkable town boundary.
 surface(65,2.8,1.2,0,-1.40,33,2);surface(65,.18,1.5,0,-.01,32.9,4);
 for(let i=0;i<22;i++){
  const x=-31+i*3;
  block(.14,.9,.14,x,.5,33.4,'#3C5354');
  if(i<21)bar([x,.93,33.4],[x+3,.93,33.4],.035,'#3C5354');
  ellipsoid(.65,x,-2.4,34+(i%3)*.3,'#646F70',1.4,.75,1);
 }
 for(const [x,z,w,d] of [[-18,38,7,9],[18,37,5,7]]){
  for(let k=0;k<Math.ceil(d/.8);k++)surface(w,.17,.76,x,-1.22,z-d/2+k*.8,6);
  for(const sx of [-w/2+.2,w/2-.2])for(const sz of [-d/2+.4,d/2-.4])cylinder(p,.12,.17,2.8,x+sx,-1.3,z+sz,'#5C6155',8);
 }
 // Rusted cargo crane with open steel trusses, cable, pulley and a counterweight.
 const cx=-27.3,cz=35;
 surface(2.8,.8,2.6,cx,-.5,cz,2);
 for(const sx of [-.65,.65])for(const sz of [-.65,.65])bar([cx+sx,-.05,cz+sz],[cx+sx*.65,7.3,cz+sz*.65],.085,'#685C43');
 for(let y=.5;y<7;y+=1.1)for(const sign of [-1,1]){
  bar([cx-.65,y,cz+sign*.65],[cx+.65,y+1.1,cz+sign*.65],.034,'#887452');
  bar([cx+sign*.65,y,cz-.65],[cx+sign*.65,y+1.1,cz+.65],.034,'#75674D');
 }
 const tip=[cx+6.5,10.7,cz+1.2];
 for(const off of [-.35,.35])bar([cx+off,7.3,cz], [tip[0],tip[1],tip[2]+off],.08,'#82684A');
 bar([cx-2,7.4,cz],[tip[0],tip[1],tip[2]],.042,'#615C4B');
 bar(tip,[tip[0],1,tip[2]],.024,'#35484A');
 block(.7,.42,.7,tip[0],.95,tip[2],'#62594A');block(1.8,.9,1.45,cx-1,7.3,cz,'#6D6753');
 // Small fishing boat: original hull and weathered cabin, no interactive collision role.
 ellipsoid(1,-3,-2.25,40,'#554F43',1.45,.62,3.25);
 surface(2.1,.15,4.3,-3,-1.77,39.7,6);
 block(1.35,1.25,1.40,-3,-1.12,39.2,'#B6B2A0');block(1.6,.10,1.65,-3,-.44,39.2,'#485F63');
 block(.83,.54,.025,-3,-1.0,40,'#657E83');bar([-3,-1.7,38],[-3,3.0,38],.045,'#625D4C');
 bar([-3,2.5,38],[-3,1.8,41],.025,'#706B57');
 // A sparse worn canopy of wind-shaped trees; paths and homes remain clear.
 const trees=[[-29,-28],[-29,-18],[-29,-8],[-29,12],[-28,27],[-8,-30],[7,-30],[28,-28],[29,-19],[29,-8],[30,1],[29,19],[28,27],[24,30],[-8,11],[8,11]];
 for(let i=0;i<trees.length;i++){
  const [x,z]=trees[i],h=3.1+(i%4)*.45;
  bar([x,0,z],[x+.22,h*.77,z-.13],.10,'#666A56');
  for(let j=0;j<5;j++){
   const a=j*2.399+i,rx=Math.cos(a)*.8,rz=Math.sin(a)*.7,y=h-.5+(j%3)*.24;
   bar([x+.13,h*.52,z],[x+rx*.7,y-.3,z+rz*.7],.043,'#666C58');
   const crown=new THREE.IcosahedronGeometry(.77,2),v=crown.attributes.position;
   for(let k=0;k<v.count;k++){
    const px=v.getX(k),py=v.getY(k),pz=v.getZ(k),r=1+.17*Math.sin(px*13+py*19+pz*11+j);
    v.setXYZ(k,px*r,py*r,pz*r);
   }
   crown.computeVertexNormals();
   part(p,crown,['#697461','#838B73','#586D60','#93917A'][j%4],x+rx,y,z+rz,1.22,.61,.78,0,i*.41,j*.09);
  }
 }
 // Small border growth sits beside facades rather than in obligatory entrances.
 for(let i=0;i<62;i++){
  const x=i<30?-30+(i%5)*.27:30-(i%5)*.24,z=-29+(i%30)*1.96;
  ellipsoid(.23,x,.13,z,['#777C62','#69775F','#8B8667'][i%3],1.1,.65,.8);
 }
 const lamps=[[-11,8],[-11,-13],[12,-13],[11.8,16],[0,28],[19,15],[-24,6],[5,7]];
 for(const [x,z] of lamps){
  cylinder(p,.045,.075,3.25,x,1.62,z,'#354D4D',8);block(.31,.47,.31,x,3.23,z,'#C3B589');
  part(p,new THREE.ConeGeometry(.28,.24,4),'#3C5454',x,3.59,z);
 }
 // Far-side urban silhouettes add depth without pretending there are accessible upper floors.
 for(let i=0;i<12;i++){
  const x=-48+i*8.4,z=-43-(i%3)*2.8,h=6+(i%4)*1.8;
  surface(6.5,h,7.2,x,h/2-.5,z,i%3);surface(6.9,.25,7.5,x,h-.35,z,4);
  surface(.7,2,.8,x+1.5,h+.55,z-1.3,2);
  for(let floor=1;floor<h/2;floor++)for(const xx of [-1.8,0,1.8])block(.74,.94,.035,x+xx,floor*2-.1,z+3.63,'#536B71');
 }
 const root=new THREE.Group();root.add(mesh(p,'old-town-streets'));root.userData={artVersion:'tide-lane-painterly-0.5',atlas:'art/paint-atlas.webp',collision:'Main streets remain traversable; tall harbor and skyline scenery outside town bounds'};
 return root;
}
