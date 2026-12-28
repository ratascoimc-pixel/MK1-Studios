'use strict';
(()=>{
const $=id=>document.getElementById(id), csrf=$('gpuCsrf').value;
const key='mk1-cloud-video-job-v1';
let videoBlob=null,videoName='MK1-AI-video.mp4';let config={ready:false},profiles={standard:{ready:false},quality:{ready:false}},image=null,imageURL='',videoURL='',job='',timer=0,busy=false,checking=false,active=false;
try{job=localStorage.getItem(key)||'';}catch{}
const status=s=>$('gpuStatus').textContent=s;
const save=id=>{job=id;try{localStorage.setItem(key,id)}catch{}};
const lock=()=>{$('gpuProfile').disabled=busy||active;$('gpuGo').disabled=!config.ready||!image||busy||active;$('gpuRefresh').hidden=!job;$('gpuCancel').hidden=!job||!active;};
async function request(path,options={}){const res=await fetch('/cloud-video/'+path,options);if(!res.ok)throw Error(await res.text());return res;}
function post(path,data){return request(path,{method:'POST',headers:{'Content-Type':'application/json','X-Studio-CSRF':csrf},body:JSON.stringify(data)});}
function preview(blob){if(blob.size>3*1024*1024||!['image/jpeg','image/png','image/webp'].includes(blob.type))throw Error('Choose a supported image under 3 MB.');image=blob;if(imageURL)URL.revokeObjectURL(imageURL);imageURL=URL.createObjectURL(blob);$('gpuPreview').src=imageURL;$('gpuPreview').hidden=false;$('gpuPlayer').hidden=true;$('gpuEmpty').hidden=true;lock();}
const prompt='Single continuous photorealistic shot with a stationary camera. A man inside an upright tablet on a wooden library table breathes, blinks and looks at a smartphone lying flat in front of the tablet. His right hand and forearm emerge through the display, remain anatomically connected to his body, reach down, grip and lift the smartphone with natural finger movement, then retract into the screen holding it. The tablet, table, room and lighting remain stationary. Preserve the man’s identity, clothing and proportions, natural contact shadows and depth. No floating hands, extra fingers, duplicated phone, cuts, morphing or image tilting.';
$('gpuPreset').onclick=()=>{$('motionMode').value='popout';$('popoutTip').hidden=false;$('gpuPrompt').value=prompt;status('Example prompt loaded. Upload your own starting frame.');};
$('gpuImage').onchange=()=>{try{const f=$('gpuImage').files[0];if(f)preview(f);}catch(e){status(e.message);}};
function b64(blob){return new Promise((ok,bad)=>{const r=new FileReader();r.onerror=bad;r.onload=()=>ok(String(r.result).split(',')[1]);r.readAsDataURL(blob);});}
$('saveVideo').onclick=async()=>{try{await MKMedia.save(videoBlob,'video',videoName);status('Video saved in STUDIOZ on this browser.');}catch{status('Could not save. Download a backup.');}};
$('editVideo').onclick=async()=>{try{await MKMedia.send(videoBlob,'video',videoName);}catch{status('Could not send to editor. Download a backup.');}};
const terminal=new Set(['COMPLETED','FAILED','CANCELLED','TIMED_OUT']);
function schedule(){clearTimeout(timer);if(active)timer=setTimeout(check,12000);}
async function check(){
 if(!job||checking)return;checking=true;clearTimeout(timer);
 try{const d=await(await request('status/'+encodeURIComponent(job))).json();
 active=!terminal.has(d.status);status({IN_QUEUE:'Queued — waiting for GPU.',IN_PROGRESS:'Generating original video frames…',COMPLETED:'Retrieving completed video…',FAILED:'Generation failed. '+d.message,CANCELLED:'Job cancelled.',TIMED_OUT:'The execution time limit was reached.'}[d.status]||'Waiting for status.');
 if(d.status==='COMPLETED'){
 const result=await(await request('download/'+encodeURIComponent(job))).blob();videoBlob=result;videoName=MKMedia.name(job.startsWith('quality~')?'MK1-A14B-video.mp4':'MK1-5B-video.mp4');
 if(videoURL)URL.revokeObjectURL(videoURL);videoURL=URL.createObjectURL(result);
 $('gpuPlayer').src=videoURL;$('gpuPlayer').hidden=false;$('gpuPreview').hidden=true;$('gpuEmpty').hidden=true;
 $('gpuDownload').href=videoURL;$('gpuDownload').download=videoName;$('gpuDownload').hidden=false;$('saveVideo').hidden=false;$('editVideo').hidden=false;
 const cost=(d.execution_ms/3600000*config.hourly).toFixed(3);
 status('Video ready. Save it to STUDIOZ or download it.');
 }
 }catch(e){status('Status unavailable: '+e.message+' Check again or review the GPU dashboard.');}
 finally{checking=false;lock();schedule();}
}
$('gpuForm').onsubmit=async e=>{e.preventDefault();if(busy||active||!image||!config.ready)return;
 if(!$('gpuRights').checked||!$('gpuApprove').checked){status('Confirm image rights and compute charges.');return;}
 const profile=$('gpuProfile').value;
 if(!confirm('Start one paid '+(profile==='quality'?'higher-quality A14B':'standard 5B')+' GPU render? Up to '+config.timeout_minutes+' minutes of execution at the configured owner rate. Startup and execution may incur charges even if unsuccessful.'))return;
 busy=true;lock();status('Submitting one GPU job…');
 try{const d=await(await post('submit',{image:await b64(image),prompt:$('gpuPrompt').value,seconds:Number($('gpuSeconds').value),hourly:config.hourly,profile,authorized:true,approved:true})).json();save(d.id);active=true;$('gpuDownload').hidden=true;$('saveVideo').hidden=true;$('editVideo').hidden=true;status('Job queued.');await check();}
 catch(e){status('Submission not confirmed: '+e.message+' Do not resubmit until you have checked the GPU dashboard.');active=true;}
 finally{busy=false;lock();}
};
$('gpuHealth').onclick=async()=>{
 const btn=$('gpuHealth'), result=$('gpuHealthResult');btn.disabled=true;result.textContent='Checking endpoint without requesting a GPU render…';
 try{const d=await(await request($('gpuProfile').value==='quality'?'health/quality':'health')).json();
 result.textContent='Endpoint reachable. Queued: '+d.queued+'; running: '+d.running+'. This does not verify the video model or worker build. No render submitted.';
 }catch(e){result.textContent='Connection check failed: '+e.message+' No render submitted.';}
 finally{btn.disabled=false;}
};
$('gpuRefresh').onclick=check;
$('gpuCancel').onclick=async()=>{if(!job||!confirm('Request cancellation? Compute already used may still be billed.'))return;
 try{await post('cancel/'+encodeURIComponent(job),{});await check();}catch(e){status(e.message);}};
function showProfile(){
 config=profiles[$('gpuProfile').value]||{ready:false};
 $('gpuReady').textContent=config.ready?'Configured — live worker not yet verified':'Not connected';
 $('gpuReady').className=config.ready?'ready':'missing';
 $('gpuInfo').textContent=config.ready?'Server-held connection. Billing begins only when a worker starts.':'Set the selected endpoint ID, API key and hourly rate in Render.';
 $('gpuCost').textContent=config.ready?'$'+(config.hourly*config.timeout_minutes/60).toFixed(2)+' at '+config.timeout_minutes+' min':'Not configured';
 lock();
}
$('gpuProfile').onchange=()=>{showProfile();$('gpuHealthResult').textContent='';};
(async()=>{try{const c=await(await request('config')).json();profiles={standard:c,quality:c.quality||{ready:false}};
 $('gpuProfile').options[1].disabled=!profiles.quality.ready;
 $('qualityInfo').textContent=profiles.quality.ready?'A14B uses a larger image-to-video model. Longer processing and higher charges are possible.':'Higher quality not connected yet. Configure the separate A14B endpoint in Render.';
 if(job&&job.startsWith('quality~'))$('gpuProfile').value='quality';
 showProfile();
 if(job){active=true;await check();}
 }catch(e){$('gpuReady').textContent='Configuration unavailable';status(e.message);}finally{lock();}})();
})();
