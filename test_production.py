import base64, io, json, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
import test_studio
import app, production

class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.owner=test_studio.StudioTests();self.owner.setUp()
    def send(self,path,data,csrf=True):
        raw=json.dumps(data).encode()
        session=self.owner.cookies.get('studio_session','')
        env={'PATH_INFO':path,'REQUEST_METHOD':'POST','CONTENT_LENGTH':str(len(raw)),'CONTENT_TYPE':'application/json','HTTP_COOKIE':'studio_session='+session,'HTTP_X_STUDIO_CSRF':session if csrf else 'bad','wsgi.input':io.BytesIO(raw)}
        out={}
        def start(s,h):out.update(status=s,headers=h)
        out['body']=b''.join(app.app(env,start));return out
    def test_private(self):
        self.assertTrue(self.send('/production/prompt',{})['status'].startswith('401'))
        self.owner.login()
        self.assertTrue(self.send('/production/prompt',{},False)['status'].startswith('403'))
        for path in ('/editor','/library'):
            self.assertTrue(self.owner.request(path)['status'].startswith('200'))
    def test_prompt(self):
        self.owner.login()
        with patch.object(production,'api',return_value={'output':[{'type':'message','content':[{'type':'output_text','text':'The hand crosses the display.'}]}]}) as mock:
            r=self.send('/production/prompt',{'idea':'Reach out','mode':'popout','seconds':5})
            self.assertEqual(json.loads(r['body'])['text'],'The hand crosses the display.')
            self.assertIn(b'crosses the screen plane',mock.call_args.args[2])
    def test_transcribe(self):
        self.owner.login()
        with patch.object(production,'api',return_value={'text':'Spin the logo'}):
            r=self.send('/production/transcribe',{'mime':'audio/webm;codecs=opus','audio':base64.b64encode(b'mock').decode()})
            self.assertEqual(json.loads(r['body'])['text'],'Spin the logo')
    def test_real_mux(self):
        exe=production.ffmpeg()
        with tempfile.TemporaryDirectory() as d:
            v=Path(d)/'v.mp4';a=Path(d)/'a.wav';o=Path(d)/'combined.mp4'
            subprocess.run([exe,'-loglevel','error','-f','lavfi','-i','color=blue:s=160x120:d=1','-c:v','libx264','-y',str(v)],check=True)
            subprocess.run([exe,'-loglevel','error','-f','lavfi','-i','sine=frequency=440:duration=2','-y',str(a)],check=True)
            self.owner.login()
            data={k:base64.b64encode(p.read_bytes()).decode() for k,p in [('video',v),('audio',a)]}
            for timing,n in [('extend',2),('video',1)]:
                r=self.send('/production/assemble',dict(data,timing=timing));self.assertTrue(r['status'].startswith('200'),r['body'][:100])
                o.write_bytes(r['body']);self.assertAlmostEqual(production.duration(exe,o,'Video'),n,delta=.15);self.assertAlmostEqual(production.duration(exe,o,'Audio'),n,delta=.15)
    def test_invalid_media(self):
        self.owner.login();self.assertTrue(self.send('/production/assemble',{'video':'!','audio':'!'})['status'].startswith('400'))
