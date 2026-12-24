"""Builds a crab from 29 shapes. CLEARS THE OPEN SCENE. Run: blender -b --python crab.py"""
import bpy, math, sys, time
from mathutils import Vector
from bl_ext.user_default import superformula as sf
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def mat(n,c,r=.35):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=r; return m
red,dark,cream,black=mat("Shell",(.55,.09,.03)),mat("Legs",(.42,.1,.04)),mat("Tips",(.8,.6,.4)),mat("Eyes",(.01,.01,.01),.1)
t=time.time()
body=sf.add("Crab","PUMPKIN",location=(0,0,1),size=(2.6,1.9,1),around_m=9,around_n1=6,material=red)
parts=[]
for s in(-1,1):
    for i,y in enumerate((-.35,.05,.45,.8)):
        spread=2.2-.12*abs(i-1)
        knee=Vector((s*(1.65),y*1.6,1.35)); foot=Vector((s*spread,y*2.4,0))
        parts+=[sf.add("Thigh","LIMB",start=(s*.7,y*.8,.95),end=knee,size=(.34,.34,1),taper=.25,bend=.5,material=dark),
                sf.add("Shin","LIMB",start=knee-Vector((s*.06,0,.0)),end=foot,size=(.27,.27,1),taper=.9,bend=.7,material=dark)]
    elbow=Vector((s*1.75,-1.25,1.2)); wrist=Vector((s*1.25,-2.0,1.15))
    parts+=[sf.add("Arm","LIMB",start=(s*.8,-.4,1),end=elbow,size=(.42,.42,1),bend=.6,material=dark),
            sf.add("Forearm","LIMB",start=elbow+Vector((s*.05,.1,0)),end=wrist,size=(.5,.5,1),taper=-.3,material=dark),
            sf.add("Claw","LIMB",start=wrist+Vector((0,.15,0)),end=(s*.75,-3.1,1.3),size=(.75,.5,1),taper=.85,bend=.7,material=red),
            sf.add("Thumb","LIMB",start=wrist+Vector((-s*.05,.05,-.1)),end=(s*.7,-2.95,.95),size=(.38,.34,1),taper=.85,bend=-.9,material=cream),
            sf.add("Stalk","LIMB",start=(s*.35,-.7,1.2),end=(s*.42,-1.0,1.65),size=(.16,.16,1),material=dark),
            sf.add("Eye",location=(s*.42,-1.02,1.72),size=(.27,.27,.27),material=black)]
n=sf.combine(body,parts); print("PIECES",n,len(parts)+1,"shapes",round(time.time()-t,2),"s")
sf.add("Ground","ROUNDED_BOX",location=(0,0,-.2),size=(60,60,.4),material=mat("Sand",(.55,.42,.27),.9))
S=bpy.context.scene
c=bpy.data.objects.new("c",bpy.data.cameras.new("c"));S.collection.objects.link(c);S.camera=c;c.data.lens=55
c.location=(4.2,-8,4.6);c.rotation_euler=(Vector((0,-.6,.8))-c.location).to_track_quat('-Z','Y').to_euler()
for at,e in(((4,-5,7),900),((-6,2,5),500)):
    l=bpy.data.objects.new("l",bpy.data.lights.new("l","AREA"));l.data.energy=e;l.data.size=3;l.location=at;l.rotation_euler=(-Vector(at)).to_track_quat('-Z','Y').to_euler();S.collection.objects.link(l)
S.render.engine='CYCLES';S.cycles.samples=24;S.cycles.use_denoising=True;S.cycles.device='CPU';S.cycles.max_bounces=3;S.render.resolution_x,S.render.resolution_y=1200,800
bpy.ops.wm.save_as_mainfile(filepath="crab.blend")
S.render.filepath="//crab.png";bpy.ops.render.render(write_still=True)
