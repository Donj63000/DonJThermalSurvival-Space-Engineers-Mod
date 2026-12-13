from layout import *
from pathlib import Path
src=Path('base.html').read_text(encoding="utf-8-sig")+Path('scene.html').read_text(encoding="utf-8-sig")
payload=dict(survie=support,modules=M,jonctions=sorted(ducts),liaisons=doors,equipements=nodes,colors=C,labels=N,issues=outer,connecteurs=ports,vitres=glass,exterieur=X,bras=arms,panneaux=panels)
(OUT/'ISS-atlas.html').write_text(src.replace('__DATA__',json.dumps(payload,ensure_ascii=False,separators=(',',':'))),encoding='utf-8')

