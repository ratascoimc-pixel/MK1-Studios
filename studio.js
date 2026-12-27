'use strict';
const form=document.querySelector('#generate'), script=document.querySelector('#script'), count=document.querySelector('#count'), result=document.querySelector('#result'), go=document.querySelector('#go'), player=document.querySelector('#player'), link=document.querySelector('#download');
let audioUrl,audioBlob;
function update(){count.textContent=`${script.value.length} / ${script.maxLength} characters`;}
script.addEventListener('input',update); update();
document.querySelector('#clearScript').onclick=()=>{script.value='';update();};
document.querySelector('#scriptFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>16000){result.textContent='Choose a script under 3500 characters.';return;}const draft=await f.text();if(draft.length>3500){result.textContent='Choose a script under 3500 characters.';return;}script.value=draft;update();};
try{const draft=sessionStorage.getItem('mk1-narration-draft');if(draft!==null){script.value=draft;sessionStorage.removeItem('mk1-narration-draft');update();}}catch{}
const save=document.querySelector('#saveAudio'),edit=document.querySelector('#editAudio');
save.onclick=async()=>{try{await MKMedia.save(audioBlob,'audio',link.download);result.textContent='Narration saved in STUDIOZ on this browser.';}catch{result.textContent='Could not save. Download a backup.';}};
edit.onclick=async()=>{try{await MKMedia.send(audioBlob,'audio',link.download);}catch{result.textContent='Could not send to editor. Download a backup.';}};
form.addEventListener('submit',async e=>{e.preventDefault();if(go.disabled)return;go.disabled=true;result.textContent='Generating Sage narration…';player.pause();player.hidden=true;link.hidden=true;save.hidden=true;edit.hidden=true;if(audioUrl)URL.revokeObjectURL(audioUrl);try{const res=await fetch('/generate',{method:'POST',body:new URLSearchParams(new FormData(form)),credentials:'same-origin'});if(!res.ok){result.textContent=await res.text();return;}if(!res.headers.get('Content-Type')?.startsWith('audio/'))throw Error();audioBlob=await res.blob();audioUrl=URL.createObjectURL(audioBlob);player.src=audioUrl;player.hidden=false;link.href=audioUrl;link.download=MKMedia.name('Meredith-narration.mp3');link.hidden=false;save.hidden=false;edit.hidden=false;result.textContent='Narration ready. Listen, then download your MP3.';}catch{result.textContent='The request did not finish. Check the connection before trying again.';}finally{go.disabled=false;}});

