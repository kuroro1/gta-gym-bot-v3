"""Gym minigame v2. Re-detects rings after every Space."""
import ctypes,time,logging,threading,sys
from collections import deque
import cv2,dxcam,numpy as np,pydirectinput
REF=(1920,1080); ROI=(650,450,1300,1050); CENTER=(960,772)
VK_TOGGLE,VK_EXIT=0xDD,0x7A; FPS=240; LATENCY=.045; COOLDOWN=31
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.FileHandler('gym_bot_v3.log',encoding='utf-8'),logging.StreamHandler(sys.stdout)])
u=ctypes.windll.user32;pydirectinput.PAUSE=0;pydirectinput.FAILSAFE=False
SW,SH=u.GetSystemMetrics(0),u.GetSystemMetrics(1); sx,sy=SW/REF[0],SH/REF[1]
x1,y1,x2,y2=[round(v*s) for v,s in ((ROI[0],sx),(ROI[1],sy),(ROI[2],sx),(ROI[3],sy))]
cx,cy=CENTER[0]*sx-x1,CENTER[1]*sy-y1
ang=np.arange(360)*np.pi/180; ca,sa=np.cos(ang)[:,None],np.sin(ang)[:,None]
cam=dxcam.create(output_color='BGR'); enabled=threading.Event()
def down(k):return bool(u.GetAsyncKeyState(k)&0x8000)
def hotkeys():
 prev=False
 while not down(VK_EXIT):
  cur=down(VK_TOGGLE)
  if cur and not prev:
   enabled.clear() if enabled.is_set() else enabled.set();logging.info('Цикл %s','включён' if enabled.is_set() else 'пауза')
  prev=cur;time.sleep(.025)
def radial(mask,rs):
 xx=np.rint(cx+ca*rs).astype(int);yy=np.rint(cy+sa*rs).astype(int)
 ok=(xx>=0)&(yy>=0)&(xx<mask.shape[1])&(yy<mask.shape[0])
 return (mask[np.clip(yy,0,mask.shape[0]-1),np.clip(xx,0,mask.shape[1]-1)]&ok).sum(axis=0)
def groups(ix):return [g for g in np.split(ix,np.where(np.diff(ix)>2)[0]+1) if len(g)>=3]
def detect():
 f=cam.get_latest_frame()
 if f is None:return None
 im=f[y1:y2,x1:x2];h=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
 gm=cv2.inRange(h,np.array((35,130,120)),np.array((95,255,255)))>0
 gr=np.arange(25,190); prof=radial(gm,gr); bands=groups(np.flatnonzero(prof>360*.28))
 if not bands:return None
 b=max(bands,key=lambda g:g[-1]); target=float((gr[b[0]]+gr[b[-1]])/2)
 wm=(h[:,:,2]>185)&(h[:,:,1]<90);wr=np.arange(20,240);wh=radial(wm,wr);i=int(wh.argmax())
 white=float(wr[i]) if wh[i]>=360*.24 else None
 return target,white
def wait(sec):
 end=time.monotonic()+sec
 while enabled.is_set() and not down(VK_EXIT) and time.monotonic()<end:time.sleep(.03)
def acquire(old_target=None,old_white=None):
 vals=[];end=time.monotonic()+4
 while enabled.is_set() and not down(VK_EXIT) and time.monotonic()<end:
  d=detect()
  if d and d[1] is not None:
   fresh=(old_target is None or abs(d[0]-old_target)>3 or (old_white is not None and d[1]>old_white+12))
   if fresh:vals.append(d[0])
   else:vals.clear()
  if len(vals)>=7:return float(np.median(vals[-7:]))
  time.sleep(.001)
 return None
def done():
 # Scan bottom notification for green success badge/text.
 a,b,c,d=[round(v*s) for v,s in ((650,sx),(970,sy),(1250,sx),(1070,sy))];end=time.monotonic()+12
 while enabled.is_set() and not down(VK_EXIT) and time.monotonic()<end:
  f=cam.get_latest_frame()
  if f is not None:
   h=cv2.cvtColor(f[b:d,a:c],cv2.COLOR_BGR2HSV)
   if cv2.countNonZero(cv2.inRange(h,np.array((35,100,100)),np.array((95,255,255))))>45:break
  time.sleep(.02)
 logging.info('Начинаю кулдаун 31 сек');wait(COOLDOWN)
def exercise():
 logging.info('E');pydirectinput.press('e');target=acquire()
 if target is None:logging.info('Пара не найдена');wait(1);return
 logging.info('Цель: центр обода %.1f px',target)
 samples=deque(maxlen=7);empty=None;missed=False
 while enabled.is_set() and not down(VK_EXIT):
  now=time.perf_counter();z=detect()
  if z is None:
   empty=empty or now
   if now-empty>6:logging.info('Раунд окончен');done();return
   time.sleep(.001);continue
  empty=None;_,white=z
  if white is None:time.sleep(.001);continue
  samples.append((now,white))
  if len(samples)<4:time.sleep(.001);continue
  ts=np.array([p[0] for p in samples]);rs=np.array([p[1] for p in samples]);speed=max(0.,-float(np.polyfit(ts-ts.mean(),rs,1)[0]))
  ttc=(white-target)/speed if speed>8 else 99
  if ttc<=LATENCY:
   pydirectinput.keyDown('space');time.sleep(.025);pydirectinput.keyUp('space')
   logging.info('Space %s white=%.1f target=%.1f speed=%.1f ttc=%.3f','ПОЗДНО' if ttc<0 else 'по прогнозу',white,target,speed,ttc)
   # Every Space produces a new target and speed whether prior hit succeeded or failed.
   samples.clear();missed=False;old_target=target;old_white=white;time.sleep(.06);target=acquire(old_target,old_white)
   if target is None:logging.info('Жду новую пару');continue
   logging.info('Новая пара после Space: цель %.1f px',target)
  elif ttc<0 and not missed:
   # A missed crossing is reported, but don't treat the same pair as a new stage.
   missed=True;logging.info('Белое кольцо прошло цель; ожидаю переход/закрытие интерфейса')
  time.sleep(.001)
def main():
 cam.start(target_fps=FPS,video_mode=True);threading.Thread(target=hotkeys,daemon=True).start()
 logging.info('GTA Gym Bot v3 %dx%d; ] старт/пауза, F11 выход',SW,SH)
 try:
  while not down(VK_EXIT):
   if enabled.is_set():exercise()
   else:time.sleep(.04)
 finally:cam.stop()
if __name__=='__main__':main()


