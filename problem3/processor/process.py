import sys, os, json, time, re
from html.parser import HTMLParser

if len(sys.argv) != 2:
    print("Usage: process.py <shared_dir>")
    sys.exit(1)

shared = sys.argv[1]
raw_dir = os.path.join(shared, "raw")
proc_dir = os.path.join(shared, "processed")
status_dir = os.path.join(shared, "status")
os.makedirs(proc_dir, exist_ok=True)

# wait for fetcher.done
for _ in range(600):
    if os.path.exists(os.path.join(status_dir, "fetcher.done")):
        break
    time.sleep(1)
else:
    sys.exit("Timeout waiting for fetcher.done")

class Stripper(HTMLParser):
    def __init__(self): super().__init__(); self.text=[]
    def handle_data(self,d): self.text.append(d)
    def get(self): return " ".join(self.text)

summary={"docs":0,"total_words":0}
for fname in os.listdir(raw_dir):
    path=os.path.join(raw_dir,fname)
    with open(path,"r",errors="ignore") as f:
        data=f.read()
    s=Stripper(); s.feed(data); text=s.get()
    words=re.findall(r"\w+",text)
    out={"filename":fname,"words":len(words)}
    with open(os.path.join(proc_dir,fname+".json"),"w") as f: json.dump(out,f)
    summary["docs"]+=1; summary["total_words"]+=len(words)

with open(os.path.join(proc_dir,"summary.json"),"w") as f: json.dump(summary,f,indent=2)
open(os.path.join(status_dir,"processor.done"),"w").close()