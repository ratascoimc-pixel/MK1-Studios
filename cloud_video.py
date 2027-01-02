"""Private owner-only GPU queue client. No auto-submission or provider retries."""
import base64, io, json, os, re, threading, time, urllib.error, urllib.request
from PIL import Image, ImageOps

MAX_IMAGE = 3 * 1024 * 1024
MAX_REQUEST = 5 * 1024 * 1024
MAX_RESPONSE = 10 * 1024 * 1024
MAX_VIDEO = 6 * 1024 * 1024
TIMEOUT_MS = 900000
QUALITY_TIMEOUT_MS = 1800000
ID = re.compile(r'^[A-Za-z0-9_-]{1,128}$')
TERMINAL = {'COMPLETED','FAILED','CANCELLED','TIMED_OUT'}
GATE = threading.Lock()
ACTIVE = None
ACTIVE_SINCE = 0
SUBMISSIONS = []

class CloudError(Exception): pass

class CloudHTTPError(CloudError):
    def __init__(self, code):
        self.code=code
        super().__init__('GPU service returned HTTP '+str(code)+'. Check the endpoint and job status.')

def config(profile='standard'):
    if profile not in ('standard','quality'): raise CloudError('Unknown rendering mode.')
    prefix='MK1_GPU' if profile=='standard' else 'MK1_QUALITY_GPU'
    endpoint = os.getenv(prefix+'_ENDPOINT_ID','').strip()
    key = os.getenv(prefix+'_API_KEY','').strip() or (os.getenv('MK1_GPU_API_KEY','').strip() if profile=='quality' else '')
    try: hourly = float(os.getenv(prefix+'_HOURLY_USD',''))
    except ValueError: hourly = 0
    return {'endpoint': endpoint, 'key':key, 'hourly': hourly if 0 < hourly < 100 else 0,
            'ready': bool(ID.fullmatch(endpoint) and key and 0 < hourly < 100 and (profile=='standard' or endpoint!=os.getenv('MK1_GPU_ENDPOINT_ID','').strip()))}

def public_config():
    c=config(); q=config('quality')
    return {'ready':c['ready'],'hourly':c['hourly'], 'timeout_minutes':TIMEOUT_MS//60000,
        'quality':{'ready':q['ready'],'hourly':q['hourly'],'timeout_minutes':QUALITY_TIMEOUT_MS//60000}}

def connection_health(profile='standard'):
    # Runpod's GET health route is read-only: it never submits an inference job.
    h=route_api(profile,'health')
    jobs=h.get('jobs')
    if not isinstance(jobs,dict) or any(type(jobs.get(k)) is not int or jobs[k]<0 for k in ('inQueue','inProgress')):
        raise CloudError('GPU endpoint responded but queue health could not be verified.')
    return {'reachable':True,'queued':jobs['inQueue'],'running':jobs['inProgress']}

def read_json(env):
    try: n=int(env.get('CONTENT_LENGTH','0'))
    except ValueError: raise CloudError('Invalid request size.')
    if n < 1 or n > MAX_REQUEST or env.get('CONTENT_TYPE','').split(';')[0]!='application/json':
        raise CloudError('Invalid or oversized JSON request.')
    try: d=json.loads(env['wsgi.input'].read(n))
    except (ValueError,UnicodeError): raise CloudError('Invalid JSON.')
    if not isinstance(d,dict): raise CloudError('Invalid request.')
    return d

def validate(d):
    prompt=d.get('prompt')
    if not isinstance(prompt,str) or not 10<=len(prompt.strip())<=1800: raise CloudError('Describe the motion in 10–1800 characters.')
    seconds=d.get('seconds')
    if type(seconds) is not int or seconds not in (3,5): raise CloudError('Choose 3 or 5 seconds.')
    if d.get('authorized') is not True or d.get('approved') is not True: raise CloudError('Confirm image rights and compute charges.')
    c=config(d.get('profile','standard'))
    if not c['ready']: raise CloudError('Selected GPU endpoint, API key and hourly rate must be configured first.')
    if d.get('hourly') != c['hourly']: raise CloudError('Compute rate changed. Reload the page and review it.')
    raw=d.get('image')
    if not isinstance(raw,str) or len(raw)>MAX_IMAGE*4//3+8: raise CloudError('Choose an image under 3 MB.')
    try:
        b=base64.b64decode(raw,validate=True)
        if not b or len(b)>MAX_IMAGE: raise ValueError()
        with Image.open(io.BytesIO(b)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>16000000 or min(im.size)<128: raise ValueError()
            im=ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((1600,1600))
            buf=io.BytesIO(); im.save(buf,format='JPEG',quality=90)
    except Exception: raise CloudError('Invalid image. Choose a JPEG, PNG or WebP, at least 128 pixels per side.') from None
    return {'prompt':prompt.strip(),'seconds':seconds,'image_b64':base64.b64encode(buf.getvalue()).decode('ascii')}

def api(path, method='GET', payload=None, profile='standard'):
    c=config(profile)
    if not c['ready']: raise CloudError('GPU endpoint is not configured.')
    # Only this server-controlled host is reachable using the secret. Never accept a URL from a browser.
    req=urllib.request.Request('https://api.runpod.ai/v2/'+c['endpoint']+'/'+path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={'Authorization':'Bearer '+c['key'],'Content-Type':'application/json'},method=method)
    try:
        with urllib.request.urlopen(req,timeout=25) as r:
            raw=r.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE: raise CloudError('GPU result exceeded size limit.')
        d=json.loads(raw)
        if not isinstance(d,dict): raise ValueError()
        return d
    except urllib.error.HTTPError as e:
        raise CloudHTTPError(e.code) from None
    except (OSError,ValueError): raise CloudError('GPU connection interrupted. Check the provider dashboard before submitting again.') from None

def route_api(profile,*args):
    return api(*args) if profile=='standard' else api(*args,profile=profile)

def split_job(token):
    if not isinstance(token,str): raise CloudError('Invalid job ID.')
    profile='quality' if token.startswith('quality~') else 'standard'
    jid=token[8:] if profile=='quality' else token
    if not ID.fullmatch(jid): raise CloudError('Invalid job ID.')
    return profile,jid

def _worker_error(d):
    """Only return bounded diagnostic text, never the input or video payload."""
    parts=[]
    def collect(value):
        if isinstance(value,str):
            parts.append(value[:16000])
        elif isinstance(value,dict):
            for k in ('error','message','detail','type','traceback','stack_trace','reason'):
                if isinstance(value.get(k),str):
                    parts.append(value[k][:16000])
    collect(d.get('error'))
    collect(d.get('errorMessage'))
    collect(d.get('message'))
    output=d.get('output')
    if isinstance(output,dict):
        collect(output.get('error'))
        collect(output.get('message'))
        collect(output.get('traceback'))
    if not parts:
        return 'Runpod reported a failed job but returned no diagnostic details. Check the request and worker logs before retrying.'
    detail='\n'.join(parts)
    for profile in ('standard','quality'):
        c=config(profile)
        if c['key']: detail=detail.replace(c['key'],'[redacted]')
    detail=re.sub(r'(?i)(bearer\s+)[^\s,;]+',r'\1[redacted]',detail)
    detail=re.sub(r'(?i)((?:api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*["\x27]?)[^\s,"\x27;]+',r'\1[redacted]',detail)
    detail=re.sub(r'(?i)https?://[^\s<>"\x27]+','[URL redacted]',detail)
    detail=re.sub(r'[A-Za-z0-9_+/=-]{100,}','[long value omitted]',detail)
    detail=' '.join(detail.split())
    if not detail:
        return 'Runpod returned an empty error. Check the request and worker logs before retrying.'
    # Traceback endings typically contain the actual exception.
    return 'Runpod diagnostic: '+(detail if len(detail)<=1200 else '…'+detail[-1200:])

def public_status(d):
    status=d.get('status','UNKNOWN')
    if status not in TERMINAL|{'IN_QUEUE','IN_PROGRESS'}: status='UNKNOWN'
    o=d.get('output')
    if status=='COMPLETED' and (not isinstance(o,dict) or not isinstance(o.get('video_b64'),str) or o.get('error')):
        status='FAILED'
    return {'status':status,'execution_ms':max(0,d.get('executionTime',0)) if type(d.get('executionTime')) in (int,float) else 0,
            'message':_worker_error(d) if status=='FAILED' else ''}

def _job_status(token):
    profile,jid=split_job(token)
    try:
        return public_status(route_api(profile,'status/'+jid))
    except CloudHTTPError as exc:
        if exc.code!=404: raise
        # A 404 can mean an expired job OR a bad endpoint. Only unlock when
        # read-only endpoint health independently confirms no pending work.
        try:
            h=route_api(profile,'health')
        except CloudError:
            raise CloudError('Saved job and endpoint health are unavailable. Verify the configured Runpod endpoint and API key. No new render was sent.') from None
        jobs=h.get('jobs')
        if not isinstance(jobs,dict) or any(type(jobs.get(k)) is not int or jobs[k]<0 for k in ('inQueue','inProgress')):
            raise CloudError('Runpod answered but queue health is unclear. Check its dashboard before retrying. No new render was sent.')
        if jobs['inQueue'] or jobs['inProgress'] or (ACTIVE==token and time.time()-ACTIVE_SINCE<60):
            raise CloudError('The saved job is missing but Runpod may still have work running. Check its Requests tab before retrying. No new render was sent.')
        return {'status':'FAILED','execution_ms':0,'message':'Previous job no longer exists or its results expired. Runpod endpoint is reachable and reports an empty queue. No new render was sent. Check the previous job in Runpod before starting another paid render.'}

def submit(d):
    global ACTIVE, ACTIVE_SINCE
    inp=validate(d)
    profile=d.get('profile','standard')
    with GATE:
        now=time.time(); SUBMISSIONS[:]=[t for t in SUBMISSIONS if now-t<3600]
        # Owner jobs are limited by active-render and charge-approval safeguards, not an hourly count.
        if ACTIVE:
            if ACTIVE=='uncertain': raise CloudError('Previous submission was uncertain. Review the GPU dashboard and restart the studio only after verifying it.')
            s=_job_status(ACTIVE)
            if s['status'] not in TERMINAL: raise CloudError('A render is already active. Finish or cancel it first.')
            ACTIVE=None
        SUBMISSIONS.append(now)
        ACTIVE='uncertain'
        ACTIVE_SINCE=now
        r=route_api(profile,'run','POST',{'input':inp,'policy':{'executionTimeout':QUALITY_TIMEOUT_MS if profile=='quality' else TIMEOUT_MS,'ttl':3600000}})
        jid=r.get('id','')
        if not isinstance(jid,str) or not ID.fullmatch(jid): raise CloudError('No valid job ID returned. Check the GPU dashboard before retrying.')
        ACTIVE=('quality~'+jid) if profile=='quality' else jid
        return {'id':ACTIVE,**public_status(r)}

def status(jid):
    split_job(jid)
    result=_job_status(jid)
    if result['status']=='FAILED': result['message']+=' Request ID: '+jid
    return result

def cancel(jid):
    profile,jid=split_job(jid)
    return public_status(route_api(profile,'cancel/'+jid,'POST',{}))

def download(jid):
    profile,jid=split_job(jid)
    r=route_api(profile,'status/'+jid)
    if public_status(r)['status']!='COMPLETED': raise CloudError('Video not ready or result expired.')
    if profile=='quality' and r['output'].get('model')!='Wan2.2-I2V-A14B': raise CloudError('Selected quality endpoint returned the wrong model. Check the worker deployment.')
    try:
        raw=base64.b64decode(r['output']['video_b64'],validate=True)
        if not 16<=len(raw)<=MAX_VIDEO or raw[4:8]!=b'ftyp': raise ValueError()
        return raw
    except (ValueError,KeyError,TypeError): raise CloudError('The worker did not return a valid MP4.') from None



