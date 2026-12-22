'use strict';
const form=document.getElementById('feedback');
const responseId=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
form.addEventListener('submit',event=>{
  event.preventDefault();
  const data={study:'renderforge-rc2',responseId, ...Object.fromEntries(new FormData(form))};
  data.estimate=data.estimate===''?null:Number(data.estimate);
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  a.download='renderforge-feedback.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1500);
  document.getElementById('output').textContent='Download requested. No feedback has been sent.';
});
