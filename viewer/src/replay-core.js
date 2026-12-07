// ================= REPLAY CORE (pure: no DOM, no THREE) =================
// Turns an execution trace step into a list of actions over the world's street network.
const RC=(()=>{
 const short=id=>id?id.replace(/^(fn|var|mod|event|ext|contract):/,'').replace(/\(.*\)/,'()'):'';
 const lbl=id=>!id?'':id.startsWith('mod:')?'modifier '+short(id).split('.').pop():short(id);
 const eth=h=>{const v=Number(BigInt(h))/1e18;return (v>=1e-4?+v.toFixed(4):v)+' ETH'};
 const num=h=>{const v=BigInt(h);return v>=10n**15n?(Number(v)/1e18).toFixed(2)+'e18':v.toString()};
 function index(W){const bld={},dist={},street={};
  W.districts.forEach(d=>{dist[d.id]=d;d.streets.forEach(s=>street[s.id]=s)});W.buildings.forEach(b=>bld[b.graph_id]=b);
  return{W,bld,dist,street,trunkCx:W.trunk.x+W.trunk.w/2,home:W.buildings.find(b=>b.archetype==='outpost')||null,
   ext:W.links.reduce((m,l)=>{if(l.kind==='external_call'){const t=l.to.slice(4);if(bld[t]&&bld[t].archetype==='outpost'&&!m[l.from.slice(4)])m[l.from.slice(4)]=bld[t]}return m},{})}}
 function simplify(p){const d=[];p.forEach(q=>{q=[+q[0].toFixed(3),+q[1].toFixed(3)];if(!d.length||d[d.length-1][0]!==q[0]||d[d.length-1][1]!==q[1])d.push(q)});
  if(d.length<3)return d;const o=[d[0]];for(let i=1;i<d.length-1;i++){const a=o[o.length-1],b=d[i],c=d[i+1];if((a[0]===b[0]&&b[0]===c[0])||(a[1]===b[1]&&b[1]===c[1]))continue;o.push(b)}o.push(d[d.length-1]);return o}
 // Mirrors world-engine routing: door -> street -> spine -> gate -> avenue -> trunk
 function route(ix,a,b){const da=ix.dist[a.district],db=ix.dist[b.district],sa=ix.street[a.door.street].cz,sb=ix.street[b.door.street].cz,ad=[a.door.x,a.door.z],bd=[b.door.x,b.door.z];
  const gp=g=>Array.isArray(g)?g:[g.x,g.z],sp=d=>d.spine.x+d.spine.w/2,av=d=>{const r=ix.W.avenues[d.row];return r.z+r.d/2};
  if(da.id===db.id){if(a.door.street===b.door.street)return simplify([ad,[ad[0],sa],[bd[0],sa],bd]);const s=sp(da);return simplify([ad,[ad[0],sa],[s,sa],[s,sb],[bd[0],sb],bd])}
  const p=[ad,[ad[0],sa],[sp(da),sa],gp(da.gate),[sp(da),av(da)]];if(da.row!==db.row)p.push([ix.trunkCx,av(da)],[ix.trunkCx,av(db)]);
  p.push([sp(db),av(db)],gp(db.gate),[sp(db),sb],[bd[0],sb],bd);return simplify(p)}
 function compile(ix,trace,si){const st=trace.steps[si],acts=[],names={};
  Object.entries(trace.actors||{}).forEach(([n,a])=>names[a.toLowerCase()]=n);Object.entries(trace.instances||{}).forEach(([n,i])=>names[i.address.toLowerCase()]=n);
  const keyName=k=>{if(typeof k!=='string')return '['+k.index+']';const a='0x'+k.slice(-40).toLowerCase();return names[a]||(BigInt(k)<2n**64n?BigInt(k).toString():a.slice(0,8)+'…')};
  let cur=ix.home,lastDepth=1;const locs={1:cur};
  const at=()=>cur?cur.graph_id:null;
  const move=(to,kind,cap,e)=>{const p=cur?route(ix,cur,to):[[to.door.x,to.door.z]];acts.push({kind:'move',sub:kind,path:p,from:at(),to:to.graph_id,caption:cap,n:e&&e.n,at:to.graph_id});cur=to};
  const pulse=(to,color,cap,e)=>{if(!cur||!to)return;acts.push({kind:'pulse',path:route(ix,cur,to),from:at(),to:to.graph_id,color,caption:cap,n:e.n,at:at()})};
  for(const e of st.events){
   if(e.depth<lastDepth){const back=locs[e.depth];if(back&&back!==cur)move(back,'return','return to '+lbl(back.graph_id),e)}
   lastDepth=e.depth;
   if(e.kind==='step'){const tb=ix.bld[e.fn]||(e.fn===null&&e.depth>1?ix.home:null);
    if(tb&&tb!==cur)move(tb,'enter',(e.fn?lbl(e.fn):'actor code'),e);else acts.push({kind:'tick',caption:(e.fn?lbl(e.fn):'actor code')+(e.line?' · line '+e.line:''),n:e.n,at:at()});
    if(tb)locs[e.depth]=tb}
   else if(e.kind==='sload'||e.kind==='sstore'){const vb=ix.bld[e.var];if(!vb)continue;const w=e.kind==='sstore',ks=(e.keys||[]).map(keyName).join('][');
    pulse(vb,w?0xf59e0b:0x22d3ee,(w?'writes ':'reads ')+short(e.var).split('.').pop()+(ks?'['+ks+']':'')+(w&&e.value?' = '+num(e.value):''),e)}
   else if(e.kind==='log'){const eb=ix.bld[e.event];if(eb)pulse(eb,0xc084fc,'emits '+short(e.event).split('.').pop(),e)}
   else if(e.kind==='call'){const tb=ix.bld[e.to_fn]||(e.fn&&ix.ext[e.fn])||null,val=BigInt(e.value||'0x0')>0n?' · '+eth(e.value):'';
    const cap='calls '+(e.to_fn?lbl(e.to_fn):e.to)+val+(e.success===false?' · fails':'');
    if(tb&&tb!==cur){move(tb,'call',cap,e);locs[e.depth+1]=tb}else acts.push({kind:'tick',caption:cap,n:e.n,at:at()})}
   else if(e.kind==='revert'){acts.push({kind:'revert',caption:'revert: '+(e.reason||'no reason'),n:e.n,at:at()})}
  }
  if(ix.home&&cur&&cur!==ix.home)move(ix.home,'return','done',{n:null});
  return acts}
 return{index,route,compile,short,lbl,eth}})();
if(typeof module!=='undefined')module.exports=RC;
