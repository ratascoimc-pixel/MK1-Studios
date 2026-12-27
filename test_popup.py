"""Regression checks for the retired legacy video routes."""
import unittest
from unittest.mock import patch
import test_studio
import app, cloud_video

class RetiredPopupTests(unittest.TestCase):
    def setUp(self):
        self.owner = test_studio.StudioTests()
        self.owner.setUp()

    def test_private_legacy_routes(self):
        self.assertTrue(self.owner.request('/pop-out')['status'].startswith('401'))
        self.assertTrue(self.owner.request('/pop-out/render','POST')['status'].startswith('401'))

    def test_only_one_video_workspace(self):
        self.owner.login()
        for path in ('/', '/cloud-video'):
            r=self.owner.request(path)
            self.assertIn(b'AI VIDEO',r['body'])
            self.assertNotIn(b'href="/pop-out"',r['body'])
        self.assertIn(b'Check GPU connection (no render)',self.owner.request('/cloud-video')['body'])

    def test_bookmarks_redirect_without_render(self):
        self.owner.login()
        with patch.object(cloud_video,'api') as api:
            for path in ('/pop-out','/pop-out/'):
                r=self.owner.request(path)
                self.assertTrue(r['status'].startswith('303'))
                self.assertIn(('Location','/cloud-video'),r['headers'])
            api.assert_not_called()

    def test_old_requests_fail_without_render(self):
        self.owner.login()
        with patch.object(cloud_video,'api') as api:
            for path,method in (('/pop-out/render','POST'),('/pop-out/ai','POST'),('/pop-out/job/old','GET')):
                self.assertTrue(self.owner.request(path,method)['status'].startswith('410'))
            api.assert_not_called()

if __name__=='__main__': unittest.main()
