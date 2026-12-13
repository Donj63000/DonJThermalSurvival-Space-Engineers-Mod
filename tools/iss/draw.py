from layout import *
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3,landscape
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from html import escape
import re
for style,font in [('r','segoeui'),('b','segoeuib'),('l','segoeuil'),('m','consola'),('mb','consolab')]:
    fm.registerFont(TTFont(style,'C:/Windows/Fonts/'+font+'.ttf'))
W,H=landscape(A3)
ink='#102B40';teal='#047A78';steel='#486277';pale='#E9F0F2';white='#FFFFFF'
orange='#F3A54B';night='#0B2335';mist='#B1CDD9';lime='#6FDFCE';grid='#D4E1E6'
cv=canvas.Canvas(str(OUT/'ISS-plan-A3.pdf'),pagesize=(W,H),pageCompression=1)
cv.setTitle('ISS  /  Station habitable  /  Space Engineers')
cv.setAuthor('Étude de conception • Space Engineers')
def color(s):return HexColor(s)
def tint(a,b,f):return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-f)+int(b[i:i+2],16)*f):02x}' for i in [1,3,5])
def style(fill,stroke,w):
    if fill: cv.setFillColor(color(fill))
    if stroke: cv.setStrokeColor(color(stroke));cv.setLineWidth(w)
def box2(x,y,w,h,fill,stroke=None,r=0,sw=1):
    style(fill,stroke,sw)
    cv.roundRect(x,H-y-h,w,h,r,fill=int(bool(fill)),stroke=int(bool(stroke)))
def ln(x,y,xx,yy,c=ink,w=1):
    cv.setStrokeColor(color(c));cv.setLineWidth(w);cv.line(x,H-y,xx,H-yy)
def dot(x,y,r,c,stroke=None,sw=1):
    style(c,stroke,sw);cv.circle(x,H-y,r,fill=int(bool(c)),stroke=int(bool(stroke)))
def measure(s,z,sf='r'):return fm.stringWidth(str(s),sf,z)
def txt(x,y,s,z=12,c=ink,f='r',align='l',limit=None):
    s=str(s)
    if limit:z=min(z,limit/max(.1,measure(s,z,f))*z)
    cv.setFillColor(color(c));cv.setFont(f,z)
    a=x-({'c':.5,'r':1,'l':0}[align])*measure(s,z,f)
    assert a>=-1 and a+measure(s,z,f)<W+1,(s,a,y)
    cv.drawString(a,H-y,s)
def wrap(x,y,s,width,z=12,c=steel,f='r',step=None):
    words=s.split();lines=[];a=''
    for w in words:
        if measure(a+' '+w,z,f)>width and a:lines.append(a);a=''
        a=(a+' '+w).strip()
    if a:lines.append(a)
    for i,a in enumerate(lines):txt(x,y+i*(step or z*1.35),a,z,c,f)
    return y+len(lines)*(step or z*1.35)
def badge(x,y,k,s=20):
    box2(x,y,s,s,C[M[k]['kind']],r=4)
    txt(x+s/2,y+s*.72,k,s*.63,white,'mb','c')
def header(n,part,title,sub,nightmode=False):
    global pg,dark
    pg=n;dark=nightmode
    cv.bookmarkPage('plan'+str(n));cv.addOutlineEntry(title,'plan'+str(n),0)
    box2(0,0,W,H,night if dark else '#F8FAFA')
    txt(42,34,'ISS   /   SPACE ENGINEERS      •      '+part.upper(),11,lime if dark else teal,'mb')
    txt(W-42,34,'PLAN    %02d   /   14'%n,11,mist if dark else steel,'mb','r')
    txt(41,76,title,34,white if dark else ink,'b',limit=1100)
    txt(43,103,sub,13,mist if dark else steel,limit=1100)
def finish(note):
    ln(42,794,W-42,794,'#35566B' if dark else grid,1)
    txt(42,815,note,10,mist if dark else steel,limit=900)
    txt(W-42,815,'A3   /   12.12.2026    +    R02',10,lime if dark else teal,'mb','r')
    cv.showPage()
def sect(x,y,title,w=375):
    txt(x,y,title,15,teal,'b',limit=w)
    ln(x,y+9,x+w,y+9,grid)
def blurb(x,y,title,body,w,z=12):
    txt(x,y,title,14,ink,'b',limit=w)
    return wrap(x,y+20,body,w,z,steel)
def bullets(x,y,rows,w,step=58):
    for i,(l,r) in enumerate(rows):
        yy=y+i*step
        txt(x,yy,l,13,ink,'b',limit=w)
        end=wrap(x,yy+18,r,w,11.6,steel,step=15)
        assert end<=yy+step+2,(l,end-yy)
def gridbox(x,y,w,h,s=16,dark=False):
    box2(x,y,w,h,'#0E2A3E' if dark else '#EFF5F6')
    for axis in (0,1):
        for j in range(1,math.ceil((h if axis else w)/s)):
            args=(x,y+j*s,x+w,y+j*s) if axis else (x+j*s,y,x+j*s,y+h)
            ln(*args,('#19394D' if j%5 else '#204257') if dark else ('#E1EBEF' if j%5 else '#D6E4E9'),.5)
def dim(x,y,xx,yy,t,c=teal):
    ln(x,y,xx,yy,c,.7)
    for a,b in [(x,y),(xx,yy)]:
        if xx!=x:ln(a,b-4,a,b+4,c,.8)
        else:ln(a-4,b,a+4,b,c,.8)
    if xx==x:
        cv.saveState();cv.translate(x-6,H-(y+yy)/2);cv.rotate(90)
        cv.setFont('mb',11);cv.setFillColor(color(c));cv.drawCentredString(0,0,t);cv.restoreState()
    else:txt((x+xx)/2,y-5,t,11,c,'mb','c')
def coord(m):
    return [f'{a}…{b}' for a,b in zip(m['lo'],m['hi'])]
# Projections orthogonales. Les numéros d'axe reprennent l'ordre X, Y, Z.
class View:
    def __init__(self,x,y,u,a=0,b=1):self.x=x;self.y=y;self.u=u;self.a=a;self.b=b
    def xy(self,p):return self.x+p[self.a]*self.u,self.y-p[self.b]*self.u
    def bounds(self,l,h):
        x,y=self.xy(l);xx,yy=self.xy(h);u=self.u
        return x-u/2,yy-u/2,xx-x+u,y-yy+u
    def rect(self,l,h,col,stroke=None,r=0,sw=.8):box2(*self.bounds(l,h),col,stroke,r,sw)
    def hood(self,k,detail=False,code=True):
        m=M[k];u=self.u;c=C[m['kind']]
        x,y,w,h=self.bounds(m['lo'],m['hi'])
        a='XYZ'.index(m['axis']);hor=a==self.a
        if detail:
            box2(x+.4,y+.4,w-.8,h-.8,tint(c,white,.78),c,min(1.0*u,11),1.1)
            box2(x+u,y+u,w-2*u,h-2*u,white,None,3)
            for i in range(1,round(w/u)):ln(x+i*u,y,x+i*u,y+h,tint(c,white,.81),.45)
            for j in range(1,round(h/u)):ln(x,y+j*u,x+w,y+j*u,tint(c,white,.81),.45)
            for pos in m['doors']:
                axis=next(i for i in range(3) if pos[i] in (m['lo'][i],m['hi'][i]))
                px,py=self.xy(pos)
                if axis in [self.a,self.b]:
                    box2(px-u*.47,py-u*.47,u*.94,u*.94,'#E7F5F2')
                    if pos==m.get('entry'):
                        if axis==self.a:ln(px,py-u*.44,px,py+u*.44,teal,3)
                        else:ln(px-u*.44,py,px+u*.44,py,teal,3)
                else:
                    dot(px,py,u*.32,orange,white)
            if code:badge(x+2,y+2,k,min(u*.92,21))
        else:
            c=tint(c,white,.20)
            box2(x+.25,y+.25,w-.5,h-.5,c,'#A9C6D4',min(w,h)*.23,.7)
            for t in (0.18,.79):
                if hor:box2(x+t*w,y+1,max(1,w*.04),h-2,'#B2CFD9')
                else:box2(x+1,y+h*t,w-2,max(1,h*.04),'#B2CFD9')
            if hor:ln(x+1,y+h*.32,x+w-1,y+h*.32,white,.8)
            else:ln(x+w*.32,y+1,x+w*.32,y+h-1,white,.8)
            if code:txt(x+w/2,y+h/2+3.6,k,10,white,'mb','c')
    def item(self,p,col,code=''):
        x,y=self.xy(p);u=self.u
        box2(x-.42*u,y-.42*u,.84*u,.84*u,col,r=2)
        if code:txt(x,y+.21*u,code,u*.55,white,'mb','c',u*.75)
    def link(self,pts,col,w):
        for a,b in zip(pts,pts[1:]):ln(*self.xy(a),*self.xy(b),col,w)
    def ext(self,e):
        t=e['type'];u=self.u;x,y,w,h=self.bounds(e['lo'],e['hi'])
        if t=='Voilure':
            st=e['lo'][1]>0
            for j in (0,7):
                xx=x+j*u
                box2(xx,y,6*u,h,'#254B73','#7EAAD4',1,.65)
                inner=(j==0)==(e['lo'][0]>0)
                if inner:box2(xx,y+h/2 if st else y,6*u,h/2,'#137B88')
                for i in range(1,6):ln(xx+i*u,y,xx+i*u,y+h,'#6094BA',.4)
                for i in range(1,20):ln(xx,y+i*2*u,xx+6*u,y+i*2*u,'#94BAD2' if i%2==0 else '#6790AD',.45)
                ln(xx+u*3,y,xx+u*3,y+h,'#D6A561',.9)
            box2(x+u*6.28,y,u*.44,h,'#E7AC61')
        elif t=='Radiateur':
            box2(x,y,w,h,'#C8D9DF','#7894A4',1)
            for j in range(1,8):ln(x,y+h*j/8,x+w,y+h*j/8,'#668994',.85)
            ln(x+w/2,y,x+w/2,y+h,'#9EB4BF',1)
        elif t=='Solaire russe':
            box2(x,y,w,h,'#2E5B8C','#70A7C9',1)
            for j in range(1,round(w/(u*2))):ln(x+j*u*2,y,x+j*u*2,y+h,'#ACCADD',.6)
            ln(x,y+h/2,x+w,y+h/2,orange,.7)
        elif t=='Treillis':
            box2(x,y,w,h,'#36546C','#C4D8E0',0,.75)
            for j in range(0,round(w/u),3):
                a=x+j*u;b=min(a+3*u,x+w)
                ln(a,y,b,y+h,'#A1B5BD',.7);ln(a,y+h,b,y,'#A1B5BD',.7)
            ln(x,y+h/2,x+w,y+h/2,'#708D9D',1)
        else:
            box2(x,y,w,h,'#B28B53' if t=='Porte-charge' else '#849DAC','#BCD5DA',1,.8)
            if t=='Plateforme de Kibō':
                for i in range(3):
                    for j in range(2):box2(x+(i*4+.4)*u,y+(j*4+.7)*u,3*u,3*u,'#D7E5E8' if (i+j)%2 else '#4B6F85',r=1)
def labels(x,y,keys,w=405,step=49):
    for j,k in enumerate(keys):
        m=M[k];yy=y+j*step;badge(x,yy,k,22)
        txt(x+32,yy+12,m['name'],13.3,ink,'b',limit=w-125)
        txt(x+w,yy+12,str(m['length'])+' bl. / '+m['axis'],10.5,steel,'m','r')
        txt(x+32,yy+30,m['role'],11.5,steel,limit=w-35)
def key(x,y):
    for col,name in [(teal,'Porte'),(orange,'Autre axe'),(C['vie'],'Lit'),(C['sas'],'Appareil')]:
        dot(x+4,y-4,4,col);txt(x+14,y,name,10.6,steel);x+=measure(name,10.6)+33

