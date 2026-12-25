// Goobi: Android only. All interaction with Whisk3D runs on its SDL thread.
#ifdef __ANDROID__
#include "GoobiQueue.h"
#include "GoobiGeometry.h"
#include "GoobiAsset.h"
#include "objects/Light.h"
#include "objects/Primitives.h"
#include "objects/MeshResource.h"
#include "objects/Collection.h"
#include "importers/import_obj.h"
#include "io/ProjectResources.h"
#include "io/PrefabsEditor.h"
extern void RebindMaterialMeshPart();
#include "objects/Mesh.h"
#include "objects/Materials.h"
#include "render/RenderOptions.h"
void GoobiAfterCreate(Mesh*);
#include <jni.h>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <vector>
#include "objects/Objects.h"
#include "undo/Undo.h"
#include "variables.h"
#include "ViewPorts/PopUp/PopUpBase.h"
#include "ViewPorts/ViewPort3D.h"
#include "render/RayTracer.h"
#include <SDL_system.h>
extern Viewport3D* Viewport3DActive;

extern bool g_redraw,g_objectsMoved,PlayAnimation;
void AddCube(); void AddPlane(); void AddUVSphere(); void AddCone(); void AddCylinder();
void RedoMeshPanelClose();

namespace goobi {
static Queue queue;
static std::string quote(const std::string& s) {
    std::string r="\"";
    // Bound UTF-8 names, escaping control characters before JSON encoding.
    size_t end=std::min<size_t>(s.size(),96);
    while(end<s.size() && end && ((unsigned char)s[end]&0xc0)==0x80)--end;
    for(size_t i=0;i<end;++i) {
        unsigned char ch=s[i];
        if(ch=='"'||ch=='\\')r+='\\';
        r+=ch<32?' ':ch;
    }
    return r+'"';
}
static std::string triple(float x,float y,float z) {
    if(!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(z))return "null";
    char b[128];std::snprintf(b,sizeof b,"[%.8g,%.8g,%.8g]",x,y,z);return b;
}
static std::string describe(Object* o){
    auto &p=o->pos,&r=o->rotEuler,&s=o->scale;
    std::string stats;
    if(o->getType()==ObjectType::mesh){
        auto m=static_cast<Mesh*>(o);
        stats=",\"vertices\":"+std::to_string(m->vertexSize)+",\"triangles\":"+std::to_string(m->facesSize/3)+
                ",\"materialSlots\":"+std::to_string(m->materialsGroup.size())+",\"uv\":"+(!m->uvMaps.empty()?"true":"false");
    }
    return "{\"objectId\":"+std::to_string(o->serial)+stats+",\"parentId\":"+std::to_string(o->Parent?o->Parent->serial:0)+",\"name\":"+quote(o->name)+
        ",\"type\":"+quote(W3dTypeName(o->getType()))+",\"active\":"+(o==ActiveObj?"true":"false")+
        ",\"position\":"+triple(p.x,p.z,p.y)+",\"rotation\":"+triple(r.x,r.y,r.z)+
        ",\"scale\":"+triple(s.x,s.y,s.z)+"}";
}
static Mesh* makeGeometry(const Command& c){
    if(c.mask<0||c.mask>1)return nullptr;
    if(c.mask)for(int i=0;i<3;i++)if(!std::isfinite(c.v[i])||std::abs(c.v[i])>10000.f)return nullptr;
    Geo g;const char* label="Mesh";
    if(c.op==4){
        static const char* const labels[]={"Mug","Tumbler","Bowl","Vase","Bottle"};
        if(c.shape<0||c.shape>=5)return nullptr;
        g=vessel(c.shape);label=labels[c.shape];
    }else{
        const auto& a=c.geometry;
        if(c.shape<3 || c.shape>256 || a.size()%3 || a.size()/3<=size_t(c.shape) || a.size()/3>size_t(c.shape+512))return nullptr;
        for(float x:a)if(!std::isfinite(x)||std::abs(x)>1000.f)return nullptr;
        for(int i=0;i<3*c.shape;i+=3)g.point({a[i],a[i+2],a[i+1]});
        for(size_t i=3*c.shape;i<a.size();i+=3){
            for(int k=0;k<3;k++)if(a[i+k]!=int(a[i+k]))return nullptr;
            // The user's XYZ frame swaps engine Y and Z: reverse winding too.
            g.faces.push_back({int(a[i]),int(a[i+2]),int(a[i+1])});
        }
    }
    if(!g.finish() || !g.connected())return nullptr;
    std::vector<MeshIndex> indices;
    std::vector<MeshFace> polys;
    for(const auto &f:g.faces){
        MeshFace face; face.idx=f;polys.push_back(face);
        for(size_t i=2;i<f.size();i++)indices.insert(indices.end(),{MeshIndex(f[0]),MeshIndex(f[i-1]),MeshIndex(f[i])});
    }
    Mesh* m=new Mesh(nullptr,c.mask?Vector3(c.v[0],c.v[2],c.v[1]):cursor3D.pos);
    m->SetNameObj(label);m->meshSmooth=true;m->vertexSize=int(g.p.size());m->facesSize=int(indices.size());
    m->vertex=new GLfloat[3*m->vertexSize];m->normals=new GLbyte[3*m->vertexSize];
    m->uv=new GLfloat[2*m->vertexSize]();m->vertexColor=new GLubyte[4*m->vertexSize];
    std::fill_n(m->vertexColor,4*m->vertexSize,255);
    for(int i=0;i<m->vertexSize;i++){
        V3 v=g.p[i],n=g.normal[i];int k=3*i;
        m->vertex[k]=v.x;m->vertex[k+1]=v.y;m->vertex[k+2]=v.z;
        m->normals[k]=std::lround(127*n.x);m->normals[k+1]=std::lround(127*n.y);m->normals[k+2]=std::lround(127*n.z);
    }
    m->faces=new MeshIndex[indices.size()];std::copy(indices.begin(),indices.end(),m->faces);
    m->faces3d.swap(polys);
    MaterialGroup group;group.startDrawn=0;group.indicesDrawnCount=m->facesSize;group.material=MaterialDefault;
    m->materialsGroup.push_back(group);m->ComputeBorders();
    GoobiAfterCreate(m);return m;
}
static std::string hexRGB(const float* v){
    char b[16];auto channel=[](float f){return !std::isfinite(f)?0:int(std::lround(std::max(0.f,std::min(1.f,f))*255.f));};
    std::snprintf(b,sizeof b,"#%02X%02X%02X",channel(v[0]),channel(v[1]),channel(v[2]));return quote(b);
}
static std::string materialInfo(Mesh* m,const std::string& base){
    if(m->materialsGroup.size()>64)return error("TOO_MANY_SLOTS");
    std::string out=base+",\"objectId\":"+std::to_string(m->serial)+",\"slots\":[";
    for(size_t i=0;i<m->materialsGroup.size();i++){
        const auto& g=m->materialsGroup[i];Material* mat=g.material?g.material:MaterialDefault;
        if(!mat)return error("NO_MATERIAL");
        if(i)out+=',';
        const bool image=mat->textureOn && (mat->texture || !PendingTextureOf(mat).empty());
        out+="{\"slot\":"+std::to_string(i)+",\"name\":"+quote(mat->name)+",\"color\":"+hexRGB(mat->diffuse)+
            ",\"emission\":"+hexRGB(mat->emission)+",\"specular\":"+hexRGB(mat->specular)+
            ",\"roughness\":"+std::to_string(mat->rtRoughness)+",\"metallic\":"+std::to_string(mat->rtMetallic)+
            ",\"shininess\":"+std::to_string(mat->shininess)+",\"textured\":"+(image?"true":"false")+
            ",\"triangles\":"+std::to_string(g.indicesDrawnCount/3)+"}";
    }
    return out+"]}";
}
static bool writableMesh(Object* o){
    if(!o||o->getType()!=ObjectType::mesh)return false;
    for(auto* p=o;p;p=p->Parent)if(!p->visible || p->generatedBySerial || W3dIsInstanceType(p->getType()))return false;
    auto* m=static_cast<Mesh*>(o);
    return !m->noEditable && !W3dMeshReadOnly(m,true);
}
static std::string paintMesh(Object* o,const Command& c,const std::string& base){
    if(!writableMesh(o))return error("NO_EDITABLE_MESH");
    auto* m=static_cast<Mesh*>(o);
    if(c.shape<0||c.shape>=64||size_t(c.shape)>=m->materialsGroup.size())return error("NO_SLOT");
    if(m->mesh && m->mesh->users.size()>1)return error("SHARED_MESH: make single user first");
    if(c.mask<=0||c.mask>63)return error("INVALID_MATERIAL");
    for(int i=0;i<12;i++)if(!std::isfinite(c.v[i])||c.v[i]<0||c.v[i]>(i==11?128.f:1.f))return error("INVALID_MATERIAL");
    auto& g=m->materialsGroup[c.shape];Material* src=g.material?g.material:MaterialDefault;
    if(!src)return error("NO_MATERIAL");
    std::string pending=PendingTextureOf(src);
    UndoGroupStart();
    Material* mat=W3dMaterialCopyWithUndo(src,"Goobi Color");mat->lib.clear();
    if(!pending.empty()&&!mat->texture)EnqueueTexture(mat,pending);
    if(c.mask&1)for(int i=0;i<3;i++)mat->ambient[i]=mat->diffuse[i]=c.v[i];
    if(c.mask&2){std::copy_n(c.v+3,3,mat->emission);mat->emissionStrength=1;}
    if(c.mask&4)std::copy_n(c.v+6,3,mat->specular);
    if(c.mask&8)mat->rtRoughness=c.v[9];
    if(c.mask&16)mat->rtMetallic=c.v[10];
    if(c.mask&32)mat->shininess=c.v[11];
    UndoCaptureMaterial(m,c.shape);g.material=mat;
    if(m->mesh)W3dMeshResourceChangeMaterial(m->mesh,c.shape,mat);
    UndoGroupSequentialEnd();W3dResourcesViewInvalidate();RebindMaterialMeshPart();RTInvalidate();g_redraw=true;
    return materialInfo(m,base);
}
// Observe the scene tree on both ends of a transfer. Avoid W3dLiveChanges:
// drawing editor helpers can create temporary objects between the two calls.
static unsigned observe(size_t& count){
    std::vector<Object*> nodes{SceneCollection};unsigned stamp=1;
    for(size_t i=0;i<nodes.size()&&nodes.size()<=65;i++){
        for(Object* child:nodes[i]->Childrens)if(child){
            stamp=stamp*16777619u+child->serial;nodes.push_back(child);if(nodes.size()>65)break;
        }
    }
    count=nodes.size()-1;return stamp;
}
// SDL-thread only. A patch is confined to the latest explicitly linked Forge
// upload. Never infer an editable target from a name or a client-supplied path.
struct ForgeRecord {
    unsigned root=0,revision=0;
    int64_t grant=0;
    std::map<unsigned,std::string> signatures;
    std::vector<unsigned> children; // includes optional point lights as well as meshes
};
static ForgeRecord linkedForge;
static unsigned forgeSerial=0;
static std::string forgeStamp(Mesh* m){
    std::string s=std::to_string(m->skinGeomVersion)+":"+m->name+":"+std::to_string(m->vertexSize)+":"+std::to_string(m->facesSize);
    auto bytes=[&](const void* data,size_t n){if(data&&n)s.append(static_cast<const char*>(data),n);};
    for(auto& g:m->materialsGroup){
        Material* p=g.material; bytes(&p,sizeof p); if(!p)continue;
        bytes(p->diffuse,3*sizeof(float));bytes(p->specular,3*sizeof(float));bytes(p->emission,3*sizeof(float));
        bytes(&p->shininess,sizeof p->shininess);bytes(&p->rtRoughness,sizeof(float));bytes(&p->rtMetallic,sizeof(float));bytes(&p->textureOn,sizeof p->textureOn);
    }
    bytes(m->vertex,3*sizeof(GLfloat)*m->vertexSize);bytes(m->faces,sizeof(MeshIndex)*m->facesSize);
    bytes(m->uv,2*sizeof(GLfloat)*m->vertexSize);bytes(m->normals,3*sizeof(GLbyte)*m->vertexSize);
    return s;
}
static void resetComponent(Mesh* m){
    // Only unshared static imports pass the guards below. Keep the object, parent,
    // transform and ID. This mirrors the geometry undo restore, not object deletion.
    m->UninstantiateData(W3DMD_ALL,false);
    delete[] m->vertex; m->vertex=nullptr; delete[] m->faces; m->faces=nullptr;
    delete[] m->normals; m->normals=nullptr; delete[] m->uv; m->uv=nullptr;
    delete[] m->vertexColor; m->vertexColor=nullptr;
    m->facesSize=0; m->vertexSize=0; m->FreeLayers();m->faces3d.clear(); m->materialsGroup.clear();
    m->looseEdges.clear();m->looseVerts.clear();m->sharpEdges.clear();m->seamEdges.clear();m->cornerNormal.clear();
    m->vertCtrlPoint.clear();m->posRep.clear();m->uvSelVert.clear();m->uvActiveMap=0;m->skinNCtrl=0;
    m->lastSkinFrame=-999999;m->meshSmooth=true;
}
static void fillComponent(Mesh* m,const Part& p,const std::vector<Material*>& mats){
    int n=m->vertexSize=int(p.vertices.size());m->vertex=new GLfloat[n*3];m->normals=new GLbyte[n*3];
    m->uv=new GLfloat[n*2];m->vertexColor=new GLubyte[n*4];std::fill_n(m->vertexColor,n*4,255);
    for(int i=0;i<n;i++){
        auto& pt=p.vertices[i];std::copy_n(pt.pos.data(),3,m->vertex+3*i);
        std::copy_n(pt.n.data(),3,m->normals+3*i);std::copy_n(pt.uv.data(),2,m->uv+2*i);
    }
    UVMap* layer=nullptr;
    if(p.uv){layer=new UVMap("UVMap");m->uvMaps.push_back(layer);m->uvActiveMap=0;layer->uv.reserve(6*p.faces.size());}
    for(unsigned id:p.palette){MaterialGroup g;g.material=mats[id];g.name=mats[id]->name;m->materialsGroup.push_back(g);}
    m->faces3d.reserve(p.faces.size());m->cornerNormal.reserve(9*p.faces.size());
    for(auto& t:p.faces){
        MeshFace face;face.mat=t.slot;face.idx.assign(t.ix,t.ix+3);m->faces3d.push_back(face);
        for(int k:t.ix){auto& v=p.vertices[k];m->cornerNormal.insert(m->cornerNormal.end(),v.n.begin(),v.n.end());
            if(layer)layer->uv.insert(layer->uv.end(),v.uv.begin(),v.uv.end());}
    }
    m->RegroupMeshParts();m->ComputeBorders();m->ApplyLayersToRender();
}
static std::string append(const Command& c,const std::string& base){
    size_t count=0;unsigned revision=observe(count);
    if(count>64)return error("SCENE_FULL");
    if(c.op==8)return base+",\"revision\":"+std::to_string(revision)+"}";
    if(!c.asset||revision!=c.object)return error("SCENE_CHANGED");
    auto& a=*c.asset;
    Collection* root=nullptr;
    std::vector<Mesh*> targets;
    if(a.patch){
        if(linkedForge.grant!=c.generation || linkedForge.root!=a.root || linkedForge.revision!=a.revision)return error("STALE_FORGE");
        for(auto* node:SceneCollection->Childrens)if(node && node->serial==a.root && node->getType()==ObjectType::collection)root=static_cast<Collection*>(node);
        if(!root||root->name!=a.name)return error("FORGE_CONFLICT: collection");
        std::vector<unsigned> children;
        for(auto* obj:root->Childrens)if(obj)children.push_back(obj->serial);
        if(children!=linkedForge.children)return error("FORGE_CONFLICT: children");
        for(size_t i=0;i<a.targets.size();i++){
            auto id=a.targets[i];Mesh* m=nullptr;
            for(auto* obj:root->Childrens)if(obj&&obj->serial==id&&writableMesh(obj))m=static_cast<Mesh*>(obj);
            auto prev=linkedForge.signatures.find(id);
            if(!m||prev==linkedForge.signatures.end()||m->name!=a.meshes[i].name||m->Parent!=root)return error("FORGE_CONFLICT: target");
            if((m->mesh&&m->mesh->users.size()>1)||!m->modifiers.empty()||!m->animations.empty()||!m->armatures2d.empty()||
               !m->vertexGroups.empty()||!m->uvGroups.empty()||!m->colorLayers.empty()||m->uvMaps.size()>1||
               !m->pendingEdit.empty()||!m->Childrens.empty()||!m->sharpEdges.empty()||!m->seamEdges.empty()||
               !m->looseEdges.empty()||!m->looseVerts.empty())return error("FORGE_CONFLICT: layers");
            if(prev->second!=forgeStamp(m))return error("FORGE_CONFLICT: edited");
            targets.push_back(m);
        }
    }
    if(!a.patch && count+1+a.meshes.size()+a.lights.size()>64)return error("SCENE_FULL");
    if(!a.lights.empty()&&Lights.size()+a.lights.size()>MAX_LIGHTS)return error("LIGHT_LIMIT");
    for(int i=0;i<3;i++)if(!std::isfinite(c.v[i])||std::abs(c.v[i])>10000)return error("INVALID_POSITION");
    std::vector<Material*> mats;mats.reserve(a.materials.size());
    for(auto& item:a.materials){
        Material* m=FactoryMaterial(new Material(item.name));auto* f=item.value;
        std::copy_n(f,3,m->diffuse);std::copy_n(f+3,3,m->ambient);std::copy_n(f+6,3,m->specular);std::copy_n(f+9,3,m->emission);
        m->shininess=f[12];m->rtRoughness=f[13];m->rtMetallic=f[14];m->emissionStrength=1;
        m->textureOn=item.textured;m->lighting=true;m->filtered=true;m->repeat=false;m->vertexColor=false;m->culling=true;
        if(item.textured)EnqueueTexture(m,a.texture);
        mats.push_back(m);
    }
    if(a.patch){
        UndoGroupStart();
        for(size_t i=0;i<targets.size();++i){
            Mesh* m=targets[i];UndoCaptureMeshGeo(m);resetComponent(m);fillComponent(m,a.meshes[i],mats);
        }
        UndoGroupSequentialEnd();RebindMaterialMeshPart();
    }else{
        root=new Collection(SceneCollection,Vector3(c.v[0],c.v[2],c.v[1]));root->SetNameObj(a.name);
        if(a.forge){linkedForge=ForgeRecord();linkedForge.grant=c.generation;linkedForge.root=root->serial;}
        for(auto& p:a.meshes){
            auto* m=new Mesh(root,Vector3(0,0,0));m->SetNameObj(p.name);m->meshSmooth=true;
            fillComponent(m,p,mats);
            if(a.forge)targets.push_back(m);
        }
    }
    for(auto& item:a.lights){auto* f=item.value;Light* l=Light::Create(root,f[0],f[1],f[2]);
        l->SetNameObj(item.name);l->SetDiffuse(f[3],f[4],f[5]);std::copy_n(f+6,3,l->ambient);l->intensity=f[9];}
    if(!a.patch){
        if(W3dMeshSpawnedHook)W3dMeshSpawnedHook();
        UndoGroupStart();UndoCaptureSelection();DeselectAll();root->Select();UndoCaptureCreation();UndoGroupEnd();
    }
    std::string extra;
    if(a.forge||a.patch){
        // MeshSpawned links newly created meshes to resources. ApplyToMesh
        // increments skinGeomVersion even when vertex and material data are
        // identical. Snapshot only the completed transaction, never the
        // pre-link buffers or untouched siblings (including point lights).
        for(Mesh* m:targets)linkedForge.signatures[m->serial]=forgeStamp(m);
        if(++forgeSerial==0)++forgeSerial;
        linkedForge.revision=forgeSerial;
        if(a.forge)for(auto* child:root->Childrens)if(child)linkedForge.children.push_back(child->serial);
        extra=",\"forgeRevision\":"+std::to_string(forgeSerial)+",\"patched\":"+(a.patch?"true":"false");
    }
    W3dResourcesViewInvalidate();g_objectsMoved=true;RTInvalidate();g_redraw=true;
    return base+extra+",\"object\":"+describe(root)+",\"points\":"+std::to_string(a.points)+",\"triangles\":"+std::to_string(a.triangles)+
        ",\"meshes\":"+std::to_string(a.meshes.size())+",\"materials\":"+std::to_string(mats.size())+",\"lights\":"+std::to_string(a.lights.size())+
        ",\"textureQueued\":"+(a.png?"true":"false")+"}";
}
static std::string handle(const Command& c) {
    if(!SceneCollection)return error("EDITOR_NOT_READY");
    const std::string features="\"forgeVersion\":1,\"features\":[\"goobi_vessel\",\"goobi_mesh\",\"goobi_materials\",\"goobi_material\",\"goobi_asset_begin\",\"goobi_asset_chunk\",\"goobi_asset_commit\",\"goobi_asset_cancel\"]";
    if(c.op==0)return "{"+features+"}";
    std::string base="{"+features+",\"sceneId\":"+std::to_string(SceneCollection->serial);
    Object* obj=nullptr;
    if(c.op==1||c.op==3||c.op==6||c.op==7){
        // Limit metadata and bound traversal. Don't report file paths, material data, or scripts.
        std::vector<Object*> todo{SceneCollection};
        std::string out=base+",\"objects\":[";unsigned count=0;
        for(size_t i=0;i<todo.size() && i<8192;++i){
            Object* o=todo[i]; if(!o)continue;
            if(i){
                if(c.op==1){
                    if(count>=64)return out+"],\"truncated\":true}";
                    if(count++)out+=',';
                    out+=describe(o);
                } else if(o->serial==c.object){obj=o;break;}
            }
            for(Object* child:o->Childrens){
                if(todo.size()>=(c.op==1?66u:8192u))break;
                if(child)todo.push_back(child);
            }
        }
        if(c.op==1)return out+"],\"truncated\":false}";
    }
    if(c.scene!=SceneCollection->serial)return error("SCENE_CHANGED");
    if(c.op==6){
        if(!obj||obj->getType()!=ObjectType::mesh)return error("NO_MESH");
        return materialInfo(static_cast<Mesh*>(obj),base);
    }
    if(InteractionMode!=ObjectMode || state!=editNavigation || PlayAnimation || leftMouseDown || middleMouseDown || PopUpActive)
        return error("BUSY: stop playback, close menus and switch to Object Mode");
    if(c.op==7)return paintMesh(obj,c,base);
    if(c.op==8||c.op==9)return append(c,base);
    if(c.op==2){
        static void (*const add[])()={AddCube,AddUVSphere,AddPlane,AddCone,AddCylinder};
        if(c.shape<0 || c.shape>=5)return error("UNSUPPORTED_SHAPE");
        Object* before=ActiveObj;
        add[c.shape]();
        obj=ActiveObj;
        if(!obj || obj==before || obj->getType()!=ObjectType::mesh)return error("CHECK_SCENE");
        RedoMeshPanelClose(); // no pending interactive parameters for a remote primitive
    } else if(c.op==4||c.op==5){
        obj=makeGeometry(c);if(!obj)return error("INVALID_MESH");
        if(ActiveObj!=obj)return error("CHECK_SCENE");
    } else if(c.op==3){
        if(!obj || obj->getType()!=ObjectType::mesh || !obj->visible)return error("NO_VISIBLE_MESH");
        for(Object* parent=obj;parent;parent=parent->Parent)if(parent->generatedBySerial || W3dIsInstanceType(parent->getType()))return error("LINKED_MESH");
        if(c.mask<1 || c.mask>7)return error("INVALID_TRANSFORM");
        for(int i=0;i<9;++i)if(c.mask&(1<<(i/3))){
            const float v=c.v[i];
            if(!std::isfinite(v) || (i<6?std::abs(v)>(i<3?10000.f:3600.f):(v<0.001f||v>1000.f)))return error("INVALID_TRANSFORM");
        }
        UndoTransformStartObj(obj);
        if(c.mask&1)obj->pos=Vector3(c.v[0],c.v[2],c.v[1]); // Z up in Properties
        if(c.mask&2)obj->SetRotEuler(Vector3(c.v[3],c.v[4],c.v[5]));
        if(c.mask&4)obj->scale=Vector3(c.v[6],c.v[7],c.v[8]);
        UndoTransformConfirm();g_objectsMoved=true;
    } else return error("UNSUPPORTED");
    g_redraw=true;
    return base+",\"object\":"+describe(obj)+"}";
}
}
// Local viewport shortcut, never a remote editor command. UI -> SDL intent,
// SDL -> UI snapshot. The Java thread never dereferences scene pointers.
extern bool goobiStableLights;
static std::atomic<bool> stableRequest(false);
extern "C" JNIEXPORT void JNICALL Java_com_whisk3d_GoobiPanel_nativeStableLights(JNIEnv*,jclass){stableRequest.store(true);}
static std::atomic<bool> toggleLights(false);
static std::atomic<int> lightsMode(-1);
extern "C" JNIEXPORT void JNICALL Java_com_whisk3d_GoobiPanel_nativeToggleLights(JNIEnv*,jclass){
    toggleLights.store(true);
}
extern "C" JNIEXPORT jint JNICALL Java_com_whisk3d_GoobiPanel_nativeLightsMode(JNIEnv*,jclass){
    return lightsMode.load();
}
void GoobiLightPreview(){
    Viewport3D* vp=Viewport3DActive;
    if(!vp)return;
    if(vp->view==RenderType::MaterialPreview || vp->view==RenderType::Solid)
        vp->view=RenderType::Rendered;
    RTInvalidate();g_redraw=true;
}
static void syncLighting(){
    Viewport3D* vp=Viewport3DActive;
    if(stableRequest.exchange(false) && vp){
        goobiStableLights=vp->view!=RenderType::Rendered || !goobiStableLights;
        vp->view=RenderType::Rendered;RTInvalidate();g_redraw=true;
    }
    if(toggleLights.exchange(false) && vp){
        goobiStableLights=false;
        vp->view=vp->view==RenderType::Rendered ? RenderType::MaterialPreview : RenderType::Rendered;
        RTInvalidate();g_redraw=true;
    }
    int mode=vp ? (vp->view==RenderType::Rendered ? (goobiStableLights?2:1) : 0) : -1;
    if(lightsMode.exchange(mode)==mode)return;
    JNIEnv* env=(JNIEnv*)SDL_AndroidGetJNIEnv();
    if(!env)return;
    jobject activity=(jobject)SDL_AndroidGetActivity();
    if(activity){
        jclass cls=env->GetObjectClass(activity);
        jmethodID cb=env->GetMethodID(cls,"goobiLightChanged","()V");
        if(cb)env->CallVoidMethod(activity,cb);
        env->DeleteLocalRef(cls);env->DeleteLocalRef(activity);
        if(env->ExceptionCheck())env->ExceptionClear();
    }
}
void GoobiPump(){syncLighting();goobi::queue.pump(goobi::handle);}

// The Java toggles announce intent before a WebSocket handshake. This also
// covers switching apps while connecting or waiting for a network retry.
static std::atomic<bool> goobiSession(false);
extern "C" JNIEXPORT void JNICALL Java_com_whisk3d_GoobiBridge_nativeSession(JNIEnv*,jclass,jboolean on){
    goobiSession.store(on==JNI_TRUE);
}
extern "C" void SDL_GoobiSetPausePump(int (*callback)(void));
static int pumpPaused(){
    if(!goobiSession.load())return 0;
    // CPU scene edits only. Texture decoding/upload by the renderer waits for resume.
    goobi::queue.pump(goobi::handle);
    return 1;
}
void GoobiFrameWait(bool on){SDL_GoobiSetPausePump(on ? pumpPaused : nullptr);}
extern "C" JNIEXPORT void JNICALL Java_com_whisk3d_GoobiBridge_nativeGrant(JNIEnv*,jclass,jlong generation,jboolean edit){
    goobi::queue.grant(generation,edit==JNI_TRUE);
}
extern "C" JNIEXPORT jbyteArray JNICALL Java_com_whisk3d_GoobiBridge_nativeRun(JNIEnv* env,jclass,jlong generation,jint op,jlong scene,jlong obj,jint shape,jint mask,jfloatArray values){
    int size=values?env->GetArrayLength(values):0;
    if(op<0||op>8||(op==5?(size<21||size>2313):size!=(op==7?12:9)) || scene<0 || scene>UINT32_MAX || obj<0 || obj>UINT32_MAX)return nullptr;
    goobi::Command c;c.op=op;c.scene=scene;c.object=obj;c.shape=shape;c.mask=mask;
    env->GetFloatArrayRegion(values,0,op==7?12:9,c.v);
    if(op==5){c.geometry.resize(size-9);env->GetFloatArrayRegion(values,9,size-9,c.geometry.data());}
    std::string text=goobi::queue.invoke(generation,c,3200);
    jbyteArray result=env->NewByteArray(text.size());
    if(result)env->SetByteArrayRegion(result,0,text.size(),reinterpret_cast<const jbyte*>(text.data()));
    return result;
}
extern "C" JNIEXPORT jbyteArray JNICALL Java_com_whisk3d_GoobiBridge_nativeAsset(JNIEnv* env,jclass,jlong gen,jlong scene,jlong rev,jfloatArray xyz,jbyteArray blob,jstring path){
    std::string reply=goobi::error("INVALID_ASSET");
    try{
        const int len=blob?env->GetArrayLength(blob):0;
        if(!xyz||env->GetArrayLength(xyz)!=9||!path||len<12||len>12582912||scene<=0||scene>UINT32_MAX||rev<0||rev>UINT32_MAX)return nullptr;
        goobi::Command c;c.op=9;c.generation=gen;c.scene=scene;c.object=rev;env->GetFloatArrayRegion(xyz,0,3,c.v);
        c.asset=std::make_shared<goobi::Asset>();
        std::vector<unsigned char> bytes(len);env->GetByteArrayRegion(blob,0,len,reinterpret_cast<jbyte*>(bytes.data()));
        auto* location=env->GetStringUTFChars(path,nullptr);if(!location)return nullptr;
        c.asset->texture=location;env->ReleaseStringUTFChars(path,location);
        if(goobi::decode(bytes,*c.asset) && bool(c.asset->png)==!c.asset->texture.empty())reply=goobi::queue.invoke(gen,c,4200);
    }catch(...){reply=goobi::error("INVALID_ASSET");}
    jbyteArray result=env->NewByteArray(reply.size());if(result)env->SetByteArrayRegion(result,0,reply.size(),reinterpret_cast<const jbyte*>(reply.data()));return result;
}
#endif
