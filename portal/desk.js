'use strict';
const $=id=>document.getElementById(id);
const message=text=>{$('message').textContent=text};
let session=0;
function hideKeys(){
  $('privateBox').hidden=true;
  $('private').value='';
  $('issue').hidden=true;
}
function showKey(text){
  $('private').value=text;
  $('privateBox').hidden=false;
  $('private').select();
}
function clearAdmin(){
  hideKeys();
  $('operator').value='';
  $('queue').replaceChildren();
  $('summary').textContent='';
}
function tab(name){
  session++;
  clearAdmin();
  $('detail').replaceChildren();
  $('receipt').hidden=true;
  $('key').value='';
  message('');
  for(const button of document.querySelectorAll('[data-tab]')){
    const active=button.dataset.tab===name;
    button.setAttribute('aria-pressed',String(active));
    $(button.dataset.tab).hidden=!active;
  }
}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
tab('new');
function bind(node,action,submit=false){
  node.addEventListener(submit?'submit':'click',async event=>{
    event.preventDefault();
    const button=submit?event.submitter:node;
    if(button)button.disabled=true;
    message('');
    try{await action()}
    catch(e){message(e.message)}
    finally{if(button)button.disabled=false}
  });
}
function add(parent,tag,text){
  const node=document.createElement(tag);
  node.textContent=text;
  parent.append(node);
  return node;
}
function button(parent,text,fn){
  const b=add(parent,'button',text);
  b.type='button';
  bind(b,fn);
}
function download(file,name){
  const link=document.createElement('a');
  link.href=URL.createObjectURL(file);
  link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1500);
}
async function api(path,key='',method='GET',body=null){
  const headers={'X-RenderForge':'desk'};
  if(key)headers.Authorization='Bearer '+key;
  if(body && !(body instanceof FormData)){
    headers['Content-Type']='application/json';
    body=JSON.stringify(body);
  }
  const response=await fetch('/api/'+path,{method,headers,body});
  if(!response.ok){
    const error=await response.json().catch(()=>({}));
    throw Error(typeof error.detail==='string'?error.detail:'Check the form and file size. Request failed ('+response.status+').');
  }
  return (path.endsWith('/invoice')||path.endsWith('/model')||path.endsWith('/result'))?response.blob():response.json();
}
function price(cents){return '$'+(cents/100).toFixed(2)+' USD'}
function card(row){
  const article=document.createElement('article');
  add(article,'small',row.id+' · REV '+row.revision);
  add(article,'h3',row.status);
  add(article,'p',row.package+' · '+row.products+' product(s) × '+row.finishes+' finish(es)');
  if(row.cents){
    add(article,'strong',price(row.cents));
    add(article,'p',row.terms);
  }
  if(row.billing){
    const state=row.billing.paid?'verified':row.billing.started?'pending':'awaiting checkout';
    add(article,'p',row.billing.provider.toUpperCase()+' · Test payment '+state);
  }
  return article;
}
async function track(){
  const active=session, id=$('oid').value, key=$('key').value;
  $('detail').replaceChildren();
  $('receipt').hidden=true;
  const row=await api('orders/'+id,key);
  if(active!==session||id!==$('oid').value||key!==$('key').value)return;
  const article=card(row);
  if(row.status==='Quoted'){
    for(const status of ['Approved','Changes requested']){
      button(article,status==='Approved'?'Approve quote':'Request changes',async()=>{
        if(status==='Approved'&&!confirm('Approve '+price(row.cents)+' and the displayed terms?'))return;
        await api('orders/'+id,key,'PATCH',{status,revision:row.revision});
        await track();
      });
    }
    add(article,'p','To explain a change, contact the operator separately with your order ID.');
  }
  if(row.billing?.paid){
    button(article,'Download test invoice',async()=>{
      download(await api('orders/'+id+'/invoice',key),'test-invoice-'+id+'.txt');
    });
  }else if(row.status==='Approved' && row.billing){
    const demo=row.billing.provider==='demo';
    add(article,'p',demo?'Local simulation. No money moves.':'Test credentials only. Open sandbox checkout in a new tab, then return here to verify.');
    if(!row.billing.started || !demo){
      button(article,demo?'Start demo checkout':'Get sandbox link',async()=>{
        const data=await api('orders/'+id+'/checkout',key,'POST',{});
        if(demo){await track();return}
        const link=add(article,'a','Open '+row.billing.provider+' sandbox ↗');
        link.href=data.url;
        link.target='_blank';
        link.rel='noopener noreferrer';
        if(!row.billing.started){
          add(article,'p','After checkout choose Check status, then Verify sandbox payment.');
        }
      });
    }
    if(row.billing.started){
      button(article,demo?'Simulate payment':'Verify sandbox payment',async()=>{
        await api('orders/'+id+'/verify',key,'POST',{});
        await track();
      });
    }
  }
  if(row.download)button(article,'Download delivery ZIP',async()=>{
    download(await api('orders/'+id+'/result',key),id+'.zip');
  });
  add(article,'h3','History');
  for(const item of row.history){
    add(article,'p',item.updated+' · '+item.status+(item.status==='Quoted'?' · '+price(item.cents)+'\n'+item.terms:''));
  }
  $('detail').append(article);
  $('receipt').hidden=false;
}
bind($('request'),async()=>{
  const data=new FormData($('request'));
  if(data.get('model').size>25*1024*1024)throw Error('Choose a GLB up to 25 MiB.');
  const receipt=await api('orders',$('invite').value.trim(),'POST',data);
  $('request').reset();
  tab('track');
  $('oid').value=receipt.id;
  $('key').value=receipt.key;
  $('receipt').hidden=false;
  message('Request received. Save your private receipt now.');
  await track();
},true);
bind($('lookup'),track,true);
$('lookup').oninput=()=>{$('detail').replaceChildren();$('receipt').hidden=true};
$('receipt').onclick=()=>download(new Blob(['RenderForge private receipt\nOrder ID — '+$('oid').value+
  '\nTracking key — '+$('key').value+'\nKeep private. Enter both in Track order.'],{type:'text/plain'}),'receipt-'+$('oid').value+'.txt');
bind($('issue'),async()=>{
  const active=session,key=$('operator').value;
  const ticket=await api('admin/invitations',key,'POST',{});
  if(active===session&&key===$('operator').value){
    showKey(ticket.invitation);
    message('One submission within 24 hours. Share privately.');
  }
});
async function dashboard(){
  hideKeys();
  const active=session,key=$('operator').value;
  $('queue').replaceChildren();
  $('summary').textContent='';
  const rows=await api('admin',key);
  if(active!==session||key!==$('operator').value)return;
  $('issue').hidden=false;
  $('summary').textContent=rows.length+' orders · '+rows.filter(r=>['Received','Changes requested'].includes(r.status)).length+' awaiting a quote';
  for(const row of rows){
    const a=card(row);
    add(a,'p',row.email+'\n'+row.notes);
    button(a,'Replace tracking key',async()=>{
      if(!confirm('Immediately invalidate the existing receipt for '+row.id+'?'))return;
      const result=await api('admin/'+row.id+'/rotate',key,'POST',{});
      if(active===session&&key===$('operator').value){
        showKey(result.key);
        message('New tracking key for '+result.id+'. Give it only to the verified customer.');
      }
    });
    button(a,'Download GLB',async()=>download(await api('admin/'+row.id+'/model',key),row.id+'.glb'));
    async function update(status,extra={}){
      await api('orders/'+row.id,key,'PATCH',{revision:row.revision,status,...extra});
      await dashboard();
    }
    if(['Received','Quoted','Changes requested'].includes(row.status)){
      const form=add(a,'form','');
      const amount=add(add(form,'label','Total USD'),'input','');
      Object.assign(amount,{type:'number',min:'0.01',max:'1000000',step:'0.01',required:true});
      if(row.cents)amount.value=(row.cents/100).toFixed(2);
      const terms=add(add(form,'label','Scope, delivery date and revisions'),'textarea','');
      Object.assign(terms,{required:true,maxLength:600,value:row.terms,rows:3});
      add(form,'button',row.status==='Received'?'Publish quote':'Revise quote').className='primary';
      bind(form,()=>update('Quoted',{cents:Math.round(Number(amount.value)*100),terms:terms.value}),true);
      button(a,'Close request',()=>confirm('Close this unapproved request?')&&update('Closed'));
    }
    if(row.status==='Approved'&&!row.billing?.paid){
      add(a,'p','Waiting for verified test payment before rendering.');
      $('queue').append(a);
      continue;
    }
    if(['Approved','Review','Failed','Paused'].includes(row.status)&&row.products===1&&row.finishes===1){
      button(a,row.status==='Approved'?'Queue render':'Queue again',()=>{
        if(confirm('Only queue trusted demo models. Start this render on the worker?'))return update('Queued');
      });
    }
    if(row.status==='Queued')button(a,'Remove from queue',()=>update('Paused'));
    if(row.status==='Processing')button(a,'Abandon attempt',()=>{
      if(confirm('Ignore this attempt? A running Blender process may continue until it exits.'))return update('Failed');
    });
    if(row.flags!==null){
      add(a,'p',row.flags+' flagged frames. Inspect the ZIP before release.');
      button(a,'Review ZIP',async()=>download(await api('admin/'+row.id+'/result',key),row.id+'.zip'));
    }
    if(row.status==='Review')button(a,'Approve render',()=>{
      if(confirm('Have you inspected the render and resolved any quality flags?'))return update('Ready');
    });
    const next={Paused:'Rendering',Approved:'Rendering',Failed:'Rendering',Rendering:'Ready',Ready:'Delivered'}[row.status];
    if(next)button(a,'Mark '+next,()=>update(next));
    $('queue').append(a);
  }
}
bind($('login'),dashboard,true);
$('operator').oninput=()=>{hideKeys();$('queue').replaceChildren();$('summary').textContent=''};
$('lock').onclick=()=>{session++;clearAdmin();message('Dashboard locked.')};
