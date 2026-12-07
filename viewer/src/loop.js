// ================= loop =================
const clock=new THREE.Clock(),pdm=new THREE.Object3D(),tA=V(0,0,0),tB=V(0,0,0);
function loop(){requestAnimationFrame(loop);if(!tw&&!(RX&&RX.playing)&&fx.length===0&&performance.now()-lastAct>8000&&performance.now()-lastMove>8000){clock.getDelta();return}const rd=clock.getDelta(),dt=Math.min(rd,.05),el=clock.elapsedTime;frame++;
 if(frame%10===0){const far=camera.position.distanceTo(controls.target)>140;small.forEach(m=>m.visible=!far)}shaftM.opacity=.3*clamp(1-(camera.position.distanceTo(controls.target)-100)/160,0,1);
 if(frame%30===0&&fps.style.display!=='none'){const a=ft.reduce((x,y)=>x+y,0)/Math.max(ft.length,1);fps.textContent=Math.round(1000/a)+' fps · '+renderer.info.render.calls+' calls · '+(renderer.info.render.triangles/1000|0)+'k tris · '+QN[tier]}
 renderer.info.reset();if(rd<.2){ft.push(rd*1000);if(ft.length>60)ft.shift()}acc+=Math.min(rd,.2);if(acc>2){acc=0;evalQ()}
 const nm=performance.now()-lastMove<400;if(nm!==moving){moving=nm;applyScale()}if(frame%2===0)renderer.shadowMap.needsUpdate=true;
 scene.fog.density=fogBase*(1-clamp((camera.position.y-40)/200,0,.8));
 if(tw){tw.t=Math.min(tw.t+dt*1.1,1);const e=1-Math.pow(1-tw.t,3);camera.position.lerpVectors(tw.sp,tw.ep,e);controls.target.lerpVectors(tw.st,tw.et,e);if(tw.t>=1)tw=null}
 updReplay(dt);
 cars.forEach((c,i)=>{c.g.visible=i<carN&&lens==='all';if(!c.g.visible)return;c.v+=(c.max-c.v)*Math.min(dt*2.5,1);c.x+=c.v*dt*c.d;if(c.x>c.a.x+c.a.w)c.x=c.a.x;if(c.x<c.a.x)c.x=c.a.x+c.a.w;c.g.position.set(c.x,.05,c.z);c.g.rotation.y=c.d>0?0:Math.PI});
 if(pedS){const{pB,pH,pL,list,NP}=pedS;for(let i=0;i<NP;i++){const q=list[i],p=q.p,L=p.x1-p.x0;q.t+=dt*q.v*q.d/L;if(q.t>1){q.t=1;q.d=-1}else if(q.t<0){q.t=0;q.d=1}
  const x=p.x0+q.t*L,ang=q.d>0?Math.PI/2:-Math.PI/2;pdm.rotation.set(0,ang,0);pdm.scale.setScalar(q.s);pdm.position.set(x,.95*q.s+.05,p.z);pdm.updateMatrix();pB.setMatrixAt(i,pdm.matrix);
  pdm.position.y=1.5*q.s+.05;pdm.updateMatrix();pH.setMatrixAt(i,pdm.matrix);pdm.position.y=.35*q.s+.05;pdm.updateMatrix();pL.setMatrixAt(i,pdm.matrix)}
  pB.instanceMatrix.needsUpdate=pH.instanceMatrix.needsUpdate=pL.instanceMatrix.needsUpdate=true;pB.count=pH.count=pL.count=Math.min(popN,NP)}
 Object.values(layers).forEach(L=>L.u.t.value=el);overlay.forEach(o=>o.u.t.value=el);
 clouds.forEach((s,i)=>{s.position.x+=dt*(2+i%3);if(s.position.x>340)s.position.x=-340;s.material.opacity=(isNight?.5:.9)*clamp((s.position.y-camera.position.y)/30+.15,.12,1)});
 if(bokeh)bokeh.uniforms.focus.value=camera.position.distanceTo(controls.target);
 grade.uniforms.time.value=el%10;controls.update();updCallout();comp.render()}
buildWorld(WORLDS[Object.keys(WORLDS)[0]]);applyTier(MOB?2:0);setSky();loop();
}catch(e){const t=document.getElementById('err');t.textContent='WebGL error: '+(e?.message||e);t.style.display='block';console.error(e)}
</script>
</body>
</html>
