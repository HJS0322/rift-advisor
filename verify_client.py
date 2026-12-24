import cv2, numpy as np
from analysis_client import analyze
a=np.zeros((360,720,3),np.uint8)
cv2.putText(a,"RIFT 739",(80,200),cv2.FONT_HERSHEY_SIMPLEX,3,(245,245,255),6)
print(analyze(a,"这是本地客户端连通性测试，只返回图中三位数字。"))
