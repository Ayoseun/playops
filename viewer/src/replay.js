// ================= REPLAY (playback of execution traces) =================
let RX=null,RIX=null,RTRACES=[],fx=[];
const tokMat=new THREE.MeshBasicMaterial({color:0xfff0b0}),tok=new THREE.Mesh(new THREE.SphereGeometry(.9,16,16),tokMat),halo=new THREE.Mesh(new THREE.SphereGeometry(1.8,16,16),new THREE.MeshBasicMaterial({color:0xffd27a,transparent:true,opacity:.25,depthWrite:false}));
const pulseM=new THREE.Mesh(new THREE.SphereGeometry(.7,12,12),new THREE.MeshBasicMaterial({color:0xffffff}));
const P3=(p,y=.8)=>V(p[0],y,-p[1]);
const plen=p=>{let l=0;for(let i=1;i<p.length;i++)l+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);return l};
function along(p,u){const L=plen(p);if(L===0)return P3(p[0]);let d=u*L;for(let i=1;i<p.length;i++){const s=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);if(d<=s||i===p.length-1){const k=s?Math.min(d/s,1):1;return P3([p[i-1][0]+(p[i][0]-p[i-1][0])*k,p[i-1][1]+(p[i][1]-p[i-1][1])*k])}d-=s}return P3(p[p.length-1])}
const ease=u=>u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;
const door=id=>{const b=RIX.bld[id];return b?[b.door.x,b.door.z]:null};
function beacon(id,color){const m=meta[id];if(!m)return;const b=new THREE.Mesh(new THREE.CylinderGeometry(2.4,2.4,34,20,1,true),new THREE.MeshBasicMaterial({color,transparent:true,opacity:.55,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.DoubleSide}));b.position.set(m.x,17,m.z);scene.add(b);fx.push({m:b,life:1.1})}
function clearFx(){fx.forEach(f=>scene.remove(f.m));fx=[];pulseM.visible=false}
const rp=document.createElement('div');rp.id='rp';rp.className='g';
rp.innerHTML='<div class="r"><select id="rsel"></select><select id="rst"></select></div><div class="r seg"><button id="rrw">⏮</button><button id="rpv">◀</button><button id="rpl">▶</button><button id="rnx">▶|</button><select id="rsp"><option value=".5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select><button id="rfo" class="on">Follow</button><button id="rld">Load trace…</button><input id="rfi" type="file" accept=".json,application/json" style="display:none"></div><div id="rcap"></div><div id="rbal"></div>';
document.body.appendChild(rp);
const st=document.createElement('style');st.textContent='#rp{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(env(safe-area-inset-bottom,0px) + 58px);width:min(600px,calc(100vw - 20px));padding:8px 10px;z-index:6;display:none;font-size:12px}#rp .r{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-bottom:6px}#rp select{font:inherit;color:inherit;background:transparent;border:1px solid rgba(148,163,184,.35);border-radius:8px;padding:3px 6px;max-width:48%}#rp select option{color:#111}#rcap{font-weight:600;min-height:1.3em}#rbal{opacity:.7;margin-top:2px}';document.head.appendChild(st);
function setCap(t){$('rcap').textContent=t||''}
function bal(){if(!RX)return;const s=RX.trace.steps[RX.si];$('rbal').textContent=Object.entries(s.balances||{}).map(([k,v])=>k+' '+RC.eth('0x'+BigInt(v).toString(16))).join(' · ')+'   ·   '+s.status+' · '+s.gas_used+' gas'}
function ui(){if(!RX)return;$('rpl').textContent=RX.playing?'⏸':'▶';const a=RX.acts[Math.min(RX.i,RX.acts.length-1)];setCap(RX.i>=RX.acts.length?'done · '+RX.acts.length+' actions':(RX.i+1)+'/'+RX.acts.length+'  '+(a?a.caption:''));bal()}
function locOf(i){for(let k=i-1;k>=0;k--)if(RX.acts[k].at)return RX.acts[k].at;return RIX.home?RIX.home.graph_id:null}
function placeToken(){const id=locOf(RX.i),d=id&&door(id);if(d){tok.position.copy(P3(d));}else tok.position.set(0,.8,0);halo.position.copy(tok.position);tok.visible=halo.visible=true}
function begin(a){if(!a)return;a.t=0;const L=a.path?plen(a.path):0;a.dur=a.kind==='move'?Math.max(.35,L/32):a.kind==='pulse'?Math.max(.3,L/55)+.2:a.kind==='revert'?.9:.2;
 if(a.kind==='pulse'){pulseM.material.color.setHex(a.color);pulseM.visible=true}else pulseM.visible=false;setCap((RX.i+1)+'/'+RX.acts.length+'  '+a.caption)}
function finish(a){pulseM.visible=false;if(a.kind==='pulse')beacon(a.to,a.color);else if(a.kind==='revert'&&a.at)beacon(a.at,0xef4444);else if(a.kind==='move'&&a.sub==='call')beacon(a.to,0xffffff)}
function seek(i){if(!RX)return;clearFx();RX.i=Math.max(0,Math.min(i,RX.acts.length));placeToken();if(RX.acts[RX.i])begin(RX.acts[RX.i]);ui()}
function setStep(si){RX.si=si;RX.acts=RC.compile(RIX,RX.trace,si);RX.playing=false;seek(0)}
function loadTrace(trace){RX={trace,si:0,acts:[],i:0,playing:false,speed:1,follow:true};const calls=trace.steps.map((s,i)=>[s,i]).filter(([s])=>s.do==='call');
 $('rst').innerHTML=calls.map(([s,i])=>'<option value="'+i+'">'+s.id+' ('+s.status+')</option>').join('');if(!calls.length){RX=null;rp.style.display='none';return}
 if(tok.parent!==scene){scene.add(tok,halo,pulseM)}setStep(calls[0][1])}
function resetReplay(){RIX=RC.index(WD);RX=null;fx=[];tok.visible=halo.visible=pulseM.visible=false;
 RTRACES=(typeof TRACES!=='undefined'?TRACES:[]).filter(t=>t.graph===WD.source);$('rsel').innerHTML=RTRACES.map((t,i)=>'<option value="'+i+'">'+t.scenario+'</option>').join('');
 rp.style.display=RTRACES.length||true?'block':'none';$('rst').innerHTML='';setCap(RTRACES.length?'Pick a scenario, then press ▶':'Load a trace.json for this world');$('rbal').textContent='';
 if(RTRACES.length)loadTrace(RTRACES[0])}
function updReplay(dt){
 for(let i=fx.length-1;i>=0;i--){const f=fx[i];f.life-=dt;f.m.material.opacity=Math.max(0,f.life/1.1)*.55;if(f.life<=0){scene.remove(f.m);fx.splice(i,1)}}
 if(!RX||!RX.playing)return;const a=RX.acts[RX.i];if(!a){RX.playing=false;ui();return}
 a.t+=dt*RX.speed;const u=Math.min(a.t/a.dur,1);
 if(a.kind==='move'){tok.position.copy(along(a.path,ease(u)));halo.position.copy(tok.position)}
 else if(a.kind==='pulse'){pulseM.position.copy(along(a.path,u))}
 if(RX.follow){const d=tok.position.clone().sub(controls.target).multiplyScalar(.08);controls.target.add(d);camera.position.add(d)}
 if(u>=1){finish(a);RX.i++;if(RX.i<RX.acts.length)begin(RX.acts[RX.i]);else RX.playing=false;ui()}}
$('rpl').onclick=()=>{if(!RX)return;if(RX.i>=RX.acts.length)seek(0);RX.playing=!RX.playing;ui();lastAct=performance.now()};
$('rnx').onclick=()=>{if(!RX)return;const a=RX.acts[RX.i];if(a){finish(a);RX.i++;placeToken();if(RX.acts[RX.i])begin(RX.acts[RX.i]);ui()}};
$('rpv').onclick=()=>{if(RX)seek(RX.i-1)};$('rrw').onclick=()=>{if(RX){RX.playing=false;seek(0)}};
$('rsp').onchange=e=>{if(RX)RX.speed=+e.target.value};$('rfo').onclick=()=>{if(RX){RX.follow=!RX.follow;$('rfo').classList.toggle('on',RX.follow)}};
$('rst').onchange=e=>{if(RX)setStep(+e.target.value)};$('rsel').onchange=e=>loadTrace(RTRACES[+e.target.value]);
$('rld').onclick=()=>$('rfi').click();
$('rfi').onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{try{const j=JSON.parse(t);if(!j.steps||!j.schema_version)throw new Error('not a PlayOps execution trace');if(j.graph&&j.graph!==WD.source)throw new Error('trace is for "'+j.graph+'", the loaded world is "'+WD.source+'"');loadTrace(j)}catch(x){const r=$('err');r.textContent='Could not load trace: '+x.message;r.style.display='block'}})};
