'use strict';
const byId=id=>document.getElementById(id);
const records=new Map();
const roles=['Jewellery','Retail or e-commerce','Design or 3D production','Other'];
const stages=['All three tasks','Stopped at the gallery','Stopped at the estimate','Stopped at quality review','Watched the video only'];
const intents=['Yes','Maybe','No'];
const groups=['Independent','Friend or family','Internal','Unspecified'];
function parseResponse(text){
  const {study,responseId,relationship,role,stage,intent,estimate,image,friction}=JSON.parse(text);
  const legacy=study==='renderforge-rc1';
  if(!legacy&&(study!=='renderforge-rc2'||typeof responseId!=='string'||!/^[a-f0-9]{32}$/.test(responseId)||!groups.includes(relationship)))throw Error();
  if(!roles.includes(role)||!stages.includes(stage)||!intents.includes(intent)||
      (estimate!==null&&(!Number.isInteger(estimate)||estimate<0||estimate>1000000))||
      ![image,friction].every(v=>typeof v==='string'&&v.length<=600))throw Error();
  const row={role,stage,intent,estimate,image,friction,relationship:legacy?'Unspecified':relationship};
  return [legacy?JSON.stringify(row):responseId,row];
}
function summary(rows,group){
  const counts=(field,values)=>Object.fromEntries(values.map(v=>[v,rows.filter(r=>r[field]===v).length]));
  return {group,responses:rows.length,roles:counts('role',roles),relationship:counts('relationship',groups),
    stages:counts('stage',stages),paidTrialInterest:counts('intent',intents),
    correctEstimate:rows.filter(r=>r.estimate===474).length,missingEstimate:rows.filter(r=>r.estimate===null).length};
}
function render(){
  const group=byId('group').value;
  const rows=[...records.values()].filter(r=>group==='All responses'||r.relationship===group);
  const report=summary(rows,group);
  const independent=[...records.values()].filter(r=>r.relationship==='Independent').length;
  byId('progress').textContent='Study target — 5 independent reviewers. Self-reported independent responses across all groups — '+independent+'.';
  byId('total').textContent=rows.length;
  byId('complete').textContent=report.stages[stages[0]];
  byId('correct').textContent=report.correctEstimate;
  byId('yes').textContent=report.paidTrialInterest.Yes;
  byId('details').textContent=rows.length?
    'Maybe '+report.paidTrialInterest.Maybe+' · No '+report.paidTrialInterest.No+' · Missing estimate '+report.missingEstimate+
    ' · '+stages.slice(1).map(s=>s+' '+report.stages[s]).join(' · '):'No responses in this group.';
  byId('notes').replaceChildren();
  for(const row of rows){
    const card=document.createElement('article');
    card.textContent=[row.role,row.relationship,row.stage,'Paid trial — '+row.intent].join(' · ')+
      '\nImage — '+(row.image||'No comment')+'\nFriction — '+(row.friction||'No comment');
    byId('notes').append(card);
  }
  byId('export').disabled=!rows.length;
  byId('export').onclick=()=>{
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
    link.download='renderforge-pilot-counts.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1500);
  };
}
byId('files').onchange=async event=>{
  const input=event.target, files=Array.from(input.files);
  input.disabled=byId('reset').disabled=true;
  let added=0, duplicates=0, invalid=0, conflicts=0;
  for(const file of files){
    try{
      if(file.size>32768)throw Error();
      const [key,row]=parseResponse(await file.text());
      if(records.has(key)){
        if(JSON.stringify(records.get(key))===JSON.stringify(row))duplicates++;
        else conflicts++;
      }else{
        records.set(key,row);
        added++;
      }
    }catch{invalid++}
  }
  input.value='';
  input.disabled=byId('reset').disabled=false;
  byId('status').textContent=added+' added · '+duplicates+' duplicates · '+invalid+' invalid · '+conflicts+' conflicting revisions (first kept)';
  render();
};
byId('group').onchange=render;
byId('reset').onclick=()=>{
  records.clear();
  byId('group').selectedIndex=0;
  byId('status').textContent='Session cleared.';
  render();
};
render();
