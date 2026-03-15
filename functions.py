from asyncio.windows_events import NULL
import numpy as np
import matplotlib.pyplot as plt
#from collections import OrderedDict 
import cv2
import math
from scipy.spatial import Delaunay

def plot_simple_map(x, y, lim, clr, x_stacja, y_stacja):
    x_lim = [np.min(x), np.max(x)]
    y_lim = [np.min(y), np.max(y)]

    if x_lim[0] < lim[0][0]: lim[0][0] = x_lim[0]
    if x_lim[1] > lim[0][1]: lim[0][1] = x_lim[1]
    if y_lim[0] < lim[1][0]: lim[1][0] = y_lim[0]
    if y_lim[1] > lim[1][1]: lim[1][1] = y_lim[1]

    plt.ion()
    plt.figure(3)
    plt.plot(x, y, '.', color=clr, markersize=1)
    if x_stacja != NULL:
        plt.plot(x_stacja, y_stacja, '*', color='green', markersize=4)
   # plt.xlim(lim[0])
   # plt.ylim(lim[1])
    plt.ylabel('y')
    plt.xlabel('x')
    plt.grid('True')
    plt.draw()
    plt.pause(0.01)
    plt.clf()
    plt.figure(2)
    plt.clf()
    plt.figure(1)
    plt.clf()
    return lim


def plot_2d_map(x, y, lim, clr, static_map=[], rot_map=[]):
    x_lim = [np.min(x), np.max(x)]
    y_lim = [np.min(y), np.max(y)]

    if x_lim[0] < lim[0][0]: lim[0][0] = x_lim[0]
    if x_lim[1] > lim[0][1]: lim[0][1] = x_lim[1]
    if y_lim[0] < lim[1][0]: lim[1][0] = y_lim[0]
    if y_lim[1] > lim[1][1]: lim[1][1] = y_lim[1]

    plt.ion()
    if len(static_map) > 0:
        plt.plot(static_map[:, 0], static_map[:, 1], color='grey')
    plt.plot(x, y, 'o', color=clr, markersize=4)
    if len(rot_map) > 0:
        plt.plot(rot_map[0, :], rot_map[1, :], 'bx')
    plt.xlim(lim[0])
    plt.ylim(lim[1])
    plt.ylabel('y')
    plt.xlabel('x')
    plt.grid('True')
    plt.draw()
    plt.pause(0.0001)
    plt.clf()

    return lim


def rigit_trf(A, B):
    n = len(A)
    A = A.T
    B = B.T

    centroid_A = np.mean(A, axis=1)
    centroid_B = np.mean(B, axis=1)

    # ensure centroids are 3x1
    centroid_A = centroid_A.reshape(-1, 1)
    centroid_B = centroid_B.reshape(-1, 1)

    # subtract mean
    Am = A - centroid_A
    Bm = B - centroid_B

    H = Am @ np.transpose(Bm)

    # sanity check
    # if linalg.matrix_rank(H) < 3:
    #    raise ValueError("rank of H = {}, expecting 3".format(linalg.matrix_rank(H)))

    # find rotation
    U, S, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T

    # special reflection case
    if np.linalg.det(R) < 0:
        print("det(R) < R, reflection detected!, correcting for it ...")
        Vt[2, :] *= -1
        R = Vt.T @ U.T

    t = -R @ centroid_A + centroid_B

    # Compare the recovered R and t with the original
    B2 = (R @ A) + t

    # Find the root mean squared error
    err = B2 - B
    err = err * err
    err = np.sum(err)
    rmse = np.sqrt(err / n)

    return R, t, rmse, B2

def zmiana_na_img(x,y):

    xx=[]
    yy=[]
    for i in range(len(x)):
        if abs(x[i])<=3000 and abs(y[i])<=3000:
            xx.append(x[i])
            yy.append(y[i])

    granice=[3000,-3000,0,0]
    for i in range(4):
        xx.append(granice[i])
        yy.append(granice[-i-1])

    x=(np.array(xx)*1000)
    y=(np.array(yy)*1000)
    #x=np.around(x)
    #x=x.astype(int)
    #y=np.around(y)
    #y=y.astype(int)

    odleglosci_xx=[-544,1092,-562,2019,370,1107]
    odleglosci_xx=[0,0,1000,0,0,1000]
    odleglosci=np.array(odleglosci_xx)
    odleglosci=(odleglosci*1000)

    plt.ion()

    xmin=x.min()
    xmax=x.max()
    ymin=y.min()
    ymax=y.max()

    #ymax=8250*1000
    #ymin=-8250*1000
    #xmax=8250*1000
    #ymin=-8250*1000

    
 
    ile_pikseli=500
    shape = (ile_pikseli, ile_pikseli)
    img = np.zeros(shape, dtype=np.uint8)

    x_skala=[]
    y_skala=[]    
    odleglosci_skala=[]
    for i in x:
        x_skala.append((i-xmin)*(ile_pikseli-1-0)/(xmax-xmin)+0)
    for i in y:
        y_skala.append((i-ymin)*(ile_pikseli-1-0)/(ymax-ymin)+0)
    for i in range (len(odleglosci)):
        if (i % 2) == 0:
            odleglosci_skala.append((odleglosci[i]-xmin)*(ile_pikseli-1-0)/(xmax-xmin)+0)
        else:
            odleglosci_skala.append((odleglosci[i]-ymin)*(ile_pikseli-1-0)/(ymax-ymin)+0)
        

    x_skala=np.around(x_skala)
    x_skala=x_skala.astype(int)
    y_skala=np.around(y_skala)
    y_skala=y_skala.astype(int)

    for i in range(0, len(x_skala)):
            img[y_skala[i],x_skala[i]]=1
    

   
    
    
    nb_components, output, stats, centroids = cv2.connectedComponentsWithStats(img, connectivity=8)
    sizes = stats[1:, -1]
    nb_components = nb_components - 1
    selected_centroids=[]
        # your answer image
    img2 = np.zeros(shape, dtype=np.uint8)
    
        # for every component in the image, you keep it only if it's above min_size
    for i in range(0, nb_components):
        if sizes[i] < 30 and sizes[i] > 15 or 0:
            x_lim = [stats[i+1,0], stats[i+1,0]+stats[i+1,2]]
            y_lim = [stats[i+1,1]+stats[i+1,3], stats[i+1,1]]
            ratio=(x_lim[1]-x_lim[0])/(y_lim[0]-y_lim[1])
            if ratio>0.25 and ratio <4 or 0:
                #img2 = np.zeros(shape, dtype=np.uint8)
                img2[output == i + 1] = i+1
                selected_centroids.append(centroids[i+1])
                
                #wyciety obraz obiektu do ew dalszej detekcji kształtu
                #img3=img2[y_lim[1]:y_lim[0], x_lim[0]:x_lim[1]]

    #dt=np.dtype('float')
    centroids_list=np.array(selected_centroids)
    szukany_troj=[]

    if centroids_list.__len__()>3:
        tri = Delaunay(centroids_list)
        odleglosci_skala_2=[161.0, 136.0, 158.7, 213.4, 251.8, 135.5]
       # print('[{:.1f}, {:.1f}, {:.1f}, {:.1f}, {:.1f}, {:.1f}]'.format(odleglosci_skala[0],odleglosci_skala[1],odleglosci_skala[2],odleglosci_skala[3],odleglosci_skala[4],odleglosci_skala[5]))
       # print(odleglosci_skala_2)
        szukany_troj.append(math.sqrt((odleglosci_skala[2]-odleglosci_skala[0])**2+(odleglosci_skala[3]-odleglosci_skala[1])**2))
        szukany_troj.append(math.sqrt((odleglosci_skala[4]-odleglosci_skala[2])**2+(odleglosci_skala[5]-odleglosci_skala[3])**2))
        szukany_troj.append(math.sqrt((odleglosci_skala[0]-odleglosci_skala[4])**2+(odleglosci_skala[1]-odleglosci_skala[5])**2))
        #szukany_troj=[33.3, 59.89, 53.02]
        #print(szukany_troj)
        dokladnosc=12
        szukany_troj.sort()
        iter=-1
        nr_troj=NULL
        for troj in tri.simplices:
            iter=iter+1
            p=[]
            o=[]
            for i in range (0,3):
                p.append(tri.points[troj[i]])
            o.append(math.sqrt((p[0][0]-p[1][0])**2+(p[0][1]-p[1][1])**2))
            o.append(math.sqrt((p[1][0]-p[2][0])**2+(p[1][1]-p[2][1])**2))
            o.append(math.sqrt((p[2][0]-p[0][0])**2+(p[2][1]-p[0][1])**2))
            o.sort()
            blad=0
            for i in range(0,3):
                blad=blad+abs(szukany_troj[i]-o[i])
            if blad<dokladnosc:
                nr_troj=iter
                break
        if nr_troj!=NULL:
            srodek_ciezkoszci_troj=[(p[0][0]+p[1][0]+p[2][0])/3,(p[0][1]+p[1][1]+p[2][1])/3]
            img[round(srodek_ciezkoszci_troj[1]), round(srodek_ciezkoszci_troj[0])] = 1
            img2[round(srodek_ciezkoszci_troj[1]), round(srodek_ciezkoszci_troj[0])] = 255

            if 1:
                plt.figure(2)
                plt.plot(srodek_ciezkoszci_troj[0],srodek_ciezkoszci_troj[1],'*')
                plt.plot(p[0][0], p[0][1],'or')
                plt.plot(p[1][0],p[1][1],'or')
                plt.plot(p[2][0],p[2][1],'or')
            x_stacja=((srodek_ciezkoszci_troj[0]-0)*(xmax-xmin)/(ile_pikseli-0)+xmin)/1000
            y_stacja=((srodek_ciezkoszci_troj[1]-0)*(ymax-ymin)/(ile_pikseli-0)+ymin)/1000
            
        else:
            x_stacja=NULL
            y_stacja=NULL
   
        plt.figure(1)
        plt.imshow(img2)
        plt.gca().invert_yaxis()
        #plt.xlim(x_lim)
        #plt.ylim(y_lim)

        plt.figure(2)
        plt.triplot(centroids_list[:,0], centroids_list[:,1], tri.simplices)
        #plt.plot(centroids_list[:,0], centroids_list[:,1],'.')
        plt.grid('True')
        plt.xlim([0, ile_pikseli])
        plt.ylim([0, ile_pikseli])


        


    else:
        x_stacja=NULL
        y_stacja=NULL


    return x_stacja, y_stacja
    
        
            

