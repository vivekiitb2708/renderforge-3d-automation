'use strict';
const get=id=>document.getElementById(id);
const fields=['photo','proof'];
const sources={}, notes=[];
let pending=null, busy=false;
function clearReview(){
  pending=null;
  notes.length=0;
  get('note').value='';
  get('decision').value='Pending';
}
function marker(point,label){
  const pin=document.createElement('span');
  pin.className='pin';
  pin.textContent=label;
  pin.style.left=point.x*100+'%';
  pin.style.top=point.y*100+'%';
  get('pins').append(pin);
}
function update(){
  const real=fields.every(id=>sources[id]?.local);
  get('info').textContent=real?'Local comparison · Both images selected on this device.':
    'Demo · At least one image is a sample. Choose both files to record a decision.';
  get('pins').replaceChildren();
  get('list').replaceChildren();
  notes.forEach(({area,text,point},i)=>{
    if(point)marker(point,i+1);
    const li=document.createElement('li'), remove=document.createElement('button');
    li.textContent=area+(point?'':' (general)')+' — '+text;
    remove.textContent='Remove';
    remove.setAttribute('aria-label','Remove note '+(i+1));
    remove.onclick=()=>{notes.splice(i,1);get('decision').value='Pending';update()};
    li.append(remove);
    get('list').append(li);
  });
  if(pending)marker(pending,'+');
  get('pending').textContent=pending?'Pin placed · add a note':'General note';
  get('clear').disabled=!pending;
  get('decision').disabled=!real||busy;
  get('decision').options[1].disabled=!notes.length;
  get('decision').options[2].disabled=!!notes.length;
  const sku=get('sku').value.trim();
  const revision=get('revision').valueAsNumber;
  let message='';
  if(busy)message='Loading images…';
  else if(!fields.every(id=>sources[id]))message='Choose both images to start.';
  else if(pending||get('note').value.trim())message='Add your unfinished note or clear it before exporting.';
  else if(real&&!sku)message='Enter a product ID to save this review.';
  else if(!get('revision').checkValidity())message='Use a revision number from 1 to 999.';
  else if(real&&get('decision').value==='Pending')message=notes.length?'Select Request changes to send the notes back for revision.':'Add a correction or select Accept proof.';
  get('save').disabled=get('print').disabled=!!message;
  get('status').textContent=message;
  get('summary').textContent=(sku||'Sample')+' · Revision '+(revision||'—')+' · '+(real?get('decision').value:'Demo only')+' · '+notes.length+' notes';
}
async function display(id,file){
  if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>12*1024*1024))throw Error();
  const url=file?URL.createObjectURL(file):'rings/halo'+(id==='photo'?0:1)+'.webp';
  try{
    const next=new Image();
    next.src=url;
    await next.decode();
    const width=next.naturalWidth, height=next.naturalHeight;
    if(!width||!height||width*height>32000000)throw Error();
    const old=sources[id];
    get(id).src=url;
    get(id).parentElement.style.setProperty('--ratio',width/height);
    sources[id]={url,width,height,local:!!file};
    if(old?.local)URL.revokeObjectURL(old.url);
    get(id+'Meta').textContent=(file?'Local':'Sample')+' · '+width+' × '+height;
    clearReview();
  }catch(error){
    if(file)URL.revokeObjectURL(url);
    throw error;
  }
}
function lock(value){
  busy=value;
  for(const id of fields)get(id+'File').disabled=value;
  get('reset').disabled=get('add').disabled=value;
  update();
}
async function loadPair(entries){
  lock(true);
  let failed=false;
  for(const [id,file] of entries){
    try{await display(id,file)}catch{failed=true}
  }
  lock(false);
  if(failed)get('status').textContent='Image rejected. Choose a valid JPEG, PNG or WebP up to 12 MiB and 32 megapixels. Check the displayed pair.';
}
for(const id of fields){
  get(id+'File').onchange=e=>{
    const file=e.target.files[0];
    e.target.value='';
    if(file)loadPair([[id,file]]);
  };
}
get('proof').onclick=e=>{
  if(busy||!sources.proof)return;
  const box=e.target.getBoundingClientRect();
  pending={x:(e.clientX-box.left)/box.width,y:(e.clientY-box.top)/box.height};
  update();
  get('note').focus({preventScroll:true});
};
get('clear').onclick=()=>{pending=null;update()};
get('entry').onsubmit=e=>{
  e.preventDefault();
  const text=get('note').value.trim();
  if(!text||busy)return;
  notes.push({area:get('area').value,text,point:pending});
  get('note').value='';
  pending=null;
  get('decision').value='Pending';
  update();
};
for(const id of ['sku','revision','decision','note']){
  get(id).oninput=()=>{
    if(id==='sku'||id==='revision')get('decision').value='Pending';
    update();
  };
}
get('save').onclick=()=>{
  update();
  if(get('save').disabled)return;
  const demo=!fields.every(id=>sources[id].local);
  const report={schema:'renderforge-proof-v1',demo,product:get('sku').value.trim(),revision:get('revision').valueAsNumber,
    decision:demo?'Demo only':get('decision').value,created:new Date().toISOString(),
    images:Object.fromEntries(fields.map(id=>{
      const {width,height,local}=sources[id];
      return [id,{width,height,local}];
    })),coordinates:'render, normalized from top left',notes};
  const link=document.createElement('a');
  link.download='renderforge-'+(demo?'demo':'review')+'-r'+report.revision+'.json';
  link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1500);
};
get('print').onclick=()=>window.print();
get('reset').onclick=()=>{
  clearReview();
  get('sku').value='';
  get('revision').value='1';
  loadPair(fields.map(id=>[id,null]));
};
get('reset').click();
