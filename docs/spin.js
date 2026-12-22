'use strict';
const el=id=>document.getElementById(id);
const atlas=new Image(), ring=el('ring'), slider=el('angle'), choices=[];
let frame=0, timer=null, drag=null;
const degrees=i=>((330+i*7.5)%360)+'°';
function draw(ctx,i,x=0,y=0,size=384){
  ctx.drawImage(atlas,i%8*384,Math.floor(i/8)*384,384,384,x,y,size,size);
}
function show(i){
  frame=((i%48)+48)%48;
  draw(ring.getContext('2d'),frame);
  slider.value=frame;
  slider.setAttribute('aria-valuetext',degrees(frame));
  el('degrees').textContent=degrees(frame);
  el('pick').disabled=choices.length===4||choices.includes(frame);
  el('pick').textContent=choices.includes(frame)?'Selected':choices.length===4?'Tray full':'+ Pick angle';
}
function stop(){
  clearInterval(timer);
  timer=null;
  el('play').textContent='Play spin';
}
function tray(){
  el('picks').replaceChildren();
  for(let i=0;i<4;i++){
    const f=choices[i];
    if(f===undefined){
      const empty=document.createElement('div');
      empty.textContent='0'+(i+1);
      el('picks').append(empty);
      continue;
    }
    const button=document.createElement('button'), thumb=document.createElement('canvas'), caption=document.createElement('span');
    thumb.width=thumb.height=192;
    draw(thumb.getContext('2d'),f,0,0,192);
    caption.textContent=degrees(f)+' ×';
    button.setAttribute('aria-label','Remove '+degrees(f));
    button.append(thumb,caption);
    button.onclick=()=>{stop();choices.splice(i,1);show(f);tray();el('pick').focus()};
    el('picks').append(button);
  }
  el('sheet').disabled=!choices.length;
  el('count').textContent=choices.length+' / 4';
}
el('play').onclick=()=>{
  if(timer)return stop();
  timer=setInterval(()=>show(frame+1),1000/12);
  el('play').textContent='Pause';
};
document.addEventListener('visibilitychange',stop);
slider.oninput=()=>{stop();show(+slider.value)};
ring.onpointerdown=e=>{
  if(slider.disabled||!e.isPrimary)return;
  stop();
  ring.setPointerCapture(e.pointerId);
  drag={x:e.clientX,start:frame,id:e.pointerId};
};
ring.onpointermove=e=>{
  if(drag?.id===e.pointerId)show(drag.start+Math.round((e.clientX-drag.x)*48/ring.clientWidth));
};
ring.onlostpointercapture=()=>{drag=null};
el('pick').onclick=()=>{stop();choices.push(frame);show(frame);tray()};
el('sheet').onclick=()=>{
  stop();
  const canvas=document.createElement('canvas');
  canvas.width=840;
  canvas.height=140+Math.ceil(choices.length/2)*436;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#f7f5ef';
  ctx.fillRect(0,0,840,canvas.height);
  ctx.fillStyle='#174837';
  ctx.font='38px Georgia';
  ctx.fillText('RenderForge  /  Halo',24,52);
  ctx.font='18px Arial';
  ctx.fillText('PLATINUM   /   FOREST   /   MIDNIGHT',24,88);
  ctx.fillText('PREVIEW ONLY',664,88);
  choices.forEach((f,i)=>{
    const x=24+408*(i%2), y=116+436*Math.floor(i/2);
    draw(ctx,f,x,y);
    ctx.fillText('0'+(i+1)+'   /   '+degrees(f)+'   /   view_'+String(f).padStart(3,'0')+'.png',x,y+414);
  });
  const file=document.createElement('a');
  file.download='halo-proof.png';
  file.href=canvas.toDataURL('image/png');
  file.click();
};
tray();
atlas.onerror=()=>{el('status').textContent='Preview unavailable. Download the spin or open the ring gallery.'};
atlas.onload=()=>{
  if(atlas.width!==3072||atlas.height!==2304)return atlas.onerror();
  slider.disabled=el('play').disabled=false;
  show(0);
  el('status').textContent='48 views · 7.5° per step';
};
atlas.src=window.HALO||'';
