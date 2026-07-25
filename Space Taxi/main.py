import math 
import os
import random

from panda3d.core import loadPrcFileData

loadPrcFileData("", "window-title Space Taxi")
loadPrcFileData("", "win-size 1100 750") 

from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText
from direct.gui.DirectGui import DirectButton,DirectFrame
from panda3d.core import (AmbientLight, DirectionalLight, CardMaker,LineSegs,Vec4,
                          GeomVertexFormat,GeomVertexData,GeomVertexWriter,
                          GeomTriangles,Geom,GeomNode,Filename,Point3,Vec3, Point2, ExecutionEnvironment)


import gltf
GLTF_OK = True 
# try:
#     import gltf
#     GLTF_OK = True
# except Exception:
#     GLTF_OK = False

BOUND_X = 26.0
BOUND_Y = 17.0

TAXI_RADIUS = 1.2
THRUST = 24.0
DRAG = 1.3
GOAL = 6
START_TIME = 60.0


_BASE = ExecutionEnvironment.get_environment_variable("MAIN_DIR")
ASSET_DIR = os.path.join(_BASE, "Assets", "kenney_space-kit", "Models", "GLTF format")

def load_kit_model(loader,render,filename,color,target_size):
    path = os.path.join(ASSET_DIR,filename)
    # print(GLTF_OK)
    if GLTF_OK and os.path.exists(path):
        try:
            model = loader.loadModel(Filename.fromOsSpecific(path))
            mn, mx = model.getTightBounds()
            center = (mn+mx*0.5)
            longest = max(mx.x-mn.x,mx.y-mn.y,0.001)
            holder = render.attachNewNode("model_holder")
            model.reparentTo(holder)
            model.setPos(-center.x,-center.y,-mn.z)
            holder.setScale(target_size/longest)
            return holder
        except Exception:
            print("Hello")
            pass

    return make_box(render,target_size,target_size,target_size*0.6,color)


def make_box(parent,sx,sy,sz,color):
    fmt = GeomVertexFormat.getV3n3()
    vdata = GeomVertexData("box",fmt,Geom.UHStatic)
    vm = GeomVertexWriter(vdata,"vertex")
    nw = GeomVertexWriter(vdata, "normal")
    hx,hy=sx/2.0,sy/2.0
    faces = [
        ((0,0,1),[(-hx,-hy,sz),(hx,-hy,sz),(hx,hy,sz),(-hx,hy,sz)]),
        ((0,0,-1),[(-hx,hy,0),(hx,hy,0),(hx,-hy,0),(-hx,-hy,0)]),
        ((0,-1,0),[(-hx,-hy,0),(hx,-hy,0),(hx,-hy,sz),(-hx,-hy,sz)]),
        ((0,1,0),[(hx,hy,0),(-hx,hy,0),(-hx,hy,sz),(hx,hy,sz)]),
        ((1,0,0),[(hx,hy,0),(hx,hy,0),(hx,hy,sz),(hx,-hy,sz)]),
        ((-1,0,0),[(-hx,hy,0),(-hx,-hy,0),(-hx,-hy,sz),(-hx,hy,sz)])
    ]
    tris = GeomTriangles(Geom.UHStatic)
    vi = 0
    for normal, corners in faces:
        for c in corners:
            vm.addData3(*c)
            nw.addData3(*normal)
        tris.addVertices(vi,vi+1,vi+2)
        tris.addVertices(vi,vi+2,vi+3)
        vi += 4
    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode("box")
    node.addGeom(geom)
    box = parent.attachNewNode(node)
    box.setColor(Vec4(*color,1))

    return box

class Station:
    def __init__(self,name,node,label,x,y):
        self.name = name
        self.node = node
        self.label = label
        self.x = x
        self.y= y

class SpaceTaxi(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(0.95,0.55,0.35)

        self.cam.setPos(0,-22,48)
        self.cam.setHpr(0,-65,0)
        self.camLens.setFov(60)

        amb = AmbientLight("amb"); amb.setColor((0.6,0.6,0.6,1))
        self.render.setLight(self.render.attachNewNode(amb))
        sun = DirectionalLight("sun"); sun.setColor((0.8,0.8,0.8,1))
        snp = self.render.attachNewNode(sun); snp.setHpr(-30,-60,0)
        self.render.setLight(snp)

        self.build_ground() 
        self.build_stations()
        self.build_obstacles()
        self.build_taxi()

        self.vel = Vec3(0,0,0)
        self.keys = {"w": False, "a":False, "s":False, "d":False}
        for k in self.keys:
            self.accept(k,self.set_key,[k,True])
            self.accept(k+"-up",self.set_key,[k,False])

        self.build_hud()
        self.build_menu()
        self.build_end_screen()

        self.state = "MENU"
        self.reset_state()
        
        self.taskMgr.add(self.update,"update")

        

    def reset_state(self):
        self.taxi.setPos(0,0,0.4)
        self.vel = Vec3(0,0,0)
        self.delivered = 0
        self.time_left = START_TIME
        self.carrying = False
        self.dest = None
        self.update_hud()

    def start_game(self):
        self.start_frame.hide()
        self.state="PLAYING"

    def end_game(self,won):
        self.state = "WIN" if won else "LOSE"
        self.end_title["text"] = "YOU WIN!" if won else "YOU LOSE!"
        self.end_body["text"] = (
            "You delivered enough passengers, you won't get sent out an airlock!"
            if won else
            "Welp, at least you don't have to worry about hitting the quota tomorrow"
        )
        self.end_frame.show()

    def reset_game(self):
        self.end_frame.hide()
        for st in self.stations:
            st.label.setFg((0,0,0,1))
        self.reset_state()
        self.state = "PLAYING"

    def update_hud(self):
        self.passenger_text["text"] = "Passengers Left: %d/%d" % (self.delivered,GOAL)
        self.timer_text["text"] = "Time Left: %d seconds" % max(0,math.ceil(self.time_left))


    def set_key(self,key,value):
        self.keys[key]=value

    def build_ground(self):

        cm = CardMaker("ground")
        cm.setFrame(-BOUND_X,BOUND_X,-BOUND_Y,BOUND_Y)
        g = self.render.attachNewNode(cm.generate())
        g.setP(-90)
        g.setColor(0.95,0.55,0.35,1)

        ls = LineSegs(); ls.setThickness(4); ls.setColor(0.8,0.35,0.2,1)
        ls.moveTo(-BOUND_X,-BOUND_Y,0.05)
        ls.drawTo(BOUND_X,-BOUND_Y,0.05)
        ls.drawTo(BOUND_X,BOUND_Y,0.05)
        ls.drawTo(-BOUND_X,BOUND_Y,0.05)
        ls.drawTo(-BOUND_X,-BOUND_Y,0.05)
        self.render.attachNewNode(ls.create())

    
    def build_stations(self):
        layout = [
            ("A",-20,12),("B",20,12),("C",0,2),
            ("D",-20,-12),("E",20,-12),
        ]

        hangars = ["hangar_smallB.glb","hangar_largeA.glb","hangar_smallA.glb",
                   "hangar_roundB.glb","hangar_largeB.glb"]

        self.stations=[]
        for i,(name, x, y)in enumerate(layout):
            node = load_kit_model(self.loader,self.render,hangars[i],(0.85,0.85,0.9),4.0)
            node.setPos(x,y,0)
            label = OnscreenText(text="Station "+name, scale=0.06,
                                 fg=(0,0,0,1),mayChange=True)
            self.stations.append(Station(name,node,label,x,y))            

    def build_obstacles(self):
        spots = [
            (-8,7),(9,5),(-12,0),(12,-3),(0,-8),
            (-4,13),(16,9),(6,14),(-16,-7),(4,-13)
        ]

        rocks= ["a"]

        self.obstacles = []
        for i, (x, y) in enumerate(spots):
            node =load_kit_model(self.loader,self.render,rocks[i%len(rocks)],
                                 (0.25,0.25,0.3),3.0)
            
            node.setPos(x,y,0) 
            self.obstacles.append({"x":x, "y":y, "r":1.8 , "node":node})

    def build_taxi(self):
        self.taxi = load_kit_model(self.loader,self.render,
                                   "craft_speederA.glb",(1.0,0.8,0.1),2.6)
        nose = make_box(self.taxi,0.3,0.9,0.3,(1.0,0.2,0.1))
        nose.setPos(0,1.1,0.4)
        self.taxi.setPos(0,0,0.4)

    def build_end_screen(self):
        self.end_frame = DirectFrame(frameColor=(0.35,0.35,0.4,1),
                                     frameSize = (-0.6,0.6,-0.45,0.45))
        self.end_title = OnscreenText(parent=self.end_frame, text ="",
                                      pos=(0,0.28),scale=0.12,fg=(0,0,0,1), mayChange=True)
        
        self.end_body = OnscreenText(parent=self.end_frame, text ="",
                                      pos=(0,0.05),scale=0.07,fg=(0,0,0,1), mayChange=True, wordwrap=14)
        DirectButton(parent=self.end_frame, text = "Reset", scale=0.08,
                     pos=(0,0,-0.32),command=self.reset_game)
        self.end_frame.hide()

    def cursor_world_point(self):
        if self.mouseWatcherNode is None or not self.mouseWatcherNode.hasMouse():
            return None
        m = self.mouseWatcherNode.getMouse()
        near, far = Point3(),Point3()
        self.camLens.extrude(m,near,far)
        near = self.render.getRelativePoint(self.cam,near)
        far = self.render.getRelativePoint(self.cam,far)
        denom = far.z - near.z
        if abs(denom) < 1e-6:
            return None
        t = (0-near.z)/denom
        return near + (far-near)* t
    
    def position_labels(self):
        for st in self.stations:
            world = Point3(st.x,st.y,3.0)
            cam_point = self.cam.getRelativePoint(self.render,world)
            screen = Point2()
            if self.camLens.project(cam_point,screen):
                a = self.aspect2d.getRelativePoint(self.render2d,
                                                   Point3(screen.x,0,screen.y))
                st.label.setPos(a.x,a.z+0.05)    
                st.label.show()
            else:
                st.label.hide()


    def update(self,task):
        dt = globalClock.getDt()
        if dt > 0.05:
            dt=0.05
        
        self.position_labels()
        if self.state == "PLAYING":

            cursor = self.cursor_world_point()
            self.update_movement(dt,cursor)
            self.check_stations()
            self.time_left -= dt
            self.update_hud()
            if self.time_left<=0:
                self.time_left=0
                self.update_hud()
                self.end_game(self.delivered>=GOAL)
            
        
        return task.cont
    
    def update_movement(self,dt,cursor):
        pos = self.taxi.getPos()
        if cursor is not None:
            dx,dy = cursor.x - pos.x,cursor.y - pos.y
            dist=math.hypot(dx,dy)
            if dist>0.001:
                dirx,diry = dx/dist,dy/dist
                self.taxi.setH(math.degrees(math.atan2(-dirx,diry)))
                fwd = Vec3(dirx,diry,0)
                right = Vec3(diry,-dirx,0)

                if self.keys["w"]: self.vel += fwd * THRUST * dt
                if self.keys["s"]: self.vel -= fwd * THRUST * dt
                if self.keys["d"]: self.vel += right * THRUST * dt
                if self.keys["a"]: self.vel -= right * THRUST * dt

        self.vel *= math.exp(-DRAG * dt)

        new = pos + self.vel * dt
        new = self.resolve_obstacles(new)
        new = self.clamp_bounds(new)
        new.z = 0.4
        self.taxi.setPos(new)

    


    def resolve_obstacles(self,pos):
        for o in self.obstacles:
            dx,dy = pos.x - o["x"] , pos.y - o["y"]
            dist = math.hypot(dx,dy)
            minimum = o["r"] + TAXI_RADIUS
            if 0.0001 < dist < minimum:
                push = minimum - dist
                pos.x += (dy/dist) * push
                pos.y += (dy/dist) * push
                nrm = Vec3(dx/dist, dy / dist, 0)
                into = self.vel.dot(nrm)
                if into < 0:
                    self.vel -= nrm * into

        return pos

    def clamp_bounds(self,pos):
        lim_x = BOUND_X - TAXI_RADIUS
        lim_y = BOUND_Y - TAXI_RADIUS
        if pos.x<-lim_x: pos.x, self.vel.x = -lim_x,0
        if pos.x>lim_x: pos.x, self.vel.x = lim_x,0
        if pos.y<-lim_y: pos.y, self.vel.y = -lim_y,0
        if pos.y>lim_y: pos.y, self.vel.y = lim_y,0
        return pos
    

    def build_hud(self):
        self.passenger_text = OnscreenText(
            text="Passengers Left: 0/6", pos=(0,0.9), scale=0.08,
            fg=(0,0,0,1), bg = (0.9,0.55,0.4,0.8), mayChange=True
        )
        self.timer_text = OnscreenText(
            text="Time Left: 60 seconds" , pos=(0,-0.92), scale = 0.08,
            fg=(0,0,0,1), bg = (0.9,0.55,0.4,0.8), mayChange=True
        )
    
    def build_menu(self):
        self.start_frame = DirectFrame(frameColor=(0.3,0.3,0.35,1),
                                       frameSize=(-0.35,0.35,-0.12,0.12))
        
        DirectButton(parent=self.start_frame, text = "Start Game", scale = 0.09,
                     pos=(0,0,-0.01),command=self.start_game)
        


    def assign_passenger(self, origin_station):
        choices = [s for s in self.stations if s.name != origin_station.name]
        self.dest = random.choice(choices)
        self.carrying = True
        self.dest.label.setFg((0.1,0.5,0.1,1))

    def clear_destination(self):
        if self.dest:
            self.dest.label.setFg((0,0,0,1))
        self.dest = None

    def handle_station_contact(self,station):
        if not self.carrying:
            self.assign_passenger(station)
        elif self.dest and station.name == self.dest.name:
            self.delivered+=1
            self.clear_destination()
            self.carrying=False
            self.update_hud()
            if self.delivered >= GOAL:
                self.end_game(True)
                return
            self.assign_passenger(station)

    def check_stations(self):
        pos = self.taxi.getPos()
        for st in self.stations:
            if math.hypot(pos.x - st.x, pos.y - st.y) < (TAXI_RADIUS+2.2):
                self.handle_station_contact(st)
                break      
        
    


        

if __name__ == "__main__":
    SpaceTaxi().run()
