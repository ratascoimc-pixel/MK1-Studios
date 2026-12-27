'use strict';
(()=>{
const $=id=>document.getElementById(id), speak=$('speak'), build=$('buildPrompt'), idea=$('motionIdea'), status=$('promptStatus');
let recorder,stream,stopTimer,busy=false;
$('motionMode').onchange=()=>{$('popoutTip').hidden=$('motionMode').value!=='popout';};
async function request(path,data){const r=await fetch('/production/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Studio-CSRF':$('gpuCsrf').value},body:JSON.stringify(data)});if(!r.ok)throw Error(await r.text());return (await r.json()).text;}
async function makePrompt(){if(!idea.value.trim())throw Error('Describe your desired movement first.');status.textContent='Building your editable video prompt…';$('gpuPrompt').value=await request('prompt',{idea:idea.value,mode:$('motionMode').value,seconds:Number($('gpuSeconds').value)});status.textContent='Prompt ready. Review or edit before generating.';}
function lock(value){busy=value;speak.disabled=value;build.disabled=value;}
build.onclick=async()=>{if(busy)return;lock(true);try{await makePrompt();}catch(e){status.textContent=e.message;}finally{lock(false);}};
speak.onclick=async()=>{
 if(recorder&&recorder.state==='recording'){recorder.stop();return;}
 if(busy)return;
 try{
 if(!navigator.mediaDevices||!window.MediaRecorder)throw Error('Microphone recording is unavailable. Type your request instead.');
 lock(true);stream=await navigator.mediaDevices.getUserMedia({audio:true});
 recorder=new MediaRecorder(stream);const chunks=[];
 recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
 recorder.onstop=async()=>{clearTimeout(stopTimer);stream.getTracks().forEach(t=>t.stop());speak.textContent='Speak';lock(true);
 try{status.textContent='Transcribing your instructions…';const audio=new Blob(chunks,{type:recorder.mimeType});idea.value=await request('transcribe',{audio:await MKMedia.b64(audio),mime:audio.type});await makePrompt();}catch(e){status.textContent=e.message;}finally{lock(false);}};
 recorder.onerror=()=>{clearTimeout(stopTimer);stream.getTracks().forEach(t=>t.stop());speak.textContent='Speak';status.textContent='Recording failed. Type your request or try again.';lock(false);};
 recorder.start();speak.disabled=false;speak.textContent='Stop & build prompt';status.textContent='Listening… tell me what should happen. Recording stops after one minute.';
 stopTimer=setTimeout(()=>{if(recorder.state==='recording')recorder.stop();},60000);
 }catch(e){if(stream)stream.getTracks().forEach(t=>t.stop());status.textContent=e.message;lock(false);}
};
})();
