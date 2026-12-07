// ================= WORLD RENDERER: world.json -> scene =================
const DOORS={},meta={},baseN=scene.children.length;
const KC={reads:[0x22d3ee,-2.2,'Reads'],writes:[0xf59e0b,-1.1,'Writes'],calls:[0xe2e8f0,0,'Calls'],emits:[0xc084fc,1.1,'Emits'],external_call:[0x4ade80,2.2,'External']};
const TY={teller:['stone',1],storefront:['plaster',0],kiosk:['glass',0],back_office:['brick',0],foundry:['brick',0],gatehouse:['stone',0],ledger:['plaster',1],safe:['stone',0],signpost:['plaster',0],bulletin_board:['plaster',0],outpost:['glass',0]};
const mBar=M({color:0xd97706,emissive:0xf59e0b,emissiveIntensity:.7,roughness:.4}),mPost=M({color:0x2f3338,metalness:.6,roughness:.4}),mPad=M({color:0xcfc6b0,roughness:.85});
let WD=null,layers={},overlay=[],pedS=null,cars=[],labelsG=null,CAM={},activeId=null,hoverId=null,lens='all',tw=null,sunFit=null;
const rmc=new Map(),rmat=len=>{const k=Math.max(1,Math.round(len/3));if(!rmc.has(k))rmc.set(k,roadMat(k*3));return rmc.get(k)};
const sprite=(t,sz,col,sx,sy)=>{const c=cvs(512,128),x=c.getContext('2d');x.font='600 '+sz+'px system-ui,sans-serif';x.textAlign='center';x.textBaseline='middle';x.lineWidth=9;x.strokeStyle='rgba(8,12,20,.92)';x.strokeText(t,256,64);x.fillStyle=col;x.fillText(t,256,64);
 const s=new THREE.Sprite(new THREE.SpriteMaterial({map:tex(c),transparent:true,depthWrite:false,fog:false}));s.scale.set(sx,sy,1);return s};
function offsetPath(p,d){const n=(a,b)=>{const dx=b[0]-a[0],dz=b[1]-a[1],l=Math.hypot(dx,dz)||1;return[-dz/l,dx/l]};
 return p.map((q,i)=>{const a=i>0?n(p[i-1],q):null,b=i<p.length-1?n(q,p[i+1]):null;let o;
  if(a&&b)o=(Math.abs(a[0]-b[0])<1e-6&&Math.abs(a[1]-b[1])<1e-6)?a:[a[0]+b[0],a[1]+b[1]];else o=a||b;return V(q[0]+o[0]*d,.34,-(q[1]+o[1]*d))})}
function clearWorld(){while(scene.children.length>baseN){const o=scene.children[scene.children.length-1];scene.remove(o);o.traverse(x=>{if(x.geometry)x.geometry.dispose()})}
 pick.length=lensT.length=small.length=props.length=decalG.length=0;for(const k in meta)delete meta[k];layers={};overlay=[];cars=[];pedS=null;activeId=hoverId=null}
function fitSun(bd){const cx=bd.x+bd.w/2,cz=-(bd.z+bd.d/2),h=Math.max(bd.w,bd.d)*.62;SS=Math.max(1,h/110);Object.assign(sun.shadow.camera,{left:-h,right:h,top:h,bottom:-h,near:10,far:700*SS});sun.shadow.camera.updateProjectionMatrix();sun.target.position.set(cx,0,cz)}
function buildWorld(wd){
 clearWorld();WD=wd;const bd=wd.bounds,cx=bd.x+bd.w/2,cz=-(bd.z+bd.d/2),span=Math.max(bd.w,bd.d),dd=new THREE.Object3D();
 const gp=new THREE.Mesh(new THREE.PlaneGeometry(span*5,span*5).rotateX(-Math.PI/2),M({color:0x4f5b3f,roughness:1}));gp.position.set(cx,-.02,cz);gp.receiveShadow=true;scene.add(gp);
 const road=(rc,y)=>{const hz=rc.w>=rc.d,len=hz?rc.w:rc.d,g=new THREE.PlaneGeometry(len,hz?rc.d:rc.w).rotateX(-Math.PI/2);if(!hz)g.rotateY(Math.PI/2);
  const m=new THREE.Mesh(g,rmat(len));m.position.set(rc.x+rc.w/2,y,-(rc.z+rc.d/2));m.receiveShadow=true;scene.add(m)};
 wd.avenues.forEach(a=>road(a,.03));road(wd.trunk,.035);
 wd.districts.forEach(d=>{const r=d.rect,p=new THREE.Mesh(new THREE.PlaneGeometry(r.w,r.d).rotateX(-Math.PI/2),M({map:tex(paver,r.w/8,r.d/8),roughness:.85}));p.position.set(r.x+r.w/2,.015,-(r.z+r.d/2));p.receiveShadow=true;scene.add(p);d.streets.forEach(s=>road(s.rect,.04));road(d.spine,.045)});
 // lot pads, doors lamps, buildings
 const B=wd.buildings,pads=new THREE.InstancedMesh(new THREE.BoxGeometry(1,.2,1),mPad,B.length),lampI=new THREE.InstancedMesh(new THREE.BoxGeometry(.5,.25,.5),mLamp,B.length);labelsG=new THREE.Group();scene.add(labelsG);
 let G=0;B.forEach((b,i)=>{const r=b.rect,[type,col]=TY[b.archetype]||['plaster',0],h=Math.max(6,b.height*2.4),x=r.x+r.w/2,z=-(r.z+r.d/2);G+=b.door.gates.length;
  dd.rotation.set(0,0,0);dd.scale.set(r.w+2,1,r.d+1);dd.position.set(x,.1,z-.5);dd.updateMatrix();pads.setMatrixAt(i,dd.matrix);
  dd.scale.set(1,1,1);dd.position.set(b.door.x,3.9,-b.door.z+.5);dd.updateMatrix();lampI.setMatrixAt(i,dd.matrix);
  building({x,z,w:r.w,d:r.d,h,type,id:b.graph_id,face:1,col});meta[b.graph_id]={b,pos:V(x,h+3,z),x,z,h};
  const s=sprite(b.label.replace(/\(.*\)/,'()'),38,'#e2e8f0',24,6);s.position.set(x,h+5,z);labelsG.add(s)});
 pads.receiveShadow=true;scene.add(pads,lampI);small.push(lampI);
 // gates (modifiers) as barrier arms in front of each guarded door
 if(G){const bars=new THREE.InstancedMesh(new THREE.BoxGeometry(3.2,.14,.14),mBar,G),posts=new THREE.InstancedMesh(new THREE.CylinderGeometry(.1,.1,1.4,8),mPost,G);let n=0;
  B.forEach(b=>b.door.gates.forEach((g,k)=>{const zz=-b.door.z+1.5+k*1.1;dd.position.set(b.door.x,1.15,zz);dd.updateMatrix();bars.setMatrixAt(n,dd.matrix);dd.position.set(b.door.x-1.7,.8,zz);dd.updateMatrix();posts.setMatrixAt(n++,dd.matrix)}));
  bars.castShadow=posts.castShadow=true;scene.add(bars,posts);small.push(bars)}
 // district gate arches, lamps and trees on the spine strips
 const lp=[],tp=[];wd.districts.forEach(d=>{const sx=d.spine.x+d.spine.w,gx=d.gate[0],gz=-(d.gate[1]+3);
  [-1,1].forEach(s=>{const p=new THREE.Mesh(new THREE.BoxGeometry(.9,6,.9),mTrim);p.position.set(gx+s*5.2,3,gz);p.castShadow=true;scene.add(p)});
  const l=new THREE.Mesh(new THREE.BoxGeometry(11.6,.9,1.1),mTrim);l.position.set(gx,6.2,gz);l.castShadow=true;scene.add(l);
  const sg=sprite(d.name+' · '+d.archetype,46,'#f8fafc',44,11);sg.position.set(gx,10.2,gz);scene.add(sg);
  for(let z=d.rect.z+8;z<d.rect.z+d.rect.d-6;z+=16){if(d.streets.some(s=>z>s.rect.z-2&&z<s.rect.z+s.rect.d+2))continue;lp.push([sx+1.2,-z]);if(z%32<16)tp.push([sx+3,-z])}});
 const poles=new THREE.InstancedMesh(new THREE.CylinderGeometry(.07,.09,6,6),mPost,lp.length||1),heads=new THREE.InstancedMesh(new THREE.BoxGeometry(.9,.18,.4),mLamp,lp.length||1);
 lp.forEach(([x,z],i)=>{dd.scale.set(1,1,1);dd.position.set(x,3.2,z);dd.updateMatrix();poles.setMatrixAt(i,dd.matrix);dd.position.set(x,6.1,z);dd.updateMatrix();heads.setMatrixAt(i,dd.matrix)});poles.count=heads.count=lp.length;poles.castShadow=true;scene.add(poles,heads);small.push(heads);
 const tr=new THREE.InstancedMesh(new THREE.CylinderGeometry(.14,.2,2.6,7),M({color:0x5c4938}),tp.length||1),cr=new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1.5,1),M({color:0x5f8040,roughness:.85}),tp.length||1);
 tp.forEach(([x,z],i)=>{const s=.85+(i*37%10)/25;dd.scale.set(1,1,1);dd.position.set(x,1.5,z);dd.updateMatrix();tr.setMatrixAt(i,dd.matrix);dd.position.set(x,3.7,z);dd.scale.set(s,s,s);dd.updateMatrix();cr.setMatrixAt(i,dd.matrix)});tr.count=cr.count=tp.length;tr.castShadow=cr.castShadow=true;scene.add(tr,cr);
 mergeAll();
 // people on the streets
 const paths=[];wd.districts.forEach(d=>d.streets.forEach((s,i)=>{const x0=d.spine.x+d.spine.w+4,x1=s.rect.x+s.rect.w-6;if(x1-x0>10)paths.push({x0,x1,z:-(s.cz+(i%2?1.9:-1.9))})}));
 const NP=Math.min(60,paths.length*2);if(NP){const pB=new THREE.InstancedMesh(new THREE.CapsuleGeometry(.2,.5,4,8),WK(M({color:0xffffff,roughness:.6}),0),NP),pH=new THREE.InstancedMesh(new THREE.SphereGeometry(.17,8,8),WK(M({color:0xd9b99b,roughness:.6}),0),NP),pL=new THREE.InstancedMesh(new THREE.BoxGeometry(.3,.7,.16),WK(M({color:0x1f2937}),1),NP);
  const pal=[0x334155,0x7c2d12,0x1e3a5f,0x3f3f46,0x14532d,0x6b21a8,0x9a3412];[pB,pH,pL].forEach(m=>{m.castShadow=true;m.frustumCulled=false;scene.add(m)});
  const list=Array.from({length:NP},(_,i)=>{pB.setColorAt(i,new THREE.Color(pal[i%7]));const p=paths[i%paths.length];return{p,t:(i*.37)%1,d:i%3?1:-1,v:1.3+(i%5)*.12,s:.9+(i%4)*.07}});pB.instanceColor.needsUpdate=true;pedS={pB,pH,pL,list,NP}}
 // cars on the avenues
 const cl=[0xb91c1c,0x1e3a8a,0xe5e7eb,0x14532d,0xf59e0b,0x27272a,0x7f1d1d,0x0f172a];
 for(let i=0;i<8;i++){const a=wd.avenues[i%wd.avenues.length],d=i%2?-1:1;cars.push({g:car(cl[i]),a,d,x:a.x+(a.w*((i*.37)%1)),z:-(a.z+a.d/2)+d*3.4,v:0,max:7+(i%3)})}
 // links: merged flow ribbons per kind
 const by={};wd.links.forEach(l=>(by[l.kind]=by[l.kind]||[]).push(l));
 Object.entries(by).forEach(([k,ls])=>{const[col,lane]=KC[k]||[0xffffff,0],geos=[];let f=null;ls.forEach(l=>{if(l.path.length<2)return;const r=ribbon(offsetPath(l.path,lane),new THREE.Color(col));scene.remove(r.m);geos.push(r.m.geometry);f=f||r});
  if(!f)return;f.u.len.value=1e7;f.u.prog.value=1;f.u.al.value=.55;const m=new THREE.Mesh(mergeGeometries(geos,false),f.m.material);m.renderOrder=5;m.frustumCulled=false;scene.add(m);layers[k]={m,u:f.u}});
 // cameras / sun / sky
 const d0=wd.districts.find(d=>d.graph_id)||wd.districts[0],sx=d0.spine.x+d0.spine.w/2;
 CAM={overview:[[cx+span*.12,span*.55+40,cz+span*.6],[cx,0,cz]],street:[[sx,3.8,-d0.rect.z+16],[sx,5,-(d0.rect.z+d0.rect.d*.7)]],plan:[[cx,span*1.35,cz+1],[cx,0,cz]]};
 controls.maxDistance=Math.max(330,span*2.2);fitSun(bd);setSky();renderer.shadowMap.needsUpdate=true;applyLens();
 camera.position.set(...CAM.overview[0]);controls.target.set(...CAM.overview[1]);tw=null;
 $('leg').innerHTML=Object.entries(by).map(([k])=>'<span><i style="background:#'+KC[k][0].toString(16).padStart(6,'0')+'"></i>'+KC[k][2]+'</span>').join('')+'<span><i style="background:#f59e0b;border-radius:2px"></i>Gate</span>';
 $('cap').textContent=wd.source.split('/').pop()+' · '+B.length+' buildings · '+wd.links.length+' connections · tap a building';
 const first=B.find(b=>b.archetype==='teller'||b.archetype==='storefront')||B[0];if(first)setActive(first.graph_id,false);
 resetReplay();
}
// ---------- camera, selection, callout, info ----------
const tween=(p,t)=>{tw={sp:camera.position.clone(),ep:V(...p),st:controls.target.clone(),et:V(...t),t:0}};controls.addEventListener('start',()=>{tw=null});
const short=id=>id.replace(/^bld:/,'').replace(/^(fn|var|mod|event|ext):/,'').replace(/\(.*\)/,'()');
function highlight(id){overlay.forEach(o=>{scene.remove(o.m);o.m.geometry.dispose()});overlay=[];Object.values(layers).forEach(L=>L.u.al.value=id?.1:.55);if(!id)return;
 WD.links.forEach(l=>{if(l.from!=='bld:'+id&&l.to!=='bld:'+id||l.path.length<2)return;const[col,lane]=KC[l.kind]||[0xffffff,0],r=ribbon(offsetPath(l.path,lane),new THREE.Color(col));r.u.prog.value=1;r.m.renderOrder=6;overlay.push(r)})}
function info(){const m=meta[activeId];if(!m)return'';const b=m.b,a=b.attrs,id='bld:'+activeId,L=[b.label,b.archetype+(b.location?'  ·  '+b.location.file+':'+b.location.start+'-'+b.location.end:''),''];
 if(a.visibility)L.push(a.visibility+' · '+a.mutability+(a.steps!=null?' · '+a.steps+' steps · '+a.branches+' branches':''));
 if(a.var_type)L.push(a.var_type+(a.constant?' · constant':'')+(a.immutable?' · immutable':''));
 if(b.door.gates.length)L.push('gates: '+b.door.gates.map(short).join(' → '));
 Object.keys(KC).forEach(k=>{const x=WD.links.filter(l=>l.kind===k&&(l.from===id||l.to===id)).map(l=>(l.from===id?'→ ':'← ')+short(l.from===id?l.to:l.from)+(l.provenance&&l.provenance!=='resolved'?' ('+l.provenance+')':''));if(x.length)L.push(KC[k][2].toLowerCase()+': '+x.join(', '))});return L.join('\n')}
function setActive(id,fly=true){const m=meta[id];if(!m)return;activeId=id;$('bc').textContent=m.b.label;highlight(id);if($('dr').classList.contains('on'))$('dr').textContent=info();if(fly)tween([m.x,30,m.z+40],[m.x,4,m.z])}
const callout=$('co'),cv2=V(0,0,0);
function updCallout(){const m=meta[hoverId||activeId];if(!m){callout.style.display='none';return}cv2.copy(m.pos).project(camera);
 if(cv2.z>1||Math.abs(cv2.x)>1.1||Math.abs(cv2.y)>1.1){callout.style.display='none';return}callout.style.display='block';callout.style.left=(cv2.x*.5+.5)*W()+'px';callout.style.top=(-cv2.y*.5+.5)*H()+'px';
 callout.style.opacity=clamp(1.2-(camera.position.distanceTo(m.pos)-140)/220,.15,1);const a=m.b.attrs;$('cot').textContent=m.b.label;$('cos').textContent=m.b.archetype+(a.visibility?' · '+a.visibility+' '+a.mutability:'')}
const ray=new THREE.Raycaster(),mp=new THREE.Vector2();let down=null;
renderer.domElement.addEventListener('pointerdown',e=>down=[e.clientX,e.clientY]);
renderer.domElement.addEventListener('pointermove',e=>{mp.set(e.clientX/W()*2-1,-e.clientY/H()*2+1);ray.setFromCamera(mp,camera);const h=ray.intersectObjects(pick,false);hoverId=h.length?h[0].object.userData.nodeId:null;renderer.domElement.style.cursor=hoverId?'pointer':'default'});
renderer.domElement.addEventListener('click',e=>{if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;if(hoverId)setActive(hoverId);else{activeId=null;highlight(null)}});
// ---------- lenses & menu ----------
function applyLens(){const S={all:null,state:new Set(),calls:new Set(),gates:new Set()};WD.links.forEach(l=>{const s=(l.kind==='reads'||l.kind==='writes')?S.state:S.calls;s.add(l.from.slice(4));s.add(l.to.slice(4))});
 WD.buildings.forEach(b=>{if(b.archetype==='gatehouse'||b.door.gates.length){S.gates.add(b.graph_id);b.door.gates.forEach(g=>S.gates.add(g))}});
 const f=S[lens];lensT.forEach(m=>{m.material=!f||f.has(m.userData.lid)?m.userData.orig:mGhost});
 const vis={all:Object.keys(KC),state:['reads','writes'],calls:['calls','emits','external_call'],gates:[]}[lens];Object.entries(layers).forEach(([k,L])=>L.m.visible=vis.includes(k))}
$('lens').querySelectorAll('button').forEach(b=>b.onclick=()=>{lens=b.dataset.l;$('lens').querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));applyLens()});
$('cams').querySelectorAll('button').forEach(b=>b.onclick=()=>tween(...CAM[b.dataset.c]));
$('mb').onclick=()=>$('menu').classList.toggle('on');
const toggleInfo=()=>{$('dr').classList.toggle('on');$('bcode').classList.toggle('on');$('dr').textContent=info()};$('bcode').onclick=toggleInfo;
$('blab').onclick=()=>{labelsG.visible=!labelsG.visible;$('blab').classList.toggle('on',labelsG.visible)};
$('brain').onclick=()=>{rain=!rain;$('brain').classList.toggle('on',rain);roadMats.forEach(m=>m.roughness=rain?.38:1);setSky()};
$('bfog').onclick=()=>{fogOn=!fogOn;$('bfog').classList.toggle('on',fogOn);setSky()};
$('tod').oninput=e=>{sunEl=+e.target.value;setSky()};
const ws=$('ws');Object.keys(WORLDS).forEach((k,i)=>{const b=document.createElement('button');b.textContent=k;if(!i)b.className='on';b.onclick=()=>{ws.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));buildWorld(WORLDS[k])};ws.appendChild(b)});
$('wf').onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{try{const j=JSON.parse(t);if(!j.buildings||!j.districts)throw new Error('not a PlayOps world.json');buildWorld(j)}catch(x){const r=$('err');r.textContent='Could not load world: '+x.message;r.style.display='block'}})};
addEventListener('keydown',e=>{if(e.key==='c')toggleInfo();else if(e.key==='p')tween(...CAM.plan);else if(e.key==='l')$('blab').click()});
