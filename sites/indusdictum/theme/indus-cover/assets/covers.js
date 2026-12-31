// Draws a cover from an essay's title and subject. The same title always gives the same drawing.
{
let Y='#ffd700';
const seed=t=>{let h=7;for(const c of t)h=(h*31+c.charCodeAt(0))%2147483647;return h||7};
const rnd=s=>()=>(s=(s*16807)%2147483647)/2147483647;
const M={
// society, culture: flowers, no two alike
flowers(x,W,H,r,ink){const n=5,s=W/n;for(let j=0;j<7;j++)for(let i=0;i<n;i++){const R=s*(.3+r()*.14),p=5+(r()*8|0),w=.2+r()*.28,hot=i*7+j===this.hot%35;x.save();x.translate((i+.5)*s,(j+.5)*s);x.rotate(r()*6);x.strokeStyle=x.fillStyle=hot?Y:ink;
for(let k=0;k<p;k++){x.rotate(2*Math.PI/p);x.beginPath();x.ellipse(0,R*.62,R*w,R*.4,0,0,7);hot?x.fill():x.stroke()}x.beginPath();x.arc(0,0,R*.13,0,7);x.fill();x.restore()}},
// politics, law: ballot boxes, one of them marked
ballots(x,W,H,r,ink){const n=7,s=W/n;for(let j=0;j<10;j++)for(let i=0;i<n;i++){const hot=i+j*n===this.hot%42,a=s*.27,t=(r()-.5)*.3;x.save();x.translate((i+.5)*s,(j+.5)*s);x.rotate(t);x.strokeStyle=ink;x.strokeRect(-a,-a,2*a,2*a);x.strokeRect(-a+3,-a+3,2*a-6,2*a-6);
if(hot||r()>.62){x.strokeStyle=hot?Y:ink;x.lineWidth*=hot?3.4:1.5;const q=a*.62;x.beginPath();x.moveTo(-q,-q);x.quadraticCurveTo(r()*6,0,q,q);x.moveTo(q,-q);x.quadraticCurveTo(0,r()*6,-q,q);x.stroke()}x.restore()}},
// policy, government: a handloom weave
weave(x,W,H,r,ink){const n=9+(r()*4|0),s=W/n,g=s*.16;x.strokeStyle=ink;for(let j=0;j*s<H;j++)for(let i=0;i<n;i++){const v=(i+j+((j/3|0)&1))%2,X=i*s,Yy=j*s,hot=j===this.hot%9+2&&!v;x.strokeStyle=hot?Y:ink;x.lineWidth=hot?2.6:1.2;for(let k=0;k<4;k++){const o=g+k*(s-2*g)/3;x.beginPath();if(v){x.moveTo(X+o,Yy);x.lineTo(X+o,Yy+s)}else{x.moveTo(X,Yy+o);x.lineTo(X+s,Yy+o)}x.stroke()}}},
// science, environment, health: contour lines
contours(x,W,H,r,ink){const cx=W*(.25+r()*.5),cy=H*(.22+r()*.22),a=[...Array(5)].map(()=>[r()*6.3,.03+r()*.09]),N=26;for(let k=1;k<=N;k++){const R=k*W*.047,hot=k===4+this.hot%7;x.strokeStyle=hot?Y:ink;x.lineWidth=hot?3:k%5?1:1.8;x.beginPath();for(let t=0;t<=120;t++){const q=t/120*2*Math.PI;let m=1;a.forEach(([p,z],i)=>m+=z*Math.sin(q*(i+2)+p+k*.07));const X=cx+Math.cos(q)*R*m,V=cy+Math.sin(q)*R*m*1.12;t?x.lineTo(X,V):x.moveTo(X,V)}x.closePath();x.stroke()}},
// economy, business, tech: ruled columns that rise and fall
ledger(x,W,H,r,ink){const n=16,s=W/n;let v=.35+r()*.2;for(let i=0;i<n;i++){v=Math.max(.14,Math.min(.72,v+(r()-.46)*.2));const top=H*(1-v)*.86,hot=i===3+this.hot%11;x.strokeStyle=hot?Y:ink;for(let y=top;y<H;y+=6.5){x.lineWidth=hot?3:1.1;x.beginPath();x.moveTo(i*s+3,y);x.lineTo((i+1)*s-3,y);x.stroke()}}}};
const kind={Politics:'ballots',Law:'ballots',Policy:'weave',Government:'weave',Economy:'ledger',Business:'ledger',Tech:'ledger',Startups:'ledger',Science:'contours',Environment:'contours',Health:'contours',Society:'flowers',Culture:'flowers'};
const draw=(c,title,subject,ground='#000',line='#d0d0d0',mark='#ffd700')=>{Y=mark;const W=360,H=480,x=c.getContext('2d'),s=seed(title);c.width=W*2;c.height=H*2;x.setTransform(2,0,0,2,0,0);x.fillStyle=ground;x.fillRect(0,0,W,H);x.lineWidth=1.2;x.lineCap='round';const r=rnd(s);for(let i=0;i<5;i++)r();M.hot=s;M[kind[subject]||'flowers'](x,W,H,r,line)};
window.IDCover={draw,kind};
document.querySelectorAll('canvas[data-title]').forEach(c=>draw(c,c.dataset.title,c.dataset.subject,c.dataset.ground,c.dataset.line,c.dataset.mark));
}
