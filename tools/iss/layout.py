from model import *
# Équipement extérieur en pose fixe. Pour les ajours et les bras, il s'agit de réservations.
X=[];ext={}
def addpart(n,kind,lo,hi):
    for p in box(lo,hi):
        assert p not in owner and p not in ext,(n,p,ext.get(p))
        ext[p]=n
    X.append(dict(id=n,type=kind,lo=lo,hi=hi))
def part(n,t,x0,x1,y0,y1,z0,z1):
    addpart(n,t,(x0,y0,z0),(x1,y1,z1))
def mirrored(n,k,a,b,c,d,e,f):
    part('P'+n,k,-b,-a,c,d,e,f);part('S'+n,k,a,b,c,d,e,f)
part('Z1','Treillis',-2,2,-2,2,3,6)
part('SEL','Selle',-1,1,7,9,3,6)
part('S0','Treillis',-7,7,7,9,7,9)
for code,a,b in [('1',8,22),('3',23,27),('4',28,38),('5',39,42),('6',43,52)]:
    mirrored(code,'Treillis',a,b,7,9,7,9)
mirrored('EXT','Chape',53,54,7,9,8,8)
for i,x in enumerate((9,14,19)):
    mirrored('R'+str(i+1),'Radiateur',x,x+3,-17,6,8,8)
# Les panneaux 4 × 2 × 1 sont couchés en X ou Y. Les iROSA sont une différenciation visuelle.
panels=[]
for x in (-54,-36,36,54):
    for y0,y1 in [(-33,6),(10,49)]:
        group=('P' if x<0 else 'S')+('6' if abs(x)==54 else '4')+(' AV' if y0>0 else ' AR')
        part(group,'Voilure',x-6,x+6,y0,y1,8,8)
        for dx in (-6,-4,-2,1,3,5):
            for y in range(y0,y1+1,4):panels.append((x+dx,y,8,2,4,group))
for code,a,b,y,z in [('ZV',3,16,-32,0),('NA',3,14,-25,-12)]:
    mirrored(code,'Solaire russe',a,b,y,y+3,z,z)
    for x0 in (-b,a):
        for x in range(x0,x0+b-a+1,2):panels.append((x,y,z,2,4,('P' if x0<0 else 'S')+code))
part('EF','Plateforme de Kibō',-27,-16,14,22,-1,0)
part('MBS','Transporteur',2,5,7,9,10,10)
part('AMS','Spectromètre',12,15,7,9,10,12)
for side,xc in [('P',-1),('S',1)]:
    for itn,a in enumerate((16,24)):
        l,h=sorted([xc*a,xc*(a+3)])
        part(side+'ELC'+str(itn+1),'Porte-charge',l,h,10,13,7,8)
for n,(k,p,s) in enumerate(ports,1):
    addpart('A'+str(n),'Accostage '+k,p,p)
bats=[(x,8,8) for x in [-13,-12,-11,-10,-5,-4,-3,-2,10,11,12,13]]
arms={'Canadarm2':[(3,8,11),(3,8,15),(3,17,15),(8,17,15),(8,17,14)],'JEMRMS':[(-14,18,3),(-14,18,5),(-22,18,5),(-22,18,4)],'ERA':[(3,-23,-5),(6,-23,-5),(6,-19,-5),(6,-19,-10)]}
for name,pts in arms.items():
    claimed=set()
    for a,b in zip(pts,pts[1:]):
        assert sum(u!=v for u,v in zip(a,b))==1
        claimed.update(box([min(a,b) for a,b in zip(a,b)],[max(a,b) for a,b in zip(a,b)]))
    for p in claimed:
        assert p not in owner and p not in ext
        ext[p]=name
filled=set()
for x,y,z,w,h,g in panels:
    for p in box((x,y,z),(x+w-1,y+h-1,z)):
        assert p not in filled and ext[p]==g
        filled.add(p)
assert len(panels)==506
assert all(ext[b] in ('P1','S0','S1') for b in bats)
assert len(flood((0,0,0),set(owner)|set(ext)))==len(owner)+len(ext)
assert len(flood(next(iter(ducts)),ducts))==len(ducts)
assert len(doors)==21 and len(outer)==7
def table(file,rows):
    with (OUT/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f,delimiter=';').writerows(rows)
import airflow, sys
support = airflow.design(sys.modules[__name__])


def export():
    airflow.export(sys.modules[__name__], support)
    data=dict(revision='R02',survie=support,unite_m=2.5,ordre='X tribord, Y avant, Z zénith. Bornes incluses. Origine Unity.',modules=M,equipements=nodes,liaisons=doors,issues=outer,connecteurs=ports,vitres=glass,jonctions=sorted(ducts),batteries=bats,exterieur=X,bras=arms,panneaux=panels)
    (OUT/'ISS-coordonnees.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    table('ISS-modules',[['Code','Module','Axe','X min','Y min','Z min','X max','Y max','Z max','Parent','Porte X Y Z','Ouverture parent X Y Z','Évent X Y Z','Jonction X Y Z','Équipement','Chemin depuis Unity']]+[[k,m['name'],m['axis'],*m['lo'],*m['hi'],m['parent'],xyz(m.get('entry',[])),xyz(m.get('cut',[])),xyz(m['vent']),xyz(m['tap']),m['room'],' > '.join(m['walk'])] for k,m in M.items()])
    table('ISS-implantation',[['Zone','Objet ou réservation','X min','Y min','Z min','X max','Y max','Z max']]+[[k,o['item'],*o['pos'],*[u+v-1 for u,v in zip(o['pos'],o['size'])]] for k,li in nodes.items() for o in li]+[[t,'Porte depuis '+s,*p,*p] for s,t,cut,p,d in doors]+[[s,'Porte extérieure',*p,*p] for s,p in outer.items()]+[[owner[p],'Jonction étanche',*p,*p] for p in sorted(ducts)]+[['V','Baie',*p,*p] for p in glass]+[[ext[p],'Batterie',*p,*p] for p in bats]+[[g,'Panneau solaire',x,y,z,x+w-1,y+h-1,z] for x,y,z,w,h,g in panels]+[[e['id'],e['type'],*e['lo'],*e['hi']] for e in X]+[[n,'Point bras '+str(i),*p,*p] for n,li in arms.items() for i,p in enumerate(li)])

if __name__ == '__main__':
    export()
