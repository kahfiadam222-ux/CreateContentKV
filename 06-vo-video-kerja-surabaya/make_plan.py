"""Buat rencana shot (frame) untuk build_cinematic_scene.py dari panjang VO. Pakai: python make_plan.py plan.json"""
import json, sys
FPS=30; VO=70.191; OUTRO=3.0
# (kamera, mulai detik, kamera asli yang di-clone). Potongan dipasang di batas kalimat VO.
CUTS=[("CAM_01_ESTABLISHING",0.0,None),("CAM_02_HERO_LOW",3.61,None),("CAM_03_ORBIT_LEFT",10.19,None),
      ("CAM_05_GROUP_HIGH",16.38,None),("CAM_04_ORBIT_RIGHT",24.23,None),
      ("CAM_06_ESTABLISHING_B",28.94,"CAM_01_ESTABLISHING"),("CAM_07_GROUP_HIGH_B",38.12,"CAM_05_GROUP_HIGH"),
      ("CAM_08_HERO_LOW_B",44.97,"CAM_02_HERO_LOW"),("CAM_09_ORBIT_LEFT_B",56.08,"CAM_03_ORBIT_LEFT"),
      ("CAM_10_ORBIT_RIGHT_B",66.13,"CAM_04_ORBIT_RIGHT"),("CAM_11_OUTRO_HIGH",VO,"CAM_05_GROUP_HIGH")]
end=VO+OUTRO; fend=round(end*FPS)
shots=[]
for i,(n,t0,b) in enumerate(CUTS):
    t1=CUTS[i+1][1] if i+1<len(CUTS) else end
    f0=round(t0*FPS)+1; f1=(round(t1*FPS) if i+1<len(CUTS) else fend)
    shots.append([n,f0,f1]+([b] if b else []))
json.dump({"fend":fend,"shots":shots},open(sys.argv[1],"w"),indent=1); print(fend,"frames",end,"s"); print(shots)
