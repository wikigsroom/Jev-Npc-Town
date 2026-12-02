/** Shipping GLBs derived from inspected Sub2 reference art; no runtime generation. */
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { mkdir, writeFile, readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {createResident} from './art/resident-model.mjs';
import {createBuilding} from './art/building-model.mjs';
import {createEnvironment} from './art/environment-model.mjs';
import {NodeIO,Logger} from '@gltf-transform/core';
import {KHRMeshQuantization} from '@gltf-transform/extensions';
import {quantize} from '@gltf-transform/functions';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const out=path.join(root,'assets/public/models');
await mkdir(out,{recursive:true});
globalThis.FileReader=class {
  readAsArrayBuffer(blob){blob.arrayBuffer().then(data=>{this.result=data;this.onloadend?.();this.onload?.();});}
  readAsDataURL(blob){blob.arrayBuffer().then(data=>{this.result='data:'+blob.type+';base64,'+Buffer.from(data).toString('base64');this.onloadend?.();this.onload?.();});}
};
const color={paper:'#F0EFE8',wood:'#9D8062',dark:'#262D32',blue:'#48626A',rust:'#B86645',sage:'#818D77',skin:'#D0A582',roof:'#3B535C'};
const material=new THREE.MeshStandardMaterial({vertexColors:true,roughness:1,metalness:0});material.name='painterly-atlas';
const registry=[];
const gltfIO=new NodeIO().registerExtensions([KHRMeshQuantization]);

function part(parts,geometry,hex,x=0,y=0,z=0,sx=1,sy=1,sz=1,rx=0,ry=0,rz=0,joint=null,tile=7){
  if(tile!==7&&geometry.type==='BoxGeometry'){
    const {width:w,height:h,depth:d}=geometry.parameters;
    const segments={x:Math.max(1,Math.ceil(w/2.5)),y:Math.max(1,Math.ceil(h/2.5)),z:Math.max(1,Math.ceil(d/2.5))};
    geometry=new THREE.BoxGeometry(w,h,d,segments.x,segments.y,segments.z).toNonIndexed();
    const size={x:w,y:h,z:d},position=geometry.attributes.position,normal=geometry.attributes.normal,uv=geometry.attributes.uv;
    for(let i=0;i<position.count;i+=3){
      const axes=Math.abs(normal.getY(i))>.9?['x','z']:Math.abs(normal.getZ(i))>.9?['x','y']:['z','y'];
      const coords=[0,1,2].map(j=>axes.map(axis=>((axis==='x'?position.getX(i+j):axis==='y'?position.getY(i+j):position.getZ(i+j))/size[axis]+.5)*segments[axis]));
      const base=[0,1].map(axis=>Math.floor((coords[0][axis]+coords[1][axis]+coords[2][axis])/3));
      for(let j=0;j<3;j++)uv.setXY(i+j,coords[j][0]-base[0],coords[j][1]-base[1]);
    }
  }
  let g=geometry.index?geometry.toNonIndexed():geometry;
  const matrix=new THREE.Matrix4().compose(new THREE.Vector3(x,y,z),new THREE.Quaternion().setFromEuler(new THREE.Euler(rx,ry,rz)),new THREE.Vector3(sx,sy,sz));
  g.applyMatrix4(matrix);
  const c=new THREE.Color(tile===7?hex:'#FFFFFF'),n=g.getAttribute('position').count,colors=new Float32Array(n*3);
  for(let i=0;i<n;i++){const v=g.attributes.position;const shade=.96+.035*Math.sin(v.getX(i)*9.3+v.getY(i)*8.1+v.getZ(i)*6.7);colors.set([c.r*shade,c.g*shade,c.b*shade],i*3);}
  g.setAttribute('color',new THREE.BufferAttribute(colors,3));
  if(!g.hasAttribute('uv')){
    g.computeBoundingBox();const bounds=g.boundingBox,size=bounds.getSize(new THREE.Vector3()),coords=[];
    const position=g.attributes.position,normal=g.attributes.normal;
    for(let i=0;i<n;i++){
      const nx=Math.abs(normal.getX(i)),ny=Math.abs(normal.getY(i)),nz=Math.abs(normal.getZ(i));
      const axes=ny>=nx&&ny>=nz?['x','z']:nz>=nx?['x','y']:['z','y'];
      const value=axis=>axis==='x'?position.getX(i):axis==='y'?position.getY(i):position.getZ(i);
      coords.push((value(axes[0])-bounds.min[axes[0]])/Math.max(size[axes[0]],.001),(value(axes[1])-bounds.min[axes[1]])/Math.max(size[axes[1]],.001));
    }
    g.setAttribute('uv',new THREE.Float32BufferAttribute(coords,2));
  }
  const uv=g.getAttribute('uv');for(let i=0;i<n;i++)uv.setXY(i,((Math.max(0,Math.min(1,uv.getX(i)))*.98+.01)+(tile%4))/4,((Math.max(0,Math.min(1,uv.getY(i)))*.98+.01)+(3-Math.floor(tile/4)))/4);
  if(joint!==null){
    const indices=new Uint16Array(n*4),weights=new Float32Array(n*4);
    for(let i=0;i<n;i++){indices[i*4]=joint;weights[i*4]=1;}
    g.setAttribute('skinIndex',new THREE.BufferAttribute(indices,4));
    g.setAttribute('skinWeight',new THREE.BufferAttribute(weights,4));
  }
  parts.push(g);
}
function box(parts,w,h,d,x,y,z,c=color.wood,ry=0,joint=null,tile=7){part(parts,new THREE.BoxGeometry(w,h,d),c,x,y,z,1,1,1,0,ry,0,joint,tile);}
function cylinder(parts,top,bottom,height,x,y,z,c,segments=8,joint=null){part(parts,new THREE.CylinderGeometry(top,bottom,height,segments),c,x,y,z,1,1,1,0,0,0,joint);}
function sphere(parts,r,x,y,z,c,sx=1,sy=1,sz=1,joint=null){part(parts,new THREE.IcosahedronGeometry(r,1),c,x,y,z,sx,sy,sz,0,0,0,joint);}
function mesh(parts,name){const m=new THREE.Mesh(mergeGeometries(parts),material);m.name=name;m.castShadow=true;m.receiveShadow=true;return m;}
async function save(name,scene,sources,animations=[]){
  scene.traverse(o=>{if(o.isMesh)o.geometry=mergeVertices(o.geometry,0.00001);});
  scene.updateMatrixWorld(true);
  const exported=await new GLTFExporter().parseAsync(scene,{binary:true,animations,onlyVisible:false,trs:true});
  const document=await gltfIO.readBinary(new Uint8Array(exported));document.setLogger(new Logger(Logger.Verbosity.WARN));
  await document.transform(quantize({pattern:/^(NORMAL|TEXCOORD_\d+|COLOR_\d+|WEIGHTS_\d+)$/,quantizeNormal:8,quantizeTexcoord:16,quantizeColor:8,quantizeWeight:8}));
  const data=await gltfIO.writeBinary(document);
  const file=path.join(out,name+'.glb');await writeFile(file,Buffer.from(data));
  let triangles=0,draws=0,bones=0;
  scene.traverse(o=>{if(o.isMesh){triangles+=(o.geometry.index?.count??o.geometry.attributes.position.count)/3;draws++;}if(o.isBone)bones++;});
  const bounds=new THREE.Box3().setFromObject(scene).getSize(new THREE.Vector3()).toArray();
  registry.push({id:name,file:'models/'+name+'.glb',sources,material:'art/paint-atlas.webp',method:'authored 3D geometry, UV atlas and rig derived from inspected Sub2 references; welded identical vertices; original float32 positions and skeleton preserved; normals/colors/weights stored at 8-bit and UV at 16-bit using KHR_mesh_quantization',bytes:data.byteLength,triangles,draws,bones,animations:animations.map(a=>a.name),bounds,sha256:createHash('sha256').update(Buffer.from(data)).digest('hex')});
}

function furniture(kind){
  const p=[];
  const legs=(w,d,h=.5)=>{for(const x of [-w/2+.09,w/2-.09])for(const z of [-d/2+.09,d/2-.09])box(p,.09,h,.09,x,h/2,z);};
  if(kind==='bed'||kind==='crib'){
    const crib=kind==='crib',w=crib?1.25:1.3,d=crib?1.85:2.1;
    legs(w,d,.42);box(p,w,.15,d,0,.38,0);box(p,w-.12,.17,d-.12,0,.53,0,color.paper);
    box(p,w-.18,.08,d*.66,0,.645,d*.10,crib?color.rust:color.blue);
    box(p,w*.65,.13,.38,0,.68,-d*.32,color.paper);
    box(p,w,.55,.09,0,.73,-d/2+.02);box(p,w,.27,.09,0,.59,d/2-.02);
    if(crib){for(const x of [-w/2,w/2]){box(p,.055,.06,d,x,.95,0);for(let z=-d/2;z<=d/2;z+=.2)box(p,.04,.57,.04,x,.68,z,color.paper);}}
  }else if(kind==='table'||kind==='desk'||kind==='workbench'||kind==='counter'||kind==='care'){
    const dims={table:[1.1,.8,.76],desk:[1.1,.65,.77],workbench:[1.4,.8,.85],counter:[1.8,.75,.94],care:[1,.65,.91]}[kind];
    const [w,d,h]=dims;legs(w,d,h-.12);box(p,w,.10,d,0,h,0);
    if(kind==='counter'){box(p,w-.1,.68,d-.1,0,.42,0,color.blue);box(p,.34,.23,.25,.5,h+.16,0,color.dark);for(let i=0;i<4;i++)sphere(p,.08,-.5+i*.12,h+.12,.1,color.rust);}
    if(kind==='workbench'){box(p,.15,.12,.18,.5,h,-.3,color.dark);box(p,.06,.03,.35,-.1,h+.08,0,color.dark,.4);}
    if(kind==='desk'){box(p,.30,.025,.25,0,h+.07,0,color.paper);cylinder(p,.11,.08,.06,.36,h+.47,-.12,color.rust);box(p,.025,.38,.025,.36,h+.22,-.12,color.dark);}
    if(kind==='care'){box(p,.82,.06,.5,0,h+.08,0,color.paper);box(p,.1,.10,.5,-.45,h+.1,0,color.paper);box(p,.1,.10,.5,.45,h+.1,0,color.paper);}
  }else if(kind==='chair'||kind==='bench'||kind==='sofa'){
    const w=kind==='chair'?.5:kind==='bench'?1.5:1.7,d=kind==='sofa'?.8:kind==='chair'?.5:.6;
    legs(w,d,.37);box(p,w,.14,d,0,.45,0,kind==='sofa'?color.rust:color.wood);
    box(p,w,.5,.12,0,.75,-d/2+.04,kind==='sofa'?color.rust:color.wood);
    if(kind==='sofa'){for(const x of [-w/2+.06,w/2-.06])box(p,.14,.35,d,x,.60,0,color.rust);box(p,.3,.28,.11,.3,.73,-.25,color.blue);}
  }else if(kind==='fridge'){
    box(p,.8,1.64,.7,0,.82,0,color.paper);box(p,.78,.015,.03,0,1.2,.356,color.wood);
    box(p,.04,.27,.035,.28,.86,.385,color.dark);box(p,.04,.16,.035,.28,1.39,.385,color.dark);
  }else if(kind==='stove'){
    box(p,.8,.86,.7,0,.43,0,color.blue);box(p,.84,.055,.72,0,.89,0,color.paper);
    box(p,.58,.40,.025,0,.4,.36,color.dark);
    for(const x of [-.21,.21])for(const z of [-.18,.18])cylinder(p,.10,.10,.02,x,.93,z,color.dark);
    for(const x of [-.25,0,.25])sphere(p,.04,x,.75,.37,color.rust);
  }else if(kind==='toilet'){
    box(p,.55,.74,.18,0,.38,-.25,color.paper);sphere(p,.29,0,.37,.1,color.paper,1,.58,1.16);
    cylinder(p,.14,.18,.34,0,.17,.02,color.paper);part(p,new THREE.TorusGeometry(.20,.035,4,10),color.wood,0,.53,.10,1,1.2,1,Math.PI/2);
  }else if(kind==='shower'){
    box(p,.9,.09,.9,0,.045,0,color.paper);box(p,.9,1.85,.055,0,.97,-.425,'#CDD4CE');
    for(const x of [-.42,.42])box(p,.045,1.85,.045,x,.97,.42,color.blue);
    box(p,.9,.045,.9,0,1.91,0,color.blue);box(p,.035,1.1,.035,0,1.17,-.37,color.dark);sphere(p,.11,0,1.71,-.23,color.dark,1,.35,1);
  }else if(kind==='tv'){
    box(p,.75,.11,.45,0,.36,0);legs(.75,.45,.3);box(p,.64,.46,.2,0,.62,0,color.blue);
    box(p,.48,.34,.012,-.04,.64,.11,'#819594');sphere(p,.035,.26,.66,.12,color.paper);
  }else if(kind==='shelf'){
    for(const x of [-.42,.42])box(p,.06,1.7,.35,x,.85,0);box(p,.9,1.7,.035,0,.85,-.16);
    for(const y of [.08,.56,1.08,1.68])box(p,.9,.05,.35,0,y,0);
    for(let j=0;j<3;j++)for(let i=0;i<5;i++)box(p,.09,.26+(i%2)*.07,.24,-.31+i*.14,.23+j*.5,0,[color.blue,color.rust,color.paper,color.sage][i%4]);
  }else if(kind==='memorial'){
    box(p,.75,.12,.55,0,.06,0,'#8E9690');part(p,new THREE.CylinderGeometry(.3,.35,.75,5), '#AEB5AB',0,.5,0,1,1,.7);box(p,.23,.08,.02,0,.65,.24,color.paper);
  }
  return mesh(p,'furniture-'+kind);
}
for(const kind of ['bed','fridge','stove','table','chair','toilet','shower','sofa','tv','shelf','workbench','counter','crib','care','desk','memorial','bench']){
  const scene=new THREE.Group();scene.add(furniture(kind));await save(kind,scene,[kind==='bench'?'output/imagegen/town-flat.png':'output/imagegen/furniture.png']);
}

for(let i=0;i<7;i++)await save('building-house-'+i,createBuilding(10,8,'house',i,{part,box,cylinder,mesh}),['output/imagegen/rework-town.png','output/imagegen/rework-materials.png']);
for(const [name,w,d] of [['shop',9,8],['cafe',9,8],['workshop',13,10]])await save('building-'+name,createBuilding(w,d,name,0,{part,box,cylinder,mesh}),['output/imagegen/rework-town.png','output/imagegen/rework-materials.png']);
await save('environment-old-town',createEnvironment({part,box,cylinder,mesh}),['output/imagegen/rework-town.png','output/imagegen/rework-materials.png']);

const treeParts=[];cylinder(treeParts,.09,.16,1.5,0,.75,0,color.wood,5);
part(treeParts,new THREE.ConeGeometry(.95,2.8,5),'#748071',0,2.15,0,1,1,.84);
part(treeParts,new THREE.ConeGeometry(.7,1.8,5),'#8D947E',.27,2.75,.08,1,1,.84);
const tree=new THREE.Group();tree.add(mesh(treeParts,'tree'));await save('tree',tree,['output/imagegen/town-flat.png']);
const lampParts=[];cylinder(lampParts,.045,.065,2.8,0,1.4,0,color.dark,5);
box(lampParts,.3,.45,.3,0,2.75,0,'#DFD3AD');part(lampParts,new THREE.ConeGeometry(.27,.26,4),color.dark,0,3.10,0);
const lamp=new THREE.Group();lamp.add(mesh(lampParts,'lamp'));await save('lamp',lamp,['output/imagegen/town-flat.png']);
const rocks=[];for(const [x,y,z,s] of [[0,0,0,.5],[.38,-.06,.16,.25],[-.35,-.1,.05,.22]])sphere(rocks,s,x,y+s*.4,z,'#92978C',1,.7,.8);
const rock=new THREE.Group();rock.add(mesh(rocks,'rock'));await save('rock',rock,['output/imagegen/town-flat.png']);

for(const stage of ['infant','toddler','child','teen','adult','elder'])for(let i=0;i<9;i++){
  const {root,animations}=createResident(i,stage,{part,box,cylinder,material});
  await save('resident-'+i+'-'+stage,root,['output/imagegen/rework-residents.png','output/imagegen/rework-materials.png','output/imagegen/rework-life-stages.png'],animations);
}
await writeFile(path.join(root,'docs/assets/model-derivatives.json'),JSON.stringify(registry,null,2));
await writeFile(path.join(root,'assets/public/models/manifest.json'),JSON.stringify(registry));
console.log(JSON.stringify({models:registry.length,bytes:registry.reduce((s,r)=>s+r.bytes,0),characterDraws:registry.find(r=>r.id==='resident-0-adult').draws,maxTriangles:Math.max(...registry.map(r=>r.triangles))}));
