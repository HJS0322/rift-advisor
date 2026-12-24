import unittest, json
from unittest.mock import patch
from app import Main,QApplication,QThreadPool,Qt,read,cv2,np
from vision import Detector,features

class TestApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.a=np.zeros((400,800,3),np.uint8)
        for i in range(5):
            for j in range(2):
                cv2.putText(cls.a,"TEST 1234",(10+400*j,50+75*i),0,1.6,(255,240,110),3)
    def test_panel(self):
        d=Detector(json.loads(read("config.example.json")))
        a=self.a
        sample={"panel":[features(a,(0,0,1,1))[1]],"other":[]}
        self.assertEqual([d.feed(a,sample,t)[1] for t in (0,.33,.67,2,20)],[False,False,True,False,False])
        b=np.zeros_like(a)
        for t in [21,22]: self.assertFalse(d.feed(b,sample,t)[1])
        for t in [23,24]: self.assertFalse(d.feed(a,sample,t)[1])
        c=a.copy()
        cv2.rectangle(c,(200,30),(360,85),(130,130,130),-1)
        for t in [25,26,27]: triggered=d.feed(c,sample,t)[1]
        self.assertTrue(triggered or d.shot>=25)
        sample["other"]=sample["panel"]
        self.assertFalse(d.feed(a,sample,100)[1])
    @patch("app.get_key",return_value="dummy")
    def test_flow(self,_):
        w=Main(True)
        w.show()
        w.hero.setText("测试英雄")
        self.assertIn("我的英雄：测试英雄",w.prompt())
        with patch("app.analyze",return_value="【立即购买】测试") as fn:
            w.received(0,self.a.transpose(1,0,2).copy(),0,False,"竖屏")
            w.submit()
            fn.assert_not_called()
            w.received(0,self.a,0,False,"横屏")
            fn.assert_not_called()
            w.submit()
            w.submit()
            QThreadPool.globalInstance().waitForDone(2000)
            self.app.processEvents()
            fn.assert_called_once()
            self.assertEqual(len(w.history),1)
            w.reset()
            self.assertFalse(w.history)
            self.assertIsNone(w.shot)
        w.close()
    def test_negatives(self):
        d=Detector(json.loads(read("config.example.json")))
        sample={"panel":[features(self.a,(0,0,1,1))[1]],"other":[]}
        from devices import ROOT
        for file in ROOT.glob("samples/*.jpg"):
            img=cv2.imdecode(np.frombuffer(file.read_bytes(),np.uint8),1)
            if img is None: continue
            for i in range(4):
                score,trigger=d.feed(img,sample,i)
                self.assertFalse(trigger)
            print(file.name, img.shape, round(score,2))

if __name__=="__main__": unittest.main()

