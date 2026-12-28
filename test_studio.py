import io, unittest, os
from unittest.mock import patch
from urllib.parse import urlencode
from http.cookies import SimpleCookie
os.environ['STUDIO_ADMIN_PASSWORD']='a-test-only-long-password'
os.environ['OPENAI_API_KEY']='dummy-test-key-not-real'
import app

class StudioTests(unittest.TestCase):
    def setUp(self):
        app.FAILURES.clear(); app.GENERATIONS.clear(); app.SAMPLE_REQUESTS.clear(); app.SAMPLE_CACHE.clear(); self.cookies={}
    def request(self,path='/',method='GET',data=None):
        raw=urlencode(data or {}).encode(); env={'PATH_INFO':path,'REQUEST_METHOD':method,'CONTENT_LENGTH':str(len(raw)),'CONTENT_TYPE':'application/x-www-form-urlencoded','HTTP_COOKIE':'; '.join(f'{k}={v}' for k,v in self.cookies.items()),'wsgi.input':io.BytesIO(raw)}
        result={}
        def start(status,headers): result.update(status=status,headers=headers)
        body=b''.join(app.app(env,start)); result['body']=body
        for k,v in result['headers']:
            if k=='Set-Cookie':
                c=SimpleCookie(); c.load(v)
                for key,m in c.items(): self.cookies[key]=m.value
        return result
    def login(self):
        self.request(); r=self.request('/login','POST',{'csrf':self.cookies['studio_login'],'password':app.PASSWORD}); self.assertTrue(r['status'].startswith('303'))
    def generate(self,**kw):
        d={'csrf':self.cookies.get('studio_session',''),'product':'LEADZ','engine':'realtime','script':'Hi, this is Meredith from Master Key One.','tone':'Warm'}; d.update(kw); return self.request('/generate','POST',d)
    def test_private(self):
        r=self.request(); self.assertIn(b'Studio sign in',r['body']); self.assertNotIn(b'dummy-test-key',r['body']); self.assertTrue(self.generate()['status'].startswith('401'))
    def test_login_csrf(self):
        self.request(); self.assertTrue(self.request('/login','POST',{'password':app.PASSWORD})['status'].startswith('403'))
    def test_wrong_password(self):
        self.request(); self.assertTrue(self.request('/login','POST',{'csrf':self.cookies['studio_login'],'password':'wrong'})['status'].startswith('401'))
    def test_dashboard(self):
        self.login(); r=self.request(); self.assertIn(b'rows="15"></textarea>',r['body']); self.assertNotIn(b'Load LEADZ tutorial',r['body']); self.assertNotIn(app.KEY.encode(),r['body'])
    def test_generate_csrf(self):
        self.login(); self.assertTrue(self.generate(csrf='wrong')['status'].startswith('403'))
    def test_invalid_parameters(self):
        self.login(); self.assertTrue(self.generate(script='x'*3501)['status'].startswith('400')); self.assertTrue(self.generate(engine='other')['status'].startswith('400'))
    def test_realtime_audio(self):
        self.login()
        with patch.object(app,'realtime_speech',return_value=b'ID3mock') as mock:
            r=self.generate(); self.assertEqual(r['body'],b'ID3mock'); self.assertIn(('Content-Type','audio/mpeg'),r['headers']); mock.assert_called_once()
    def test_legacy_audio(self):
        self.login()
        with patch.object(app,'legacy_speech',return_value=b'ID3mock') as mock:
            self.assertTrue(self.generate(engine='legacy')['status'].startswith('200')); mock.assert_called_once()
    def test_provider_error_sanitized(self):
        self.login()
        with patch.object(app,'realtime_speech',side_effect=Exception(app.KEY)):
            r=self.generate(); self.assertTrue(r['status'].startswith('502')); self.assertNotIn(app.KEY.encode(),r['body'])
    def test_no_key(self):
        self.login()
        with patch.object(app,'KEY',''): self.assertTrue(self.generate()['status'].startswith('503'))
    def test_rate_limit(self):
        self.login(); app.GENERATIONS[:]=[app.time.time()]*10
        with patch.object(app,'realtime_speech') as mock:
            self.assertTrue(self.generate()['status'].startswith('429')); mock.assert_not_called()
    def test_logout(self):
        self.login(); self.request('/logout','POST',{'csrf':self.cookies['studio_session']}); self.assertTrue(self.generate()['status'].startswith('401'))
    def test_no_password_fails_closed(self):
        with patch.object(app,'PASSWORD',''): self.assertTrue(self.request()['status'].startswith('503'))
    def sample(self, **kw):
        d={'csrf':self.cookies.get('studio_session',''),'engine':'realtime','voice':'sage'}; d.update(kw)
        return self.request('/voice-sample','POST',d)
    def test_voice_groups(self):
        self.login(); body=self.request()['body']
        for label in (b'Female-sounding',b'Male-sounding',b'Neutral-sounding',b'Listen to sample'):
            self.assertIn(label,body)
        self.assertEqual(len(app.VOICES),10)
    def test_voice_selection_for_each_engine(self):
        self.login()
        for engine,voice,func in [('legacy','coral','legacy_speech'),('realtime','cedar','realtime_speech')]:
            with patch.object(app,func,return_value=b'ID3mock') as mock:
                self.assertTrue(self.generate(engine=engine,voice=voice)['status'].startswith('200'))
                self.assertEqual(mock.call_args.args[2],voice)
    def test_voice_invalid_and_default(self):
        self.login()
        with patch.object(app,'realtime_speech',return_value=b'ID3mock') as mock:
            self.assertTrue(self.generate(voice='wrong')['status'].startswith('400'))
            mock.assert_not_called()
            self.generate()
            self.assertEqual(mock.call_args.args[2],'sage')
    def test_voice_sample_security(self):
        self.assertTrue(self.sample()['status'].startswith('401'))
        self.login()
        with patch.object(app,'realtime_speech') as mock:
            self.assertTrue(self.sample(csrf='wrong')['status'].startswith('403'))
            self.assertTrue(self.sample(voice='unknown')['status'].startswith('400'))
            self.assertTrue(self.sample(engine='unknown')['status'].startswith('400'))
            mock.assert_not_called()
    def test_sample_same_engine_and_cached(self):
        self.login()
        with patch.object(app,'realtime_speech',return_value=b'ID3mock') as mock:
            for _ in range(2):
                r=self.sample(voice='marin',script='IGNORE THIS')
                self.assertEqual(r['body'],b'ID3mock')
                self.assertIn(('Content-Type','audio/mpeg'),r['headers'])
            mock.assert_called_once_with(app.SAMPLE_SCRIPT,app.SAMPLE_TONE,'marin')
            self.assertEqual(app.GENERATIONS,[])
        with patch.object(app,'legacy_speech',return_value=b'ID3legacy') as mock:
            r=self.sample(voice='marin',engine='legacy')
            self.assertEqual(r['body'],b'ID3legacy')
            mock.assert_called_once_with(app.SAMPLE_SCRIPT,app.SAMPLE_TONE,'marin')
    def test_sample_rate_and_provider_failure(self):
        self.login()
        app.SAMPLE_REQUESTS[:]=[app.time.time()]*20
        with patch.object(app,'realtime_speech') as mock:
            self.assertTrue(self.sample()['status'].startswith('429'))
            mock.assert_not_called()
        app.SAMPLE_REQUESTS.clear()
        with patch.object(app,'realtime_speech',side_effect=Exception(app.KEY)):
            r=self.sample()
            self.assertTrue(r['status'].startswith('502'))
            self.assertNotIn(app.KEY.encode(),r['body'])
            self.assertEqual(app.SAMPLE_CACHE,{})
    def test_realtime_mock_wire(self):
        import json,base64,sys,types,shutil
        from unittest.mock import MagicMock
        exe=shutil.which("ffmpeg")
        if not exe: self.skipTest("FFmpeg not installed for mock wire test")
        websocket=types.SimpleNamespace(create_connection=MagicMock())
        imageio=types.SimpleNamespace(get_ffmpeg_exe=lambda:exe)
        ws=MagicMock(); ws.recv.side_effect=[json.dumps({'type':'session.updated'}),json.dumps({'type':'response.output_audio.delta','delta':base64.b64encode(b'\0\0'*2400).decode()}),json.dumps({'type':'response.done','response':{'status':'completed'}})]
        with patch.dict(sys.modules,{'websocket':websocket,'imageio_ffmpeg':imageio}), patch.object(websocket,'create_connection',return_value=ws):
            audio=app.realtime_speech('A test.','Warm','cedar'); self.assertTrue(audio.startswith(b'ID3') or audio.startswith(b'\xff')); self.assertEqual(json.loads(ws.send.call_args_list[0].args[0])['session']['audio']['output']['voice'],'cedar'); ws.close.assert_called_once()
if __name__=='__main__': unittest.main()

