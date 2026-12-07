"""Hitung timing subtitle dari naskah + audio VO (tanpa ASR).
Metode: deteksi jeda dengan ffmpeg silencedetect, bagi naskah jadi frasa, lalu
alokasikan waktu bicara sebanding jumlah karakter dan tempelkan batas frasa ke jeda terdekat.
Pakai: python make_timing.py naskah.txt vo.mp3 timing.json"""
import re, sys, json, subprocess
txt, mp3, out = sys.argv[1:4]
dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",mp3]))
log = subprocess.run(["ffmpeg","-hide_banner","-i",mp3,"-af","silencedetect=noise=-32dB:d=0.28","-f","null","-"],capture_output=True,text=True).stderr
st=[float(x) for x in re.findall(r"silence_start: ([\d.]+)",log)]
du=[float(x) for x in re.findall(r"silence_duration: ([\d.]+)",log)]
sil=[(s,s+d) for s,d in zip(st,du)]
# frasa: pisah di titik/koma/elipsis, tapi koma desimal (4,84) dilindungi
phr=[]
def split_long(p,limit=44):
    if len(p)<=limit: return [p]
    ws=p.split(); best=min(range(1,len(ws)),key=lambda i:abs(len(" ".join(ws[:i]))-len(p)/2))
    return split_long(" ".join(ws[:best]),limit)+split_long(" ".join(ws[best:]),limit)
for line in open(txt,encoding="utf8").read().splitlines():
    line=line.strip()
    if not line: continue
    line=re.sub(r"(\d),(\d)",lambda m:m.group(1)+"\u2063"+m.group(2),line).replace("...","\u2026")
    for p in re.findall(r"[^,.\u2026]+[,.\u2026]*\s*", line):
        p=p.strip().replace("\u2026","...").replace("\u2063",",")
        if p: phr.extend(split_long(p))
merged=[]
for p in phr:
    if merged and len(merged[-1])<14 and len(merged[-1])+len(p)<48: merged[-1]+=" "+p
    else: merged.append(p)
phr=merged
# peta waktu bicara: waktu "bicara efektif" -> waktu nyata
segs=[]; t=0.0
for a,b in sil:
    if a>t: segs.append((t,a))
    t=b
if t<dur: segs.append((t,dur))
total=sum(b-a for a,b in segs)
def real(x):  # x detik bicara efektif -> detik audio
    for a,b in segs:
        if x<=b-a: return a+x
        x-=b-a
    return segs[-1][1]
w=[len(re.sub(r"\W","",p)) for p in phr]; W=sum(w)
bounds=[0.0]; c=0
for k in range(len(phr)-1):
    c+=w[k]; r=real(c/W*total)
    cand=[(abs((a+b)/2-r),(a+b)/2) for a,b in sil if abs((a+b)/2-r)<0.8]
    bounds.append(min(cand)[1] if cand else r)
bounds.append(dur)
for i in range(1,len(bounds)):          # jaga urutan
    bounds[i]=max(bounds[i],bounds[i-1]+0.4)
items=[{"text":p,"start":round(bounds[i],3),"end":round(bounds[i+1],3)} for i,p in enumerate(phr)]
json.dump({"duration":dur,"silences":sil,"cues":items},open(out,"w"),ensure_ascii=False,indent=1)
for it in items: print("%6.2f-%6.2f  %s"%(it["start"],it["end"],it["text"]))
