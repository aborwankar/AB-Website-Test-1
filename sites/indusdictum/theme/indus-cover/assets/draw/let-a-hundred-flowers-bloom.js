// One hundred flowers, the special cover of "Let A Hundred Flowers Bloom".
{
const c=document.querySelector('canvas.flw'),x=c.getContext('2d'),still=matchMedia('(prefers-reduced-motion: reduce)');
// colours come from the page: few, most, line, ground, and the colour under the pointer
const V=(getComputedStyle(c).getPropertyValue('--fl').trim()||'#f3b95c #ffffff #f6cdd2 #7a1530 #ffffff').split(' '),one=V[5]==='one';
const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)),hot=rgb(V[4]),mix=(h,k)=>k<.02?h:`rgb(${rgb(h).map((v,i)=>Math.round(v+(hot[i]-v)*k))})`;
const rnd=s=>()=>(s=(s*16807)%2147483647)/2147483647;
const ease=t=>1-Math.pow(1-t,3),cl=t=>Math.max(0,Math.min(1,t));
const N=10,F=[...Array(100)].map((_,i)=>{const r=rnd(i*7919+31),cx=i%N,cy=i/N|0;for(let k=0;k<4;k++)r();
 return{cx,cy,n:[5,6,7,8,8,10,12][r()*7|0],w:.2+r()*.34,pt:r()>.5,fill:r()>.74,gold:one?(r(),i===56):r()>.9,lean:(r()-.5)*.5,turn:r()*6,s:.86+r()*.24,at:Math.hypot(cx-4.5,cy-9)*.13+r()*.9,h:0}});
let W,H,D,t0=performance.now(),mx=-1e4,my=-1e4,run=0;
function petal(R,w,pt){x.beginPath();x.moveTo(0,R*.2);const a=R*w;if(pt){x.bezierCurveTo(a*1.5,R*.45,a*.9,R*.8,0,R);x.bezierCurveTo(-a*.9,R*.8,-a*1.5,R*.45,0,R*.2)}else{x.bezierCurveTo(a*1.4,R*.5,a*1.7,R*1.02,0,R);x.bezierCurveTo(-a*1.7,R*1.02,-a*1.4,R*.5,0,R*.2)}}
function flower(f,t){const cw=W/N,ch=H/N,s=Math.min(cw,ch)*f.s*(1+.32*f.h),px=(f.cx+.5)*cw,py=(f.cy+.5)*ch;
 const st=cl(t*2.4),k=ease(cl((t-.3)/.7));if(!st)return;
 const ink=mix(f.gold?V[0]:f.fill?V[1]:V[2],one?Math.min(1,f.h*1.3):0);x.save();x.translate(px,py);x.rotate(f.lean*.3);x.strokeStyle=ink;x.lineWidth=Math.max(.9,s*.021);x.lineCap='round';
 const hx=f.lean*s*.16,hy=-s*.13,by=s*.47;
 x.beginPath();x.moveTo(0,by);x.quadraticCurveTo(0,by+(hy-by)*st*.5,hx*st,by+(hy-by)*st);x.stroke();
 const lf=ease(cl((t-.2)/.4));if(lf)for(const d of[-1,1]){x.beginPath();const y=s*(d>0?.3:.36);x.moveTo(0,y);x.quadraticCurveTo(d*s*.2*lf,y-s*.02,d*s*.22*lf,y-s*.16*lf);x.quadraticCurveTo(d*s*.05*lf,y-s*.13*lf,0,y);x.stroke()}
 if(k){x.translate(hx,hy);x.rotate(f.turn+(1-k)*1.2+f.h*.35);const R=s*.31*k;
 for(let i=0;i<f.n;i++){x.save();x.rotate(i*2*Math.PI/f.n);petal(R,f.w*5/f.n+.04,f.pt);if(f.fill){x.fillStyle=ink;x.fill();x.strokeStyle=V[3];x.stroke()}else x.stroke();x.scale(.6,.74);x.translate(0,R*.1);petal(R,f.w*5/f.n+.04,f.pt);x.stroke();x.restore()}
 x.beginPath();x.arc(0,0,R*.19,0,7);x.fillStyle=V[3];x.fill();x.strokeStyle=ink;x.stroke();x.beginPath();x.arc(0,0,R*.07,0,7);x.fillStyle=ink;x.fill()}
 x.restore()}
function draw(now){const T=still.matches?99:(now-t0)/1000;x.setTransform(D,0,0,D,0,0);x.clearRect(0,0,W,H);let busy=T<5;
 for(const f of F){const cw=W/N,ch=H/N,d=Math.hypot((f.cx+.5)*cw-mx,(f.cy+.5)*ch-my)/Math.max(cw,ch),g=still.matches?0:cl(1-d/2.1);f.h+=(g-f.h)*.13;if(Math.abs(g-f.h)>.004)busy=true;flower(f,cl((T-f.at)/1.5))}
 run=busy?requestAnimationFrame(draw):0}
const kick=()=>{if(!run)run=requestAnimationFrame(draw)};
function size(){const r=c.getBoundingClientRect();W=c.clientWidth;H=c.clientHeight;D=Math.min(2,devicePixelRatio||1);c.width=W*D;c.height=H*D;kick()}
const ro=new ResizeObserver(size);ro.observe(c);
const move=e=>{const r=c.getBoundingClientRect();mx=(e.clientX-r.left)*W/r.width;my=(e.clientY-r.top)*H/r.height;kick()};
const cv=c.closest('.cover');cv.addEventListener('pointermove',move);cv.addEventListener('pointerdown',move);cv.addEventListener('pointerleave',()=>{mx=my=-1e4;kick()});
}
