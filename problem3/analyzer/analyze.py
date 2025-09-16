import sys, os, json, time, collections

if len(sys.argv)!=2:
    print("Usage: analyze.py <shared_dir>")
    sys.exit(1)

shared=sys.argv[1]
proc_dir=os.path.join(shared,"processed")
out_dir=os.path.join(shared,"output")
status_dir=os.path.join(shared,"status")
os.makedirs(out_dir,exist_ok=True)

# wait for processor.done
for _ in range(600):
    if os.path.exists(os.path.join(status_dir,"processor.done")):
        break
    time.sleep(1)
else:
    sys.exit("Timeout waiting for processor.done")

all_words=[]
for fname in os.listdir(proc_dir):
    if not fname.endswith(".json"): continue
    with open(os.path.join(proc_dir,fname)) as f:
        data=json.load(f)
    if "words" in data: all_words.append(data["words"])

report={
    "docs": len(all_words),
    "avg_words": sum(all_words)/len(all_words) if all_words else 0,
    "max_words": max(all_words) if all_words else 0,
    "min_words": min(all_words) if all_words else 0,
}
with open(os.path.join(out_dir,"report.json"),"w") as f: json.dump(report,f,indent=2)
print("Analyzer finished OK")