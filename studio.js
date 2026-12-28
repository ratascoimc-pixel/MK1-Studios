'use strict';
const form=document.querySelector('#generate'), script=document.querySelector('#script'), count=document.querySelector('#count'), result=document.querySelector('#result'), go=document.querySelector('#go'), player=document.querySelector('#player'), link=document.querySelector('#download');
const voice=document.querySelector('#voice'),engine=document.querySelector('#engine'),sampleBtn=document.querySelector('#sampleVoice'),samplePlayer=document.querySelector('#samplePlayer'),sampleStatus=document.querySelector('#sampleStatus');
let audioUrl,audioBlob,busy=false;
const available=!go.disabled;
const samples=new Map();
function buttons(){go.disabled=!available||busy;sampleBtn.disabled=!available||busy;voice.disabled=busy;engine.disabled=busy;}
// Capture form values before disabling selects; disabled fields are omitted from FormData.
function params(){return new URLSearchParams(new FormData(form));}
function update(){count.textContent=`${script.value.length} / ${script.maxLength} characters`;}
script.addEventListener('input',update); update();
document.querySelector('#clearScript').onclick=()=>{script.value='';update();};
document.querySelector('#scriptFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>16000){result.textContent='Choose a script under 3500 characters.';return;}const draft=await f.text();if(draft.length>3500){result.textContent='Choose a script under 3500 characters.';return;}script.value=draft;update();};
try{const draft=sessionStorage.getItem('mk1-narration-draft');if(draft!==null){script.value=draft;sessionStorage.removeItem('mk1-narration-draft');update();}}catch{}
function resetSample(){samplePlayer.pause();samplePlayer.hidden=true;sampleStatus.textContent='';}
voice.addEventListener('change',resetSample);engine.addEventListener('change',resetSample);
sampleBtn.onclick=async()=>{
 if(busy||!available)return;
 const selected=voice.value, key=engine.value+':'+selected,label=voice.selectedOptions[0].textContent;
 const body=new URLSearchParams({csrf:form.elements.csrf.value,engine:engine.value,voice:selected});
 busy=true;buttons();player.pause();samplePlayer.pause();
 try{
  if(!samples.has(key)){
   sampleStatus.textContent='Preparing '+label+' sample…';
   const res=await fetch('/voice-sample',{method:'POST',body,credentials:'same-origin'});
   if(!res.ok)throw Error(await res.text());
   if(!res.headers.get('Content-Type')?.startsWith('audio/'))throw Error('No audio sample returned.');
   samples.set(key,URL.createObjectURL(await res.blob()));
  }
  samplePlayer.src=samples.get(key);samplePlayer.hidden=false;sampleStatus.textContent='Sample: '+label+'.';
  try{await samplePlayer.play();}catch{sampleStatus.textContent+=' Press play to listen.';}
 }catch(e){sampleStatus.textContent=e.message||'Unable to prepare sample.';}
 finally{busy=false;buttons();}
};
const save=document.querySelector('#saveAudio'),edit=document.querySelector('#editAudio');
save.onclick=async()=>{try{await MKMedia.save(audioBlob,'audio',link.download);result.textContent='Narration saved in STUDIOZ on this browser.';}catch{result.textContent='Could not save. Download a backup.';}};
edit.onclick=async()=>{try{await MKMedia.send(audioBlob,'audio',link.download);}catch{result.textContent='Could not send to editor. Download a backup.';}};
form.addEventListener('submit',async e=>{
 e.preventDefault();if(busy||!available)return;const body=params(),selected=voice.value,label=voice.selectedOptions[0].textContent;
 busy=true;buttons();samplePlayer.pause();result.textContent='Generating '+label+' narration…';player.pause();player.hidden=true;link.hidden=true;save.hidden=true;edit.hidden=true;if(audioUrl)URL.revokeObjectURL(audioUrl);
 try{
  const res=await fetch('/generate',{method:'POST',body,credentials:'same-origin'});
  if(!res.ok){result.textContent=await res.text();return;}
  if(!res.headers.get('Content-Type')?.startsWith('audio/'))throw Error();
  audioBlob=await res.blob();audioUrl=URL.createObjectURL(audioBlob);player.src=audioUrl;player.hidden=false;link.href=audioUrl;link.download=MKMedia.name('MK1-'+selected+'-narration.mp3');link.hidden=false;save.hidden=false;edit.hidden=false;result.textContent='Narration ready. Listen, save or send to video editor.';
 }catch{result.textContent='The request did not finish. Check the connection before trying again.';}
 finally{busy=false;buttons();}
});
window.addEventListener('pagehide',e=>{if(!e.persisted){for(const url of samples.values())URL.revokeObjectURL(url);if(audioUrl)URL.revokeObjectURL(audioUrl);}});
