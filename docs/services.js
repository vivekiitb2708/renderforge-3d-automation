'use strict';
const byId = id => document.getElementById(id);
const packages = [
  {name:'Proof pair', rate:29, stills:2, width:512, video:false},
  {name:'Catalogue', rate:79, stills:12, width:640, video:false},
  {name:'Product spin', rate:149, stills:96, width:1080, video:true}
];
const money = value => '$'+value.toLocaleString('en-US');
const count = (n, noun) => n+' '+noun+(n===1?'':'s');
const description = (item,n) =>
  count(item.stills*n,'PNG')+' at '+item.width+' × '+item.width+' px'+
  (item.video?' and '+count(n,'four-second MP4')+' at 24 fps':'');
let frame = 0;
function rotate(delta){
  frame = (frame+delta+12)%12;
  const angle = (330+frame*30)%360;
  byId('heroImage').src='frames/'+frame+'.webp';
  byId('heroImage').alt='RF 01 camera at '+angle+' degrees';
  byId('angle').textContent=angle+'°';
}
byId('prev').onclick=()=>rotate(-1);
byId('next').onclick=()=>rotate(1);
const service=byId('service');
packages.forEach((item,i)=>{
  service.add(new Option(item.name+' · '+money(item.rate),i));
  const card=document.createElement('article');
  card.className='plan';
  card.innerHTML='<h3>'+item.name+'</h3><strong>'+money(item.rate)+'</strong><p>'+
    description(item,1)+'</p><button>Estimate '+item.name+' ↘</button>';
  card.querySelector('button').onclick=()=>{
    service.value=String(i);
    refresh();
    location.hash='estimate';
    service.focus({preventScroll:true});
  };
  byId('plans').append(card);
});
service.value='1';
const email=byId('contact').textContent;
const draft=byId('draft');
const form=byId('inputs');
const save=byId('download');
let brief='';
function refresh(){
  const p=byId('products').valueAsNumber;
  const f=byId('finishes').valueAsNumber;
  const valid=form.checkValidity() && Number.isInteger(p) && Number.isInteger(f);
  save.disabled=!valid;
  draft.setAttribute('aria-disabled',String(!valid));
  if(!valid){
    brief='';
    draft.removeAttribute('href');
    byId('total').textContent='Check quantities';
    byId('math').textContent='Enter 1–100 products and 1–20 finishes per product, in whole numbers.';
    byId('scope').textContent='';
    return;
  }
  const asset=byId('asset');
  const ready=asset.value==='ready';
  const item=packages[service.value];
  const n=p*f;
  const total=ready?money(n*item.rate):'Custom quote';
  const math=ready?count(p,'product')+' × '+f+' '+(f===1?'finish':'finishes')+' × '+money(item.rate):
    'Model readiness and preparation costs need review before pricing.';
  const scope=description(item,n);
  byId('total').textContent=total;
  byId('math').textContent=math;
  byId('scope').textContent=scope;
  brief=['RenderForge / '+item.name+' enquiry',asset.selectedOptions[0].textContent,
    'Products — '+p,'Finishes per product — '+f,scope,
    ready?'Illustrative estimate — '+total+' USD ('+math+')':total+' requested',
    '',byId('notes').value.trim().replace(/[\r\n]+/g,' '),'',
    'Please confirm model requirements, final price, revisions and delivery date.'].join('\r\n');
  draft.href='mailto:'+email+'?subject='+encodeURIComponent('RenderForge / '+item.name+' enquiry')+
    '&body='+encodeURIComponent(brief.toWellFormed ? brief.toWellFormed() : brief);
}
form.addEventListener('input',refresh);
form.addEventListener('change',refresh);
form.addEventListener('submit',e=>e.preventDefault());
window.addEventListener('pageshow',refresh);
save.onclick=()=>{
  refresh();
  if(!brief)return;
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([brief],{type:'text/plain;charset=utf-8'}));
  a.download='renderforge-enquiry.txt';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
refresh();
