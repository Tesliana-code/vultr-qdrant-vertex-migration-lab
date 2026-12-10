from pathlib import Path
from xml.sax.saxutils import escape
import cairosvg
P=Path(__file__).parent
B='#0074cc'; D='#263747'; M='#58697a'; L='#d5dfe7'; F='#f4f7fa'; G='#18794e'; R='#b83d3d'
class Fig:
 def __init__(self,h,title,sub):
  self.h=h;self.a=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{h}" viewBox="0 0 1200 {h}"><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8 Z" fill="{B}"/></marker></defs><rect width="1200" height="{h}" fill="white"/>'];self.t(40,45,title,28,D,700);self.t(40,77,sub,17,M);self.line(40,96,1160,96,L)
 def t(self,x,y,s,size=19,color=D,weight=400,anchor='start',mono=False):self.a.append(f'<text x="{x}" y="{y}" font-family="{ "DejaVu Sans Mono" if mono else "DejaVu Sans"}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(s)}</text>')
 def box(self,x,y,w,h,fill='white',stroke=L,rx=5,dash=False):self.a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.6"'+(' stroke-dasharray="6 4"' if dash else '')+'/>')
 def line(self,x,y,X,Y,c=B,arrow=False,both=False):self.a.append(f'<path d="M{x} {y} L{X} {Y}" fill="none" stroke="{c}" stroke-width="1.8"'+(' marker-end="url(#arrow)"' if arrow else '')+(' marker-start="url(#arrow)"' if both else '')+'/>')
 def save(self,name):
  p=P/(name+'.svg');p.write_text(''.join(self.a)+'</svg>');cairosvg.svg2png(url=str(p),write_to=str(P/(name+'.png')),scale=1.5)
f=Fig(540,'Distributed Qdrant architecture','Vultr Kubernetes Engine · 3 workers · 6 logical shards · replication factor 2')
f.box(40,117,1120,340,F);f.t(60,144,'Kubernetes namespace: qdrant',16,M,700)
f.box(325,160,255,45,'white',B);f.t(452,188,'qdrant · ClusterIP',17,B,600,'middle');f.box(620,160,255,45,'white',B);f.t(747,188,'qdrant-headless · peer DNS',15,B,600,'middle')
f.line(452,205,452,225);f.line(220,225,980,225);f.line(747,205,747,225)
for i,sh in enumerate([[0,1,3,4],[1,2,4,5],[0,2,3,5]]):
 x=60+i*380;cx=x+160;f.line(cx,225,cx,250,B,True);f.box(x,250,320,185,'white',L);f.t(x+16,278,f'Worker {i+1} · qdrant-{i}',19,D,700)
 for j,s in enumerate(sh):
  xx=x+16+j*73;f.box(xx,298,65,37,'#eaf4fc',B);f.t(xx+32.5,322,f'S{s}',16,B,600,'middle')
 f.box(x+16,350,288,61,F,L);f.t(cx,376,'Persistent volume · 40 GiB',18,D,600,'middle');f.t(cx,397,'vultr-block-storage-hdd',14,M,400,'middle')
f.t(40,490,'Recorded placement: 12 active shard replicas, four per peer.',18,G,600);f.t(40,518,'Each logical shard (S0–S5) has copies on two distinct workers.',16,M);f.save('01-architecture')
f=Fig(530,'Secure Qdrant access','Ingress policy and application authentication are separate controls.')
f.box(40,125,300,110,F,L);f.t(60,155,'Allowed client pod',20,D,700);f.t(60,184,'qdrant-access=allowed',17,B,400,mono=True);f.t(60,210,'Same namespace',16,M)
f.box(40,280,300,90,F,L);f.t(60,313,'Other client pods',20,D,700);f.t(60,341,'No matching ingress rule',16,M)
f.box(470,120,690,270,'white',B);f.t(490,149,'namespace: qdrant',17,B,700);f.line(340,180,470,180,B,True);f.t(405,166,'6333 / 6334',15,B,600,'middle');f.line(340,325,430,325,R);f.t(445,332,'×',30,R,700,'middle');f.t(405,350,'Blocked',14,R,600,'middle')
for i in range(3):
 x=490+i*225;f.box(x,190,200,60,F,L);f.t(x+100,226,f'qdrant-{i}',20,D,700,'middle')
f.line(590,250,590,275);f.line(815,250,815,275);f.line(1040,250,1040,275);f.line(590,275,1040,275);f.t(815,307,'Peer-to-peer: TCP 6335 + 6333',19,B,700,'middle');f.t(815,334,'Cluster traffic + HTTPS recovery transfers',16,M,400,'middle');f.t(815,365,'TLS on REST, gRPC and peer transport',16,D,400,'middle')
for x,title,body in [(40,'Admin API key','Read and write'),(420,'Read-only API key','Read and query'),(800,'JWT RBAC','Collection-scoped credentials')]:
 f.box(x,420,360,75,F,L);f.t(x+16,450,title,19,D,700);f.t(x+16,477,body,16,M)
f.save('02-security')
f=Fig(560,'Vector and metadata migration','Synthetic Vertex AI-format fixture → deterministic Qdrant point')
f.box(40,120,535,335,F,L);f.box(625,120,535,335,F,L);f.t(60,151,'Source JSONL record',20,D,700);f.t(645,151,'Qdrant point (before upsert)',20,D,700)
left=['{','  "id": "doc-009",','  "embedding": [0,0,0.8,0.2,0,0,0,0],','  "restricts": [','    {"namespace":"category",','     "allow":["analytics"]},','    {"namespace":"visibility",','     "allow":["public"]}','  ],','  "numeric_restricts": [','    {"namespace":"year","value_int":2026}','  ]','}']
right=['{','  "id":','    "00408c55-93ee-5ab0-a1b5-670ed0453a54",','  "vector": [0,0,0.8,0.2,0,0,0,0],','  "payload": {','    "source_id": "doc-009",','    "category": "analytics",','    "visibility": "public",','    "year": 2026','  }','}']
for x,lines in [(60,left),(645,right)]:
 for i,s in enumerate(lines):f.t(x,181+i*19,s,14,D,400,mono=True)
f.line(581,283,619,283,B,True);f.t(40,487,'UUIDv5 preserves stable identity; original ID remains in the payload.',17,M);f.t(40,521,'Validated filter: analytics + public + year ≥ 2026 → doc-009',19,G,700);f.save('03-migration')
f=Fig(510,'Search availability during pod deletion','Local kind-vcd2105 validation · Qdrant v1.20.2 · 10 December 2026')
for i,title in enumerate(['Baseline','Pod deletion','Replacement Ready']):
 x=40+i*385;f.box(x,125,350,250,F,L);f.t(x+18,157,title,22,D,700)
 for j in range(3):
  off=i==1 and j==2;y=180+j*49;f.box(x+18,y,314,37,'white',R if off else L,dash=off);f.t(x+30,y+24,f'qdrant-{j}',17,D,600);f.t(x+315,y+24,'Deleted' if off else 'Ready',16,R if off else G,600,'end')
 f.t(x+18,350,['12 points · baseline top ID','Queries through qdrant-0','12 points · new pod UID'][i],15,M)
 if i<2:f.line(x+354,250,x+380,250,B,True)
f.box(40,398,1120,80,'#f1f8f4','#b9d9c7');f.t(64,429,'110 successful queries · 0 failures · stable top result: doc-001',22,G,700);f.t(64,455,'Totals cover the full test window; exact point count unchanged (12 → 12).',16,M);f.save('04-failover')
