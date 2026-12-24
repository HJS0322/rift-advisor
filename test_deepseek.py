import base64,json,unittest,uuid
from unittest.mock import patch
import numpy as np
import cv2
import analysis_client as api
from app import Main,QApplication,QThreadPool

class TestDeepSeek(unittest.TestCase):
    def test_credential(self):
        with patch.object(api,"TARGET","RiftAdvisor/test-"+str(uuid.uuid4())):
            key="sk-"+str(uuid.uuid4())
            try:
                api.set_key(key)
                self.assertTrue(api.get_key()==key)
            finally: api.set_key("")
            with patch.dict("os.environ",{"DEEPSEEK_API_KEY":""}):
                self.assertFalse(api.get_key())

    @patch("analysis_client.http.client.HTTPSConnection")
    @patch("analysis_client.get_key",return_value="")
    def test_no_key(self,get,conn):
        with self.assertRaises(RuntimeError): api.analyze(None,"")
        conn.assert_not_called()

    @patch("analysis_client.http.client.HTTPSConnection")
    @patch("analysis_client.get_key",return_value="dummy")
    def test_send(self,get,conn):
        resp=conn.return_value.getresponse.return_value
        resp.status=200
        resp.read.return_value=json.dumps({"choices":[{"message":{"content":"选人建议"}}]}).encode()
        frame=np.zeros((100,200,3),np.uint8)
        self.assertEqual(api.analyze(frame,"选人"),"选人建议")
        self.assertEqual(conn.call_args.args[0],"api.deepseek.com")
        request=conn.return_value.request
        self.assertEqual(request.call_args.args[:2],("POST","/chat/completions"))
        body=json.loads(request.call_args.args[2])
        self.assertEqual(body["model"],"deepseek-flash")
        content=body["messages"][1]["content"]
        self.assertEqual(content[0]["text"],"选人")
        a=cv2.imdecode(np.frombuffer(base64.b64decode(content[1]["image_url"]["url"].split(",")[1]),np.uint8),1)
        self.assertTrue(np.array_equal(a,frame))
        for code in (401,402,429,503):
            resp.status=code
            with self.assertRaisesRegex(RuntimeError,str(code)): api.analyze(frame,"选人")
        self.assertEqual(request.call_count,5)

    @patch("app.get_key",return_value="dummy")
    @patch("app.analyze",return_value="【首选】测试英雄")
    def test_draft(self,fn,key):
        app=QApplication.instance() or QApplication([])
        w=Main(True)
        w.show()
        w.pool.setText("测试英雄")
        w.lane.setText("中路")
        w.frame=np.zeros((240,480,3),np.uint8)
        w.draft.click()
        w.send.click()
        QThreadPool.globalInstance().waitForDone(3000)
        app.processEvents()
        fn.assert_called_once()
        for field in ("中路","测试英雄","【备选】","【团战】","禁用"):
            self.assertIn(field,fn.call_args.args[1])
        self.assertIn("【选人】",w.output.toPlainText())
        w.send.click()
        QThreadPool.globalInstance().waitForDone(3000)
        app.processEvents()
        self.assertIn("【立即购买】",fn.call_args.args[1])
        self.assertIn("【首选】测试英雄",fn.call_args.args[1])
        self.assertEqual(len(w.history),2)
        w.reset()
        self.assertFalse(w.history)
        w.close()
