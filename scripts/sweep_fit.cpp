// TIMESTAMP START 2026-12-12T18:47:17-05:00 | REVISION R000002
// Continuous triangle/prism separating-axis tests for a translating solid.
// Test offsets are relative to the earlier component. Flush contact is allowed.
#include <cmath>
#include <vector>
#include <memory>
#include <algorithm>
using namespace std;

struct V {
    double x[3];
    double &operator[](int i){return x[i];}
    double operator[](int i)const{return x[i];}
    V operator-(V b)const{return {x[0]-b[0],x[1]-b[1],x[2]-b[2]};}
    V operator+(V b)const{return {x[0]+b[0],x[1]+b[1],x[2]+b[2]};}
    double dot(V b)const{return x[0]*b[0]+x[1]*b[1]+x[2]*b[2];}
    V cross(V b)const{return {x[1]*b[2]-x[2]*b[1],x[2]*b[0]-x[0]*b[2],x[0]*b[1]-x[1]*b[0]};}
};
struct Box{
    V lo{1e30,1e30,1e30},hi{-1e30,-1e30,-1e30};
    void add(V a){for(int i=0;i<3;++i){lo[i]=min(lo[i],a[i]);hi[i]=max(hi[i],a[i]);}}
    bool hits(const Box&b,const Box&motion)const{
        for(int i=0;i<3;++i)if(lo[i]+motion.lo[i]>b.hi[i]+1e-12 || hi[i]+motion.hi[i]<b.lo[i]-1e-12)return false;
        return true;
    }
};
struct Face: Box{
    V u[3],n;
    Face(const V*a){for(int i=0;i<3;i++){u[i]=a[i];add(u[i]);}n=(u[1]-u[0]).cross(u[2]-u[0]);}
    bool test(const Face&b,V offset,V d,double eps)const{
        auto sep=[&](V axis){
            double l2=axis.dot(axis);if(l2<1e-38)return false;
            double v=d.dot(axis),tol=eps*sqrt(l2);
            double p=axis.dot((u[0]-b.u[0])+offset),q=axis.dot((u[1]-b.u[0])+offset),r=axis.dot((u[2]-b.u[0])+offset);
            double y=axis.dot(b.u[1]-b.u[0]),z=axis.dot(b.u[2]-b.u[0]);
            return min({p,q,r})+min(0.,v)>=max({0.,y,z})-tol || max({p,q,r})+max(0.,v)<=min({0.,y,z})+tol;
        };
        if(sep(n)||sep(b.n))return false;
        for(int i=0;i<3;++i){
            V e=u[(i+1)%3]-u[i];
            if(sep(e.cross(d))||sep(d.cross(b.u[(i+1)%3]-b.u[i])))return false;
            for(int j=0;j<3;++j)if(sep(e.cross(b.u[(j+1)%3]-b.u[j])))return false;
        }
        return true;
    }
};
struct Tree:Box{
    Face *start,*end;
    unique_ptr<Tree> left,right;
    Tree(Face*a,Face*b):start(a),end(b){
        for(auto p=a;p<b;++p){add(p->lo);add(p->hi);}
        if(b-a<6)return;
        V range=hi-lo;int k=range[0]>range[1]?0:1;if(range[2]>range[k])k=2;
        auto m=a+(b-a)/2;
        nth_element(a,m,b,[k](const Face&x,const Face&y){return x.lo[k]+x.hi[k]<y.lo[k]+y.hi[k];});
        left=make_unique<Tree>(a,m);right=make_unique<Tree>(m,b);
    }
    bool intersect(const Tree&b,V o,V d,const Box&shift,double eps)const{
        if(!hits(b,shift))return false;
        if(left&&(!b.left||end-start>=b.end-b.start))return left->intersect(b,o,d,shift,eps)||right->intersect(b,o,d,shift,eps);
        if(b.left)return intersect(*b.left,o,d,shift,eps)||intersect(*b.right,o,d,shift,eps);
        for(auto f=start;f<end;f++){
            if(!f->hits(b,shift)||fabs(f->n.dot(d))<=eps*sqrt(f->n.dot(f->n)))continue;
            for(auto g=b.start;g<b.end;++g)if(f->hits(*g,shift)&&f->test(*g,o,d,eps))return true;
        }
        return false;
    }
};
struct Surface{
    vector<Face> faces;
    unique_ptr<Tree> tree;
};
extern "C" Surface* create_surface(const V*data,int count){
    auto s=new Surface;s->faces.reserve(count);
    for(int i=0;i<count;++i){Face f(data+3*i);if(f.n.dot(f.n)>1e-32)s->faces.push_back(f);}
    s->tree=make_unique<Tree>(s->faces.data(),s->faces.data()+s->faces.size());return s;
}
extern "C" int swept(const Surface*a,const Surface*b,const V*offsets,double eps){
    Box motion;motion.add(offsets[0]);motion.add(offsets[1]);
    return a->tree->intersect(*b->tree,offsets[0],offsets[1]-offsets[0],motion,eps);
}
extern "C" void release_surface(Surface*s){delete s;}
// TIMESTAMP END 2026-12-12T18:47:17-05:00 | REVISION R000002
