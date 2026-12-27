'use strict';
(()=> {
const db=()=>new Promise((resolve,reject)=>{const r=indexedDB.open('mk1-studio-media',1);r.onupgradeneeded=()=>r.result.createObjectStore('media',{keyPath:'id'});r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});
async function tx(mode,fn){const d=await db();return new Promise((resolve,reject)=>{const t=d.transaction('media',mode),r=fn(t.objectStore('media'));t.oncomplete=()=>{d.close();resolve(r.result)};t.onerror=t.onabort=()=>{d.close();reject(t.error||Error('Storage unavailable'))};});}
window.MKMedia={
 name:(name)=>{const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date());const t=Object.fromEntries(parts.map(p=>[p.type,p.value]));const stamp=t.year+'-'+t.month+'-'+t.day+'-'+t.hour+t.minute;return name.replace(/(\.[^.]+)$/,'-'+stamp+'$1');},

 save:(blob,type,name)=>{const id=crypto.randomUUID();return tx('readwrite',s=>s.put({id,blob,type,name,created:Date.now()})).then(()=>id);},
 list:()=>tx('readonly',s=>s.getAll()),
 get:id=>tx('readonly',s=>s.get(id)),
 remove:id=>tx('readwrite',s=>s.delete(id)),
 send:async(blob,type,name)=>{const id=await window.MKMedia.save(blob,type,name);sessionStorage.setItem('mk1-editor-'+type,id);location.href='/editor';},
 b64:blob=>new Promise((resolve,reject)=>{const f=new FileReader();f.onload=()=>resolve(String(f.result).split(',')[1]);f.onerror=reject;f.readAsDataURL(blob);})
};
if(location.hash.startsWith('#draft=')){try{const value=decodeURIComponent(location.hash.slice(7));if(value.length<=3500)sessionStorage.setItem('mk1-narration-draft',value);history.replaceState(null,'',location.pathname+location.search);}catch{}}
})();
