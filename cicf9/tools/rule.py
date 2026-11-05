# Column rule = x with the longest continuous vertical dark run in the middle third.
import sys; sys.path.insert(0,'tools'); from geom import norm
import numpy as np
from scipy.ndimage import minimum_filter1d
def rule_x(a):
    H,W=a.shape; a0,a1=int(W*.33),int(W*.67)
    # thicken horizontally by 3px to survive slight skew
    d=minimum_filter1d(a[:,a0:a1],7,axis=1)<185
    best=(0,None,None,None)
    for j in range(d.shape[1]):
        col=d[:,j]; 
        if not col.any(): continue
        # longest run allowing 15px gaps
        idx=np.where(col)[0]; gaps=np.diff(idx)>15
        starts=np.r_[0,np.where(gaps)[0]+1]; ends=np.r_[np.where(gaps)[0],len(idx)-1]
        L=idx[ends]-idx[starts]; k=int(np.argmax(L))
        if L[k]>best[0]: best=(int(L[k]),a0+j,int(idx[starts[k]]),int(idx[ends[k]]))
    return best
if __name__=='__main__':
    for n in map(int,sys.argv[1:]):
        a=norm(n); print(n,a.shape[1],rule_x(a))
