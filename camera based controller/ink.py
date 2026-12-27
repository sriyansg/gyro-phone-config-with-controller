"""Secondary detector for ink-filled ID 0 markers. No reference photo required."""
import cv2 as cv
import numpy as np

bits = cv.aruco.generateImageMarker(cv.aruco.getPredefinedDictionary(cv.aruco.DICT_4X4_50),0,6)>0
masks = np.stack([np.rot90(bits,-k).ravel() for k in range(4)])
border = np.ones((6,6),bool)
border[1:-1,1:-1] = False
dest = np.float32([[4,4],[64,4],[64,64],[4,64]])

yy,xx = np.mgrid[:6,:6]-2.5
plane = np.column_stack([xx.ravel(),yy.ravel(),np.ones(36)])
fit_border = np.linalg.pinv(plane[border.ravel()])
rim_xy = np.array([[0,-3.3],[0,3.3],[-3.3,0],[3.3,0]])

def match(gray,p):
    patch = cv.warpPerspective(gray,cv.getPerspectiveTransform(p,dest),(69,69))
    cells = patch[4:64,4:64].reshape(6,10,6,10)[:,3:8,:,3:8].mean(axis=(1,3))
    dark = cells[border].mean()
    rim = np.array([patch[1,7:62],patch[67,7:62],patch[7:62,1],patch[7:62,67]]).mean(axis=1)
    result = decode(cells,rim,dark,p)
    if result is not None:
        return result
    # Estimate uneven lighting only from the known black perimeter.
    slope = (fit_border @ cells[border])[:2]
    if np.linalg.norm(slope)<2 or np.linalg.norm(slope)>32:
        return None
    corrected = cells-xx*slope[0]-yy*slope[1]
    return decode(corrected,rim-rim_xy@slope,dark,p)

def decode(cells,rim,dark,p):
    if rim.mean()-dark<10 or min(rim)-dark<3:
        return None
    values = cells.ravel()
    scores = masks @ values
    k = int(scores.argmax())
    white = values[masks[k]].mean()
    contrast = white-dark
    if contrast<18:
        return None
    # Every payload bit must agree. Allow minor bleed near cell boundaries.
    levels = (values-dark)/contrast
    errors = np.abs(levels-masks[k])
    if errors.max()>.62 or errors.mean()>.195:
        return None
    return np.roll(p,-k,axis=0)

def fallback(gray):
    h,w = gray.shape
    scale = min(1,1440/max(h,w))
    small = cv.resize(gray,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA) if scale<1 else gray
    blur = cv.GaussianBlur(small,(3,3),.8)
    bw = cv.compare(blur,cv.convertScaleAbs(cv.dilate(blur,np.ones((35,35),np.uint8)),alpha=.75),cv.CMP_LT)
    found = candidates(bw,small,scale)
    if found:
        return found
    bw = cv.adaptiveThreshold(blur,255,cv.ADAPTIVE_THRESH_MEAN_C,cv.THRESH_BINARY_INV,25,10)
    found = candidates(bw,small,scale)
    if found:
        return found
    # Compare against the local midtone, independent of exposure.
    kernel = np.ones((31,31),np.uint8)
    low = cv.erode(blur,kernel)
    high = cv.dilate(blur,kernel)
    mid = cv.addWeighted(low,.48,high,.52,0)
    bw = cv.compare(blur,mid,cv.CMP_LT)
    bw[cv.subtract(high,low)<18] = 0
    found = candidates(bw,small,scale,True)
    if found:
        return found
    bw = cv.compare(blur,cv.subtract(high,10),cv.CMP_LT)
    return candidates(bw,small,scale,True)

def candidates(bw,small,scale,refine=False):
    contours,_ = cv.findContours(bw,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)
    found = []
    for c in sorted(contours,key=cv.contourArea,reverse=True)[:48]:
        area = cv.contourArea(c)
        if area<240:
            break
        c = cv.convexHull(c,clockwise=True)
        q = cv.approxPolyDP(c,.04*cv.arcLength(c,True),True)
        if len(q)!=4 or not cv.isContourConvex(q) or cv.contourArea(q,oriented=True)>0:
            continue
        p = np.float32(q[::-1,0])
        lengths = np.linalg.norm(p-np.roll(p,1,axis=0),axis=1)
        if lengths.min()<15 or lengths.max()>3.5*lengths.min():
            continue
        result = match(small,p)
        if refine and 25<lengths.min() and lengths.max()<220:
            aligned = align(small,p)
            if aligned is not None:
                decoded = match(small,aligned)
                if decoded is not None:
                    result = decoded
        if refine and result is None:
            refined = cv.cornerSubPix(small,p.copy(),(5,5),(-1,-1),(3,12,.05))
            result = match(small,refined)
        if result is not None:
            if all(np.linalg.norm(old.mean(0)*scale-result.mean(0))>lengths.min()/2 for old in found):
                found.append(result/scale)
    return found



def align(gray,p):
    """Find the dark-to-paper transition along each side, avoiding rounded corners."""
    edge = np.roll(p,-1,axis=0)-p
    normal = edge[:,[1,0]]*np.float32([1,-1])
    normal /= np.linalg.norm(normal,axis=1)[:,None]
    along = np.linspace(.15,.85,13,dtype=np.float32)
    base = p[:,None,:]+edge[:,None,:]*along[None,:,None]
    offsets = np.arange(-8,9,dtype=np.float32)
    coords = base[:,:,None,:]+normal[:,None,None,:]*offsets[None,None,:,None]
    samples = cv.remap(gray,coords.reshape(-1,17,2),None,cv.INTER_LINEAR).astype(np.float32)
    grad = samples[:,4:]-samples[:,:-4]
    peak = grad.argmax(axis=1)
    if (grad.max(axis=1).reshape(4,13)>10).sum(axis=1).min()<8:
        return None
    shift = (peak.reshape(4,13)-6).astype(np.float32)
    # Robust slope and intercept for the edge normal displacements.
    slope = np.median((shift[:,7:]-shift[:,:6])/(along[7:]-along[:6]),axis=1)
    intercept = np.median(shift-slope[:,None]*along,axis=1)
    start = p+normal*intercept[:,None]
    vec = edge+normal*slope[:,None]
    n = vec[:,[1,0]]*np.float32([1,-1])
    lines = np.column_stack([n,-(n*start).sum(axis=1)])
    corners = np.cross(np.roll(lines,1,axis=0),lines)
    if min(abs(corners[:,2]))<1:
        return None
    q = corners[:,:2]/corners[:,2:]
    if np.linalg.norm(q-p,axis=1).max()<13:
        return q


