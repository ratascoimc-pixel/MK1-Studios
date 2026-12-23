import base64, io, json, os, unittest
from PIL import Image
from unittest.mock import patch
from test_studio import StudioTests
import app, popup

def example():
    img=Image.new('RGB',(240,240),'#1b7d99'); b=io.BytesIO(); img.save(b,'PNG')
    return {'image':'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode(),'brand':'A1 Advertising & Designs','headline':'Break Out of the Ordinary','website':'A1AdvertisingDesigns.com','color':'#ff8b29','shape':'square','effect':'screen','duration':5,'direction':''}

class PopupTests(StudioTests):
    def json_request(self,path,data):
        raw=json.dumps(data).encode();env={'PATH_INFO':path,'REQUEST_METHOD':'POST','CONTENT_LENGTH':str(len(raw)),'CONTENT_TYPE':'application/json','HTTP_COOKIE':'; '.join(f'{k}={v}' for k,v in self.cookies.items()),'wsgi.input':io.BytesIO(raw)}
        result={}
        def start(status,headers):result.update(status=status,headers=headers)
        result['body']=b''.join(app.app(env,start));return result
    def test_pop_private(self):
        self.assertTrue(self.request('/pop-out')['status'].startswith('401'));self.assertTrue(self.json_request('/pop-out/render',example())['status'].startswith('401'))
    def test_pop_dashboard(self):
        self.login();self.assertIn(b'POP-OUT STUDIO',self.request()['body']);self.assertIn(b'Save current frame as PNG',self.request('/pop-out')['body'])
    def test_pop_csrf(self):
        self.login();self.assertTrue(self.json_request('/pop-out/render',example())['status'].startswith('403'))
    def test_pop_invalid(self):
        self.login();d=example();d.update(csrf=self.cookies['studio_session'],duration=99);self.assertTrue(self.json_request('/pop-out/render',d)['status'].startswith('400'))
    def test_pop_video(self):
        self.login();d=example();d.update(csrf=self.cookies['studio_session'])
        with patch.object(popup,'local_video',return_value=b'mockmp4'):
            res=self.json_request('/pop-out/render',d);self.assertEqual(res['body'],b'mockmp4');self.assertIn(('Content-Type','video/mp4'),res['headers'])
    def test_pop_provider_requires_consent(self):
        self.login();d=example();d.update(csrf=self.cookies['studio_session'])
        with patch.object(popup,'configured',return_value=True),patch.object(popup,'start_ai') as fn:
            self.assertTrue(self.json_request('/pop-out/ai',d)['status'].startswith('400'));fn.assert_not_called()
    def test_pop_provider_mock(self):
        self.login();d=example();d.update(csrf=self.cookies['studio_session'],authorized=True,paid=True)
        with patch.object(popup,'configured',return_value=True),patch.object(popup,'start_ai',return_value='test-task'):
            self.assertTrue(self.json_request('/pop-out/ai',d)['status'].startswith('202'))
        with patch.object(popup,'status_ai',return_value={'status':'SUCCEEDED','url':'https://example.com/test.mp4'}):
            self.assertIn(b'SUCCEEDED',self.request('/pop-out/job/test-task')['body'])
        self.assertTrue(self.request('/pop-out/job/other')['status'].startswith('404'))
