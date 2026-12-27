import base64, io, json, os, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import test_studio
import app, cloud_video

class CloudTests(unittest.TestCase):
    def setUp(self):
        self.owner=test_studio.StudioTests(); self.owner.setUp()
        self.env=patch.dict(os.environ,{'MK1_GPU_ENDPOINT_ID':'test-endpoint','MK1_GPU_API_KEY':'not-a-real-secret','MK1_GPU_HOURLY_USD':'1.2'})
        self.env.start(); self.addCleanup(self.env.stop)
        cloud_video.ACTIVE=None; cloud_video.SUBMISSIONS.clear()
        b=io.BytesIO(); Image.new('RGB',(320,180),'navy').save(b,'JPEG')
        self.data={'image':base64.b64encode(b.getvalue()).decode(),'prompt':'Person reaches out and picks up an object naturally.','seconds':3,'authorized':True,'approved':True,'hourly':1.2}
    def call(self,path,method='GET',data=None,csrf=True):
        raw=json.dumps(data).encode() if data is not None else b''
        env={'PATH_INFO':path,'REQUEST_METHOD':method,'CONTENT_LENGTH':str(len(raw)),'CONTENT_TYPE':'application/json',
             'HTTP_COOKIE':'; '.join(f'{k}={v}' for k,v in self.owner.cookies.items()),'wsgi.input':io.BytesIO(raw)}
        if csrf: env['HTTP_X_STUDIO_CSRF']=self.owner.cookies.get('studio_session','')
        result={}
        def start(status,headers): result.update(status=status,headers=headers)
        result['body']=b''.join(app.app(env,start));return result
    def test_private_config_and_sample(self):
        self.assertTrue(self.call('/cloud-video')['status'].startswith('401'))
        self.assertTrue(self.call('/cloud-video/config')['status'].startswith('401'))
        self.owner.login()
        self.assertIn(b'AI VIDEO',self.owner.request()['body'])
        self.assertIn(b'AI Video Studio',self.call('/cloud-video')['body'])
        r=self.call('/cloud-video/config'); self.assertEqual(json.loads(r['body'])['ready'],True)
        self.assertNotIn(b'not-a-real-secret',r['body'])
    def test_no_charge_without_consent_or_csrf(self):
        self.owner.login()
        with patch.object(cloud_video,'api') as api:
            self.assertTrue(self.call('/cloud-video/submit','POST',self.data,False)['status'].startswith('403'))
            for changed in ({'approved':False},{'authorized':False},{'hourly':0.1},{'seconds':15},{'image':'notbase64'}):
                self.assertTrue(self.call('/cloud-video/submit','POST',{**self.data,**changed})['status'].startswith('400'))
            api.assert_not_called()
    def test_disconnected_disabled(self):
        self.owner.login()
        with patch.dict(os.environ,{'MK1_GPU_API_KEY':''}), patch.object(cloud_video,'api') as api:
            self.assertFalse(json.loads(self.call('/cloud-video/config')['body'])['ready'])
            self.assertTrue(self.call('/cloud-video/submit','POST',self.data)['status'].startswith('400'))
            api.assert_not_called()
    def test_submit_status_cancel_and_video(self):
        self.owner.login()
        mp4=b'\0\0\0\x18ftypisom'+b'\0'*16
        with patch.object(cloud_video,'api',side_effect=[
            {'id':'job-1','status':'IN_QUEUE'},
            {'status':'IN_PROGRESS'},
            {'status':'CANCELLED'},
            {'status':'COMPLETED','executionTime':50000,'output':{'video_b64':base64.b64encode(mp4).decode()}}]) as api:
            self.assertEqual(json.loads(self.call('/cloud-video/submit','POST',self.data)['body'])['id'],'job-1')
            self.assertEqual(api.call_args.args[2]['policy']['executionTimeout'],900000)
            self.assertEqual(json.loads(self.call('/cloud-video/status/job-1')['body'])['status'],'IN_PROGRESS')
            self.assertEqual(json.loads(self.call('/cloud-video/cancel/job-1','POST',{})['body'])['status'],'CANCELLED')
            res=self.call('/cloud-video/download/job-1');self.assertEqual(res['body'],mp4)
            self.assertIn(('Content-Type','video/mp4'),res['headers'])
    def test_no_duplicate_active_or_uncertain_request(self):
        self.owner.login()
        with patch.object(cloud_video,'api',side_effect=[{'id':'job-1','status':'IN_QUEUE'},{'status':'IN_PROGRESS'}]) as api:
            self.assertTrue(self.call('/cloud-video/submit','POST',self.data)['status'].startswith('202'))
            self.assertTrue(self.call('/cloud-video/submit','POST',self.data)['status'].startswith('400'))
            self.assertEqual(api.call_count,2)
        cloud_video.ACTIVE='uncertain'
        with patch.object(cloud_video,'api') as api:
            self.assertTrue(self.call('/cloud-video/submit','POST',self.data)['status'].startswith('400'));api.assert_not_called()
    def test_complete_without_video_is_failure(self):
        self.assertEqual(cloud_video.public_status({'status':'COMPLETED','output':{'error':'broken'}})['status'],'FAILED')
    def test_health_is_private_and_read_only(self):
        with patch.object(cloud_video,'api') as api:
            self.assertTrue(self.call('/cloud-video/health')['status'].startswith('401'))
            api.assert_not_called()
        self.owner.login()
        with patch.object(cloud_video,'api',return_value={'jobs':{'inQueue':2,'inProgress':1}}) as api:
            r=self.call('/cloud-video/health')
            self.assertEqual(json.loads(r['body']),{'reachable':True,'queued':2,'running':1})
            api.assert_called_once_with('health')
        with patch.object(cloud_video,'api',return_value={}) as api:
            self.assertTrue(self.call('/cloud-video/health')['status'].startswith('400'))
            api.assert_called_once_with('health')
    def test_bad_id_not_forwarded(self):
        with patch.object(cloud_video,'api') as api:
            with self.assertRaises(cloud_video.CloudError): cloud_video.download('../bad')
            api.assert_not_called()

if __name__=='__main__':unittest.main()

