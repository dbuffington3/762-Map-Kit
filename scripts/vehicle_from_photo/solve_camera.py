"""Solves the photograph's camera from points picked on the truck; writes camera.json, which build_truck.py reads."""
import numpy as np, json
from scipy.optimize import least_squares
W,H=3459,1852
names=['f','cx','cy','cz','yaw','pitch','roll','L','zf','zr','xr','xf','xb','zbt','zbb','by','xg','ze','xgl','zgb','gw','xwt','zwt','wtw','xwb','zwb','wbw']
prior={'f':(5000,3000),'cx':(9,8),'cy':(10,8),'cz':(1.7,.5),'yaw':(-2.3,.8),'pitch':(0,.2),'roll':(0,.1),
 'L':(7.3,.4),'zf':(1.22,.12),'zr':(3.85,.2),'xr':(-5.0,.7),'xf':(1.9,.5),'xb':(3.0,.5),'zbt':(.95,.12),'zbb':(.5,.1),'by':(1.18,.06),
 'xg':(2.95,.4),'ze':(1.55,.15),'xgl':(3.0,.4),'zgb':(1.0,.12),'gw':(.55,.1),'xwt':(1.05,.4),'zwt':(2.75,.15),'wtw':(1.0,.07),
 'xwb':(1.45,.4),'zwb':(1.95,.15),'wbw':(1.08,.07)}
R=0.525
obs=[ # px, py, 3D as function, sigma
 (1477,242,lambda p:(0,1.275,p['zr']),12),(3364,357,lambda p:(-p['L'],1.275,p['zr']),12),
 (3367,1188,lambda p:(-p['L'],1.275,p['zf']),15),(1453,1202,lambda p:(0,1.275,p['zf']),15),
 (2699,1474,lambda p:(p['xr'],1.22,R),15),(2672,1649,lambda p:(p['xr'],1.22,0),18),
 (799,1504,lambda p:(p['xf'],1.2,R),25),(774,1700,lambda p:(p['xf'],1.2,0),25),
 (41,1336,lambda p:(p['xb'],-p['by'],p['zbt']),25),(45,1487,lambda p:(p['xb'],-p['by'],p['zbb']),25),
 (195,1136,lambda p:(p['xg'],0,p['ze']),15),(77,1334,lambda p:(p['xgl'],-p['gw'],p['zgb']),15),(347,1340,lambda p:(p['xgl'],p['gw'],p['zgb']),15),
 (560,706,lambda p:(p['xwt'],-p['wtw'],p['zwt']),12),(923,688,lambda p:(p['xwt'],p['wtw'],p['zwt']),12),
 (489,976,lambda p:(p['xwb'],-p['wbw'],p['zwb']),12),(878,989,lambda p:(p['xwb'],p['wbw'],p['zwb']),12),
]
def basis(yaw,pitch,roll):
    f=np.array([np.cos(pitch)*np.cos(yaw),np.cos(pitch)*np.sin(yaw),np.sin(pitch)])
    r=np.cross(f,[0,0,1.]); r/=np.linalg.norm(r); u=np.cross(r,f)
    c,s=np.cos(roll),np.sin(roll)
    return f, c*r+s*u, -s*r+c*u
def project(p,P):
    f,r,u=basis(p['yaw'],p['pitch'],p['roll']); d=np.asarray(P,float)-[p['cx'],p['cy'],p['cz']]
    z=d@f
    return np.stack([W/2+p['f']*(d@r)/z, H/2-p['f']*(d@u)/z],-1)
def res(x):
    p=dict(zip(names,x)); out=[]
    for px,py,fn,s in obs:
        q=project(p,fn(p)); out+=[(q[0]-px)/s,(q[1]-py)/s]
    out+=[(p[k]-prior[k][0])/prior[k][1] for k in names]
    return np.array(out)
if __name__=='__main__':
    sol=least_squares(res,[prior[k][0] for k in names],loss='soft_l1',f_scale=2)
    p=dict(zip(names,sol.x)); print({k:round(float(v),3) for k,v in p.items()})
    for px,py,fn,s in obs:
        q=project(p,fn(p)); print((px,py),'err',np.round(q-[px,py]).tolist())
    import os; json.dump(p, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'camera.json'), 'w'))
