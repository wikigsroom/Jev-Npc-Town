import * as THREE from 'three';
import {GLTFLoader,type GLTF} from 'three/addons/loaders/GLTFLoader.js';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import type {Snapshot,Person} from './types';
import {decisionStatus} from './decision-ui';

type Avatar={root:THREE.Object3D;mixer:THREE.AnimationMixer;clips:Map<string,THREE.AnimationAction>;current:string;key:string;label:HTMLDivElement;person:Person;bubble:HTMLButtonElement;thoughtRevision:number;bubbleUntil:number};
export type Pick={id:string|null;point:THREE.Vector3;kind:'person'|'object'|'building'|'ground'};
export class TownScene {
  renderer:THREE.WebGLRenderer;scene=new THREE.Scene();camera=new THREE.OrthographicCamera();
  cache=new Map<string,GLTF>();loader=new GLTFLoader();world=new THREE.Group();decor=new THREE.Group();
  buildings=new Map<string,THREE.Object3D>();props=new Map<string,{root:THREE.Object3D;version:number;kind:string}>();avatars=new Map<string,Avatar>();
  snapshot:Snapshot|null=null;worldId='';journalBranch='';target=new THREE.Vector3(-18,0,17);angle=.62;zoom=19;follow=true;followId='player';selected='player';editing=false;
  sun=new THREE.DirectionalLight('#F1E0BC',2.4);ambient=new THREE.HemisphereLight('#CBD2CA','#8A8070',2.8);
  selection:THREE.Mesh;ghost:THREE.Mesh|null=null;ghostKind='';ghostRotation=0;placement:{x:number;z:number}|null=null;
  ghostWidth=1;ghostDepth=1;ghostIgnore:string|null=null;placementReason='请选择家中的地面';
  private ray=new THREE.Raycaster();private pointer=new THREE.Vector2();private lastTime=performance.now();
  frames:number[]=[];drawCalls=0;triangles=0;fps=0;quality='balanced';private dragging=false;private moved=false;private px=0;private py=0;
  onPick:(pick:Pick)=>void=()=>{};onHover:(pick:Pick|null)=>void=()=>{};
  labels=document.createElement('div');
  constructor(public canvas:HTMLCanvasElement){
    this.renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'high-performance'});
    this.renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
    this.renderer.shadowMap.enabled=true;this.renderer.shadowMap.type=THREE.PCFShadowMap;
    this.renderer.outputColorSpace=THREE.SRGBColorSpace;this.renderer.toneMapping=THREE.ACESFilmicToneMapping;this.renderer.toneMappingExposure=1.12;
    this.scene.background=new THREE.Color('#77878A');this.scene.fog=new THREE.Fog('#77878A',68,160);
    this.scene.add(this.world,this.decor,this.sun,this.ambient);
    this.sun.position.set(-28,42,22);this.sun.castShadow=true;this.sun.shadow.mapSize.set(2048,2048);
    Object.assign(this.sun.shadow.camera,{left:-43,right:43,top:43,bottom:-43,near:1,far:120});
    this.sun.shadow.bias=-.0006;this.sun.shadow.normalBias=.035;
    const sm=new THREE.MeshBasicMaterial({color:'#B86645',transparent:true,opacity:.8,depthWrite:false});
    this.selection=new THREE.Mesh(new THREE.RingGeometry(.43,.49,32),sm);this.selection.rotation.x=-Math.PI/2;this.selection.position.y=.025;this.scene.add(this.selection);
    this.labels.id='world-labels';document.querySelector('#app')!.append(this.labels);
    this.camera.near=.1;this.camera.far=200;
    this.resize();window.addEventListener('resize',()=>this.resize());
    canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();window.dispatchEvent(new Event('jev-graphics-lost'));});
    canvas.addEventListener('webglcontextrestored',()=>window.dispatchEvent(new Event('jev-graphics-restored')));
    canvas.addEventListener('dblclick',event=>{const p=this.pick(event.clientX,event.clientY);if(p?.kind==='person'&&p.id)this.focus(p.id);});
    canvas.addEventListener('contextmenu',e=>e.preventDefault());
    canvas.addEventListener('pointerdown',e=>{if(e.button===2){this.dragging=true;this.moved=false;this.px=e.clientX;this.py=e.clientY;canvas.setPointerCapture(e.pointerId);}});
    canvas.addEventListener('pointermove',e=>{
      if(this.dragging){this.angle-=(e.clientX-this.px)*.007;this.px=e.clientX;this.py=e.clientY;this.moved=true;}
      else{const pick=this.pick(e.clientX,e.clientY);if(this.ghost&&pick){this.placement={x:Math.round(pick.point.x*2)/2,z:Math.round(pick.point.z*2)/2};this.ghost.position.set(this.placement.x,.4,this.placement.z);this.checkPlacement();}this.onHover(pick);}
    });
    canvas.addEventListener('pointerup',e=>{if(e.button===2){this.dragging=false;canvas.releasePointerCapture(e.pointerId);}else if(e.button===0){const p=this.pick(e.clientX,e.clientY);if(p)this.onPick(p);}});
    canvas.addEventListener('wheel',e=>{e.preventDefault();this.zoom=THREE.MathUtils.clamp(this.zoom*Math.exp(e.deltaY*.001),7,46);this.resize();},{passive:false});
  }
  resize(){
    const w=this.canvas.clientWidth||innerWidth,h=this.canvas.clientHeight||innerHeight,aspect=w/h;
    this.renderer.setSize(w,h,false);this.camera.left=-this.zoom*aspect/2;this.camera.right=this.zoom*aspect/2;this.camera.top=this.zoom/2;this.camera.bottom=-this.zoom/2;this.camera.updateProjectionMatrix();
  }
  async init(onProgress:(n:number)=>void){
    const manifest=await fetch('./models/manifest.json').then(r=>r.json()) as {id:string}[];
    const pigment=await new THREE.TextureLoader().loadAsync('./art/paint-atlas.webp');pigment.colorSpace=THREE.SRGBColorSpace;pigment.flipY=true;pigment.anisotropy=Math.min(8,this.renderer.capabilities.getMaxAnisotropy());
    let count=0;
    await Promise.all(manifest.map(async item=>{const gltf=await this.loader.loadAsync('./models/'+item.id+'.glb');gltf.scene.traverse(o=>{if(o instanceof THREE.Mesh){const materials=Array.isArray(o.material)?o.material:[o.material];for(const m of materials)if(m instanceof THREE.MeshStandardMaterial&&m.name==='painterly-atlas'){m.map=pigment;m.needsUpdate=true;}}});this.cache.set(item.id,gltf);onProgress(++count/manifest.length);}));
    this.makeEnvironment();
  }
  asset(name:string){
    const item=this.cache.get(name);if(!item)throw new Error('缺少本地素材：'+name);
    const root=item.scene.clone(true);root.traverse(o=>{if(o instanceof THREE.Mesh){o.castShadow=true;o.receiveShadow=true;}});return root;
  }
  makeEnvironment(){
    this.decor.add(this.asset('environment-old-town'));
    const waterTexture=new THREE.TextureLoader().load('./art/paint-water.webp');
    waterTexture.colorSpace=THREE.SRGBColorSpace;waterTexture.wrapS=waterTexture.wrapT=THREE.RepeatWrapping;waterTexture.repeat.set(16,16);
    const water=new THREE.Mesh(new THREE.PlaneGeometry(200,200),new THREE.MeshStandardMaterial({map:waterTexture,color:'#AAB5B5',roughness:.88,metalness:.02}));
    water.rotation.x=-Math.PI/2;water.position.y=-2.25;water.receiveShadow=true;this.decor.add(water);
  }
  setQuality(q:string){
    this.quality=q;this.renderer.setPixelRatio(Math.min(devicePixelRatio,q==='low'?1:q==='high'?2:1.5));
    this.renderer.shadowMap.enabled=q!=='low';this.resize();
  }
  setSnapshot(s:Snapshot){
    this.snapshot=s;
    if(s.id!==this.worldId){this.clearWorld();this.worldId=s.id;this.follow=true;this.selected='player';}
    if(s.decision_branch!==this.journalBranch){
      this.journalBranch=s.decision_branch;
      for(const a of this.avatars.values()){a.thoughtRevision=-1;a.bubbleUntil=0;a.bubble.hidden=true;}
    }
    if(!this.buildings.size){
      for(const b of s.buildings){const key=b.kind==='house'?'building-house-'+(Number(b.id.replace('home',''))%7):'building-'+b.kind;const g=this.asset(key);g.position.set(b.x,0,b.z);g.userData={kind:'building',id:b.id};this.world.add(g);this.buildings.set(b.id,g);}
    }
    const propIds=new Set(s.objects.map(o=>o.id));
    for(const [id,p] of this.props)if(!propIds.has(id)){this.world.remove(p.root);this.props.delete(id);}
    for(const o of s.objects){
      let cached=this.props.get(o.id);
      if(cached&&cached.kind!==o.kind){this.world.remove(cached.root);this.props.delete(o.id);cached=undefined;}
      if(!cached){const root=this.asset(o.kind);root.userData={kind:'object',id:o.id};this.world.add(root);cached={root,version:-1,kind:o.kind};this.props.set(o.id,cached);}
      if(cached.version!==o.version){cached.root.position.set(o.x,0,o.z);cached.root.rotation.y=THREE.MathUtils.degToRad(o.rotation);cached.version=o.version;}
    }
    const peopleIds=new Set(s.people.map(p=>p.id));
    for(const [id,a] of this.avatars)if(!peopleIds.has(id)){this.releaseAvatar(a);this.avatars.delete(id);}
    for(const p of s.people){
      const key='resident-'+p.appearance+'-'+p.stage;
      let a=this.avatars.get(p.id);
      if(a&&a.key!==key){this.releaseAvatar(a);this.avatars.delete(p.id);a=undefined;}
      if(!a){
        const gltf=this.cache.get(key)!;const root=cloneSkeleton(gltf.scene);root.position.set(p.x,0,p.z);root.userData={id:p.id,kind:'person'};
        root.traverse(o=>{if(o instanceof THREE.Mesh){o.castShadow=true;o.receiveShadow=true;}});
        const mixer=new THREE.AnimationMixer(root),clips=new Map(gltf.animations.map(c=>[c.name,mixer.clipAction(c)]));
        const label=document.createElement('div');label.className='person-label';label.textContent=p.name;this.labels.append(label);
        const bubble=document.createElement('button');bubble.className='thought-bubble';bubble.hidden=true;label.append(bubble);
        a={root,mixer,clips,current:'',key,label,person:p,bubble,thoughtRevision:-1,bubbleUntil:0};this.avatars.set(p.id,a);this.world.add(root);
      }
      a.person=p;
      const thought=s.thoughts?.find(t=>t.actor===p.id);
      if(thought&&thought.revision!==a.thoughtRevision){
        a.thoughtRevision=thought.revision;
        a.bubble.textContent=(thought.status==='thinking'?'正在权衡…':thought.chosen_label||decisionStatus[thought.status]||thought.status);
        const caption=document.createElement('small');caption.textContent=thought.source_label+' · '+(decisionStatus[thought.status]||thought.status);a.bubble.append(caption);
        a.bubble.title=thought.source_label+' · '+(decisionStatus[thought.status]||thought.status)+'\n'+thought.summary+'\n点击查看这次决定';
        a.bubble.dataset.do='decision-detail';a.bubble.dataset.actor=p.id;a.bubble.dataset.id=thought.id;
        a.bubble.dataset.status=thought.status;a.bubble.setAttribute('aria-label',p.name+'的新决定：'+a.bubble.textContent+'，点击查看详情');
        a.bubbleUntil=s.time-thought.updated<15?performance.now()+7000:0;
      }
    }
  }
  private releaseAvatar(a:Avatar){
    a.mixer.stopAllAction();a.mixer.uncacheRoot(a.root);
    // Skeletons belong to an instance; shared GLTF geometry and material stay cached.
    const skeletons=new Set<THREE.Skeleton>();
    a.root.traverse(o=>{if(o instanceof THREE.SkinnedMesh)skeletons.add(o.skeleton);});
    for(const skeleton of skeletons)skeleton.dispose();
    this.world.remove(a.root);a.label.remove();
  }
  clearWorld(){
    for(const a of this.avatars.values())this.releaseAvatar(a);
    this.avatars.clear();this.buildings.clear();this.props.clear();this.world.clear();
  }
  animateAvatar(a:Avatar,dt:number){
    const p=a.person,action=p.action;
    let clip=p.moving||action?.phase==='walking'?'walk':'idle';
    let x=p.x,z=p.z,y=0;
    if(action?.phase==='active'){
      const map:Record<string,string>={sleep:'sleep',rest:'sit',eat:'eat',read:'study',study:'study',work:'work',cook:'work',care:'care',chat:'chat',help:'chat',mentor:'chat',invite:'chat',family:'chat',partner:'chat',toilet:'sit',shower:'work',relax:'sit',remember:'idle'};
      clip=map[action.kind]||'idle';
      const target=this.snapshot!.objects.find(o=>o.id===action.target);
      if(target){
        if(clip==='sleep'){x=target.x;z=target.z+.65;y=.67;}
        else if(clip==='sit'&&['chair','sofa','bench','toilet'].includes(target.kind)){x=target.x;z=target.z;y=-.22;}
        else if(clip==='eat'&&target.kind!=='table')clip='work';
      }
    }
    if(p.stage==='infant')clip='idle';
    if(clip!==a.current){a.clips.get(a.current)?.fadeOut(.18);a.clips.get(clip)?.reset().fadeIn(.18).play();a.current=clip;}
    a.mixer.update(this.snapshot!.paused||!this.snapshot!.focused?0:dt);
    const alpha=1-Math.exp(-dt*(p.id==='player'?35:14));
    a.root.position.lerp(new THREE.Vector3(x,y,z),alpha);
    const rotationTarget=action?.phase==='active'&&typeof action.target==='string'?this.snapshot!.objects.find(o=>o.id===action.target):undefined;
    const heading=rotationTarget?THREE.MathUtils.degToRad(rotationTarget.rotation)+(clip==='sleep'?0:Math.PI):p.heading;
    a.root.rotation.y+=Math.atan2(Math.sin(heading-a.root.rotation.y),Math.cos(heading-a.root.rotation.y))*alpha;
    const at=a.root.position.clone();at.y+=p.stage==='infant'?.7:p.stage==='toddler'?1.15:2.0;
    at.project(this.camera);
    const visible=at.z>-1&&at.z<1&&Math.abs(at.x)<1.05&&Math.abs(at.y)<1.05&&this.snapshot!.has_game;
    a.label.hidden=!visible;a.label.classList.toggle('selected',p.id===this.selected);
    a.bubble.hidden=!visible||performance.now()>a.bubbleUntil;
    if(visible)a.label.style.transform='translate('+((at.x*.5+.5)*this.canvas.clientWidth)+'px,'+((-at.y*.5+.5)*this.canvas.clientHeight)+'px) translate(-50%,-100%)';
  }
  render(){
    const now=performance.now(),elapsed=now-this.lastTime;this.lastTime=now;const dt=Math.min(.1,elapsed/1000);
    if(elapsed<500){this.frames.push(elapsed);if(this.frames.length>36000)this.frames.shift();}
    if(this.snapshot){
      const player=this.avatars.get(this.followId);
      if(this.follow&&player)this.target.lerp(new THREE.Vector3(player.root.position.x,0,player.root.position.z),1-Math.exp(-dt*5));
      this.camera.position.set(this.target.x+Math.sin(this.angle)*42,this.target.y+36,this.target.z+Math.cos(this.angle)*42);this.camera.lookAt(this.target);
      for(const a of this.avatars.values())this.animateAvatar(a,dt);
      for(const b of this.snapshot.buildings){
        const inside=this.snapshot.people.some(p=>(p.id==='player'||p.id===this.selected)&&Math.abs(p.x-b.x)<b.w/2+.2&&Math.abs(p.z-b.z)<b.d/2+.2);
        const cut=inside||this.selected===b.id||(this.editing&&b.id==='home0');
        const root=this.buildings.get(b.id)!;
        root.getObjectByName('roof')!.visible=!cut;
        root.getObjectByName('wall-front')!.visible=!(cut&&Math.cos(this.angle)>0);
        root.getObjectByName('wall-back')!.visible=!(cut&&Math.cos(this.angle)<0);
        root.getObjectByName('wall-right')!.visible=!(cut&&Math.sin(this.angle)>0);
        root.getObjectByName('wall-left')!.visible=!(cut&&Math.sin(this.angle)<0);
      }
      const selected=this.avatars.get(this.selected)?.root||this.props.get(this.selected)?.root;
      this.selection.visible=!!selected&&this.snapshot.has_game;
      if(selected)this.selection.position.set(selected.position.x,.03,selected.position.z);
      const hour=(this.snapshot.time%1440)/60,daylight=hour>=7&&hour<19;
      this.sun.intensity=THREE.MathUtils.lerp(this.sun.intensity,daylight?2.4:.55,dt*.5);
      this.ambient.intensity=THREE.MathUtils.lerp(this.ambient.intensity,daylight?2.8:1.55,dt*.5);
    }
    this.renderer.render(this.scene,this.camera);this.drawCalls=this.renderer.info.render.calls;this.triangles=this.renderer.info.render.triangles;
  }
  direction(x:number,z:number){return {x:Math.cos(this.angle)*x+Math.sin(this.angle)*z,z:-Math.sin(this.angle)*x+Math.cos(this.angle)*z};}
  pan(x:number,z:number,dt:number){const v=this.direction(x,z);this.target.x=THREE.MathUtils.clamp(this.target.x+v.x*dt*13,-30,30);this.target.z=THREE.MathUtils.clamp(this.target.z+v.z*dt*13,-30,30);this.follow=false;}
  focus(id='player'){const o=this.avatars.get(id)?.root||this.buildings.get(id)||this.props.get(id)?.root;if(o){this.target.copy(o.position);this.target.y=0;this.follow=this.avatars.has(id);this.followId=id;this.selected=id;}}
  pick(clientX:number,clientY:number):Pick|null{
    const r=this.canvas.getBoundingClientRect();this.pointer.set((clientX-r.left)/r.width*2-1,-(clientY-r.top)/r.height*2+1);this.ray.setFromCamera(this.pointer,this.camera);
    if(this.ghost){const point=new THREE.Vector3();if(this.ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0,1,0),0),point))return {id:null,kind:'ground',point};}
    const hits=this.ray.intersectObjects(this.world.children,true);
    for(const hit of hits){
      let node:THREE.Object3D|null=hit.object,owner:THREE.Object3D|null=null,visible=true;
      while(node){if(!node.visible)visible=false;if(node.userData.id)owner=node;node=node.parent;}
      if(visible&&owner)return {id:owner.userData.id,kind:owner.userData.kind,point:hit.point};
    }
    const point=new THREE.Vector3();if(this.ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0,1,0),0),point))return {id:null,kind:'ground',point};
    return null;
  }
  preview(kind:string|null,w=1,d=1,ignore:string|null=null){
    if(this.ghost){this.scene.remove(this.ghost);this.ghost.geometry.dispose();(this.ghost.material as THREE.Material).dispose();this.ghost=null;}
    this.ghostKind=kind||'';this.placement=null;this.ghostWidth=w;this.ghostDepth=d;this.ghostIgnore=ignore;
    if(kind){this.ghost=new THREE.Mesh(new THREE.BoxGeometry(w,.8,d),new THREE.MeshBasicMaterial({color:'#48626A',transparent:true,opacity:.32,depthWrite:false}));this.ghost.position.set(0,-20,0);this.ghost.rotation.y=THREE.MathUtils.degToRad(this.ghostRotation);this.scene.add(this.ghost);}
  }
  checkPlacement(){
    if(!this.ghost||!this.placement||!this.snapshot)return;
    const s=this.snapshot,b=s.buildings.find(b=>b.id==='home0')!,{x,z}=this.placement;
    const [w,d]=this.ghostRotation%180===0?[this.ghostWidth,this.ghostDepth]:[this.ghostDepth,this.ghostWidth];
    let reason='';
    if(Math.abs(x-b.x)+w/2>b.w/2-.35||Math.abs(z-b.z)+d/2>b.d/2-.35)reason='请把家具完整放在自己的住宅内';
    else if(Math.abs(x-b.x)<w/2+.9&&z+d/2>b.z+b.d/2-1.4)reason='请保留门口通道';
    else if(s.objects.some(o=>{if(o.id===this.ghostIgnore)return false;const [ow,od]=o.rotation%180===0?[o.w,o.d]:[o.d,o.w];return Math.abs(x-o.x)<(w+ow)/2+.08&&Math.abs(z-o.z)<(d+od)/2+.08;}))reason='与现有家具重叠了';
    else if(s.people.some(p=>Math.abs(x-p.x)<w/2+.3&&Math.abs(z-p.z)<d/2+.3))reason='这里有人，请先移开角色';
    const h=s.households.find(h=>h.id==='house0')!;
    if(!reason&&!this.ghostIgnore&&h.money-h.reserved_money<s.catalog[this.ghostKind].price*100)reason='可用余额不足';
    this.placementReason=reason;
    (this.ghost.material as THREE.MeshBasicMaterial).color.set(reason?'#B86645':'#48626A');
    const tip=document.querySelector('#placement-tip');if(tip)tip.textContent=reason||'点击放置 · R 旋转 · Esc 取消';
  }
  rotatePreview(){this.ghostRotation=(this.ghostRotation+90)%360;if(this.ghost)this.ghost.rotation.y=THREE.MathUtils.degToRad(this.ghostRotation);this.checkPlacement();}
  metrics(){const f=[...this.frames].sort((a,b)=>a-b);return {frames:f.length,p50_ms:f[Math.floor(f.length*.5)],p95_ms:f[Math.floor(f.length*.95)],drawCalls:this.drawCalls,triangles:this.triangles,avatars:this.avatars.size,geometries:this.renderer.info.memory.geometries,textures:this.renderer.info.memory.textures};}
}
