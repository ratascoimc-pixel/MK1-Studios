"""Private prompt preparation and local media assembly."""
import base64, json, os, re, secrets, shutil, subprocess, tempfile, time, urllib.request
from pathlib import Path

class ProductionError(Exception): pass

def read(env, limit):
    try:
        n=int(env.get('CONTENT_LENGTH','0'))
        if not 0<n<=limit or env.get('CONTENT_TYPE','').split(';')[0]!='application/json': raise ValueError()
        data=json.loads(env['wsgi.input'].read(n))
        if not isinstance(data,dict): raise ValueError()
        return data
    except (ValueError,UnicodeError): raise ProductionError('Invalid or oversized request.')

def decode(data, name, limit):
    try:
        v=base64.b64decode(data[name],validate=True)
        if not 0<len(v)<=limit: raise ValueError()
        return v
    except (KeyError,TypeError,ValueError): raise ProductionError('Invalid or oversized '+name+'.')

def api(key,path,body,content_type):
    req=urllib.request.Request('https://api.openai.com/v1/'+path,data=body,headers={'Authorization':'Bearer '+key,'Content-Type':content_type})
    try:
        with urllib.request.urlopen(req,timeout=70) as r: return json.loads(r.read(2*1024*1024))
    except Exception: raise ProductionError('OpenAI request failed. Check API access and balance before trying again.') from None

def transcribe(key,data):
    audio=decode(data,'audio',8*1024*1024)
    ext={'audio/webm':'webm','audio/mp4':'mp4','audio/ogg':'ogg'}.get(str(data.get('mime','')).split(';')[0])
    if not ext: raise ProductionError('Unsupported recording format.')
    boundary=secrets.token_hex(24)
    body=(f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\ngpt-4o-mini-transcribe\r\n--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="speech.{ext}"\r\nContent-Type: audio/{ext}\r\n\r\n').encode()+audio+f'\r\n--{boundary}--\r\n'.encode()
    result=api(key,'audio/transcriptions',body,'multipart/form-data; boundary='+boundary)
    transcript=result.get('text','').strip()
    if not transcript: raise ProductionError('No speech was detected.')
    return transcript[:3500]

def prompt(key,data):
    idea=data.get('idea','')
    if not isinstance(idea,str) or not 1<=len(idea.strip())<=3500: raise ProductionError('Enter your desired action first.')
    mode=data.get('mode','standard')
    seconds=data.get('seconds',5)
    if mode not in ('standard','popout') or seconds not in (3,5): raise ProductionError('Invalid video options.')
    rules='Write one concise image-to-video motion prompt, maximum 1600 characters, for Wan2.2. Keep requested identity, objects, exact requested action and spatial relationships. Assume uploaded image is the first frame. Do not introduce unrequested objects, camera movement, cuts or new poses. Write the action in chronological order as one continuous shot; establish stable scene and subject, natural acceleration and deceleration, contact, correct occlusion and final pose. Keep every unchanged object stationary; preserve facial identity, clothing, hands and proportions. Match the complexity to duration; do not add motion just to fill time. Avoid impossible extra steps. Return only the prompt, no headings or markdown.'
    if mode=='popout': rules+=' For screen crossing, describe which body part moves, how it crosses the screen plane with correct occlusion and continuous anatomy, real-world shadows, object grasp and final position. Only describe the requested exit/reentry; preserve the screen border, tablet perspective, tabletop and background. Keep the emerging limb continuously attached to the subject, with correct foreground occlusion as it crosses the bezel, contact shadows and realistic object weight. If grasping an object, show fingers making contact before lifting. No duplicate limbs, phone or cuts. Never invent a physical frame opening if the user did not request one.'
    result=api(key,'responses',json.dumps({'model':os.environ.get('STUDIO_PROMPT_MODEL','gpt-4.1-mini'),'instructions':rules,'input':f'{seconds}-second clip. User motion description: {idea}','max_output_tokens':650,'store':False}).encode(),'application/json')
    out=' '.join(c.get('text','') for x in result.get('output',[]) if x.get('type')=='message' for c in x.get('content',[]) if c.get('type')=='output_text').strip()
    if not out or len(out)>1800: raise ProductionError('Prompt conversion did not return a usable prompt. Edit your instructions and try again.')
    return out

def ffmpeg():
    if shutil.which('ffmpeg'): return shutil.which('ffmpeg')
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def duration(exe,path,stream):
    r=subprocess.run([exe,'-hide_banner','-i',str(path)],capture_output=True,timeout=15)
    s=r.stderr.decode(errors='replace')
    m=re.search(r'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)',s)
    if not m or not re.search(r'Stream #.*: '+stream+':',s): raise ProductionError('Invalid '+stream.lower()+' media.')
    h,mn,sec=map(float,m.groups()); d=h*3600+mn*60+sec
    if not 0<d<=120: raise ProductionError('Media must be no more than two minutes long.')
    return d

def assemble(data):
    vid=decode(data,'video',24*1024*1024); aud=decode(data,'audio',12*1024*1024)
    mode=data.get('timing')
    if mode not in ('extend','video'): raise ProductionError('Choose a timing option.')
    with tempfile.TemporaryDirectory(prefix='mk1-edit-') as folder:
        v=Path(folder)/'video'; a=Path(folder)/'audio'; o=Path(folder)/'out.mp4'
        v.write_bytes(vid); a.write_bytes(aud); exe=ffmpeg()
        vd=duration(exe,v,'Video'); ad=duration(exe,a,'Audio'); target=max(vd,ad) if mode=='extend' else vd
        vf="scale=w='min(1280,iw)':h='min(1280,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,tpad=stop_mode=clone:stop_duration="+str(max(0,target-vd))
        cmd=[exe,'-nostdin','-hide_banner','-loglevel','error','-y','-i',str(v),'-i',str(a),'-map','0:v:0','-map','1:a:0','-vf',vf,'-af','apad','-t',str(target),'-c:v','libx264','-preset','ultrafast','-crf','24','-threads','2','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(o)]
        try:
            subprocess.run(cmd,capture_output=True,check=True,timeout=90)
            if not 0<o.stat().st_size<=32*1024*1024: raise ProductionError('Combined video exceeds 32 MB.')
            return o.read_bytes()
        except (subprocess.SubprocessError,OSError): raise ProductionError('Could not combine these media files. Try a shorter MP4 and MP3.') from None
