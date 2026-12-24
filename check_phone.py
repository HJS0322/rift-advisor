from app import *
app=QApplication([])
app.setStyleSheet(STYLE)
w=Main()
w.show()
def check():
    print(w.phone.text(),w.state.text(),w.note.text(),list(w.keys),flush=True)
    if w.proc: print("pid",w.proc.pid,flush=True)
    if w.frame is not None: print(w.frame.shape,flush=True)
    if w.stream: print("window",w.stream.hwnd,flush=True)
    w.close()
QTimer.singleShot(7500,check)
app.exec()
