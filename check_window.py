import os,sys,time
from PySide6.QtWidgets import QApplication,QLabel
from PySide6.QtCore import QTimer
from vision import Stream
app=QApplication([])
w=QLabel("测试画面")
w.setStyleSheet("background:#114499;color:white")
w.resize(720,360)
w.show()
frames=[]
def start():
    global stream
    stream=Stream(int(w.winId()),os.getpid(),{"checks_per_second":3},{},lambda a,*rest:frames.append((a.shape,a[0,0].tolist(),a[-1,-1].tolist())) if a is not None else None)
QTimer.singleShot(200,start)
QTimer.singleShot(1300,lambda:w.resize(840,400))
QTimer.singleShot(2200,lambda:w.setText("缩放"))
QTimer.singleShot(3200,app.quit)
app.exec()
print(frames[:2],frames[-2:])
stream.stop()
assert len(frames)>1
