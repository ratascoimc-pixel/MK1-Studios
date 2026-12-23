"""Private pop-out workspace. Local motion is rendered without external services."""
import base64, io, json, math, os, re, subprocess, tempfile, time, urllib.request, urllib.error
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
import shutil

def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return shutil.which("ffmpeg") or "ffmpeg"

RATIOS={'square':(960,960),'portrait':(720,1280),'landscape':(1280,720)}
EFFECTS={
 'screen':'The subject emerges from the screen of an upright smartphone, appearing to step into the real world. Use realistic depth, shadows and natural movement.',
 'breakout':'The product pushes through a clean picture frame toward the viewer, with a dramatic but elegant perspective reveal.',
 'reach':'The person reaches naturally through a picture frame toward the camera, creating a subtle forced perspective illusion. Preserve their face and proportions.',
 'logo':'The brand mark emerges from a dimensional frame with refined reflections, lighting and a dramatic reveal.',
 'custom':'Create an original short cinematic advertisement. Use the direction below.'}
MAX_UPLOAD=4*1024*1024
MAX_VIDEO=70*1024*1024
API='https://api.dev.runwayml.com/v1'
def configured(): return bool(os.environ.get('RUNWAYML_API_SECRET','').strip())
def read_payload(env):
    try:
        n=int(env.get('CONTENT_LENGTH','0'))
        if not 0<n<=6*1024*1024 or env.get('CONTENT_TYPE','').split(';')[0]!='application/json': raise ValueError()
        data=json.loads(env['wsgi.input'].read(n))
        if not isinstance(data,dict): raise ValueError()
        return data
    except (ValueError,TypeError,UnicodeError): raise ValueError('Invalid or oversized request.')
def validate(data):
    effect=data.get('effect'); shape=data.get('shape'); duration=data.get('duration')
    if effect not in EFFECTS or shape not in RATIOS or type(duration) is not int or duration not in (5,8,10): raise ValueError('Choose a valid effect, format and duration.')
    for k,limit in [('brand',65),('headline',85),('website',70),('direction',600)]:
        v=data.get(k,'')
        if not isinstance(v,str) or len(v)>limit: raise ValueError('Check the text field lengths.')
    color=data.get('color','')
    if not isinstance(color,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',color): raise ValueError('Choose a valid accent color.')
    image=data.get('image','')
    if not isinstance(image,str) or not re.match(r'^data:image/(png|jpeg|webp);base64,',image): raise ValueError('Upload a PNG, JPEG or WebP image.')
    try:
        raw=base64.b64decode(image.split(',',1)[1],validate=True)
        if len(raw)>MAX_UPLOAD: raise ValueError()
        with Image.open(io.BytesIO(raw)) as src:
            if src.width*src.height>16_000_000: raise ValueError()
            img=ImageOps.exif_transpose(src).convert('RGBA')
            img.thumbnail((1600,1600))
    except Exception: raise ValueError('Image could not be opened. Use an image under 4 MB and 16 megapixels.')
    return img
def font(sz):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf'):
        if Path(f).exists(): return ImageFont.truetype(f,sz)
    return ImageFont.load_default(size=sz)
def draw_fit(draw,text,x,y,maxw,size,color):
    if not text.strip(): return
    while size>12 and draw.textlength(text,font=font(size))>maxw: size-=1
    draw.text((x,y),text,font=font(size),anchor='mm',fill=color)
def smooth(t): t=max(0,min(1,t)); return t*t*(3-2*t)
def local_video(img,data):
    w,h=RATIOS[data['shape']]; unit=min(w,h); accent=data['color']; dur=data['duration']; effect=data['effect']
    base=Image.new('RGBA',(w,h),'#0c1828'); d=ImageDraw.Draw(base)
    for i in range(18):
        # restrained lighting bands
        y=round(h*i/18); d.rectangle((0,y,w,y+h/18+1),fill=(12+i//2,24+i,40+i*2))
    draw_fit(d,data.get('brand',''),w/2,h*.08,w*.9,round(unit*.042),'#ffffff')
    draw_fit(d,data.get('headline',''),w/2,h*.15,w*.91,round(unit*.055),accent)
    draw_fit(d,data.get('website',''),w/2,h*.93,w*.88,round(unit*.036),'#ffffff')
    cx,cy=w*.5,h*.52
    fw=min(w*.68,h*.68); fh=min(h*.53,w*.78)
    fx,fy=cx-fw/2,cy-fh/2
    d.rounded_rectangle((fx-10,fy-10,fx+fw+10,fy+fh+10),radius=round(unit*.028),fill='#eaf3ff')
    d.rounded_rectangle((fx,fy,fx+fw,fy+fh),radius=round(unit*.02),fill='#1f344d')
    if effect=='screen':
        d.rounded_rectangle((cx-fw*.31,fy-14,cx+fw*.31,fy+fh+14),radius=round(unit*.036),fill='#0b1018',outline='#728ba6',width=5)
        d.rounded_rectangle((cx-fw*.28,fy+4,cx+fw*.28,fy+fh-4),radius=round(unit*.026),fill='#1f344d')
    fps=24
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/'pop.mp4'
        p=subprocess.Popen([ffmpeg_exe(),'-hide_banner','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-c:v','libx264','-preset','ultrafast','-crf','21','-pix_fmt','yuv420p','-movflags','+faststart','-threads','2','-an',str(path)],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            for n in range(fps*dur):
                t=n/fps; q=smooth(t/1.15) if t<dur-1.05 else 1-smooth((t-dur+1.05)/1.05)
                angle={'screen':6,'breakout':-8,'reach':3,'logo':-12,'custom':5}[effect]*q
                scale=.62+.70*q
                bw,bh=round(min(w*.88,fw*scale)),round(min(h*.64,fh*scale))
                factor=min(bw/img.width,bh/img.height)
                a=img.resize((max(1,round(img.width*factor)),max(1,round(img.height*factor))),Image.Resampling.LANCZOS)
                # Whole-photo motion; transparent PNG subjects produce a more realistic cutout.
                if img.getchannel('A').getextrema()[0]==255:
                    card=Image.new('RGBA',(a.width+14,a.height+14),'#f7fbff');card.alpha_composite(a,(7,7));a=card
                a=a.rotate(angle,Image.Resampling.BICUBIC,expand=True)
                im=base.copy(); dd=ImageDraw.Draw(im)
                if q>.01:
                    for k in range(15):
                        theta=k*math.tau/15+t*.21; radius=fw*(.45+.27*q)
                        x=cx+math.cos(theta)*radius; y=cy+math.sin(theta)*min(radius*.79,h*.29)
                        r=max(1,int(unit*.004*q));dd.polygon([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],fill=accent)
                xx=int(cx-a.width/2+q*math.sin(t*2)*unit*.008);yy=int(cy-a.height/2-unit*.035*q)
                mask=a.getchannel('A').filter(ImageFilter.GaussianBlur(9));sh=Image.new('RGBA',a.size,(0,0,0,0));sh.putalpha(mask.point(lambda v:v//2));im.alpha_composite(sh,(xx+10,yy+15));im.alpha_composite(a,(xx,yy))
                p.stdin.write(im.convert('RGB').tobytes())
            p.stdin.close()
            if p.wait(timeout=40)!=0: raise RuntimeError('Encoding failed.')
            result=path.read_bytes()
            if not result or len(result)>MAX_VIDEO: raise RuntimeError('Invalid video file.')
            return result
        finally:
            if p.poll() is None: p.kill();p.wait()
def runway_request(endpoint, payload=None):
    key=os.environ.get('RUNWAYML_API_SECRET','').strip()
    if not key: raise RuntimeError('AI video is not connected. Set RUNWAYML_API_SECRET in Render Environment.')
    req=urllib.request.Request(API+endpoint,data=None if payload is None else json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'X-Runway-Version':'2024-11-06','Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=35) as res: return json.loads(res.read(1024*1024))
    except urllib.error.HTTPError as e: raise RuntimeError(f'AI provider returned HTTP {e.code}. Check credits, access and settings.') from None
def start_ai(img,data):
    out=io.BytesIO(); img.convert('RGB').save(out,'JPEG',quality=87)
    w,h=RATIOS[data['shape']]
    prompt=EFFECTS[data['effect']]+' '+data.get('direction','')+' Preserve the subject identity, keep motion natural, commercial-quality lighting. No added text, no watermarks. Leave room for branding.'
    result=runway_request('/image_to_video',{'model':'seedance2_5_flash','promptImage':'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode(),'promptText':prompt,'ratio':f'{w}:{h}','duration':data['duration']})
    task=result.get('id','')
    if not isinstance(task,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',task): raise RuntimeError('Provider did not return a task ID.')
    return task
def status_ai(task):
    result=runway_request('/tasks/'+task)
    status=result.get('status','UNKNOWN')
    if status=='SUCCEEDED':
        urls=result.get('output') or []
        # Never accept a user-supplied download URL.
        if not urls or not isinstance(urls[0],str) or not urls[0].startswith('https://'): raise RuntimeError('Provider did not return a valid video.')
        return {'status':status,'url':urls[0]}
    return {'status':status}
