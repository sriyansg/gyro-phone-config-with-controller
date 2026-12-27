"""Session-only appearance reference from the real camera at calibration."""
import cv2 as cv
import numpy as np
from ink import align, match, bits

class CenterReference:
    def __init__(self,gray,p):
        self.p=p.copy()
        self.center=p.mean(0)
        self.size=float(np.linalg.norm(p-np.roll(p,1,axis=0),axis=1).max())
        self.scale=72/self.size
        self.templates=[]
        # Store only marker pixels, at a bounded working resolution.
        for angle in (0,-10,10,-20,20):
            m=cv.getRotationMatrix2D(tuple(self.center.astype(float)),angle,self.scale)
            m[:,2]+=56-self.center
            q=cv.transform(p[None],m)[0]
            x,y,w,h=cv.boundingRect(q)
            m[:,2]-=[x,y]
            tile=cv.warpAffine(gray,m,(w,h))
            local=q-np.float32([x,y])
            mask=np.zeros(tile.shape,np.uint8)
            cv.fillConvexPoly(mask,np.int32(local),255)
            tile[mask==0]=int(tile[mask!=0].mean())
            self.templates.append((tile,local))
        self.ref=self.rectify(gray,p)

    @staticmethod
    def rectify(gray,p):
        target=np.float32([[0,0],[59,0],[59,59],[0,59]])
        return cv.warpPerspective(gray,cv.getPerspectiveTransform(p,target),(60,60))

    def verify(self,gray,p):
        # Independent check when the white margin is lost in glare.
        # Require both local pattern agreement and a close match to the
        # calibrated ink, with all 16 payload cells classified correctly.
        patch=self.rectify(gray,p)
        def norm(a):
            a=cv.GaussianBlur(a,(5,5),1).astype(np.float32)
            return a-cv.GaussianBlur(a,(21,21),5)
        r=norm(self.ref)[3:-3,3:-3]
        a=norm(patch)[3:-3,3:-3]
        if a.std()<5 or cv.matchTemplate(a,r,cv.TM_CCORR_NORMED)[0,0]<.78:
            return False
        cells=patch.reshape(6,10,6,10)[:,3:7,:,3:7].mean((1,3))
        # Fit a lighting slope and two ink levels.
        yy,xx=np.mgrid[:6,:6]
        model=np.column_stack([xx.ravel(),yy.ravel(),np.ones(36),bits.ravel()])
        coeff=np.linalg.lstsq(model,cells.ravel(),rcond=None)[0]
        if coeff[3]<20:
            return False
        err=np.abs(cells.ravel()-model@coeff)/coeff[3]
        if err.max()<.49 and err.mean()<.18:
            return True
        # A handmade cell may be consistently too dark even at calibration.
        # Accept that only for a close full-pattern and per-cell match.
        if cv.matchTemplate(a,r,cv.TM_CCORR_NORMED)[0,0]<.90:
            return False
        ref_cells=self.ref.reshape(6,10,6,10)[:,3:7,:,3:7].mean((1,3)).ravel()
        baseline=np.linalg.lstsq(model,ref_cells,rcond=None)[0]
        if baseline[3]<20:
            return False
        ref_delta=(ref_cells-model@baseline)/baseline[3]
        delta=(cells.ravel()-model@coeff)/coeff[3]
        diff=np.abs(delta-ref_delta)
        return diff.max()<.42 and diff.mean()<.13 and err.mean()<.21

    def search(self,gray):
        origin=np.maximum(0,np.int32(self.center-self.size*1.55))
        end=np.int32(self.center+self.size*1.55)
        roi=gray[origin[1]:end[1],origin[0]:end[0]]
        if not roi.size:
            return None
        small=cv.resize(roi,None,fx=self.scale,fy=self.scale,interpolation=cv.INTER_AREA)
        best=.48
        candidate=None
        for tile,local in self.templates:
            if any(a<b for a,b in zip(small.shape,tile.shape)):
                continue
            _,score,_,xy=cv.minMaxLoc(cv.matchTemplate(small,tile,cv.TM_CCOEFF_NORMED))
            if score>best:
                best=score
                candidate=(local+np.float32(xy))/self.scale+origin.astype(np.float32)
        if candidate is None:
            return None
        fitted=align(gray,candidate)
        if fitted is not None and cv.isContourConvex(fitted):
            decoded=match(gray,fitted)
            if decoded is not None and np.array_equal(decoded,fitted):
                return fitted
            if self.verify(gray,fitted):
                return fitted
        # Refine the translation and roll even without a visible outer rim.
        patch=self.rectify(gray,candidate)
        try:
            score,m=cv.findTransformECC(self.ref,patch,np.eye(2,3,dtype=np.float32),
                cv.MOTION_AFFINE,(3,15,.001))
        except cv.error:
            return None
        if score<.8 or not .75<np.linalg.det(m[:,:2])<1.3:
            return None
        square=np.float32([[0,0],[59,0],[59,59],[0,59]])
        q=cv.perspectiveTransform(cv.transform(square[None],m),cv.getPerspectiveTransform(square,candidate))[0]
        if self.verify(gray,q):
            return q
