// Standalone SAX reader of Clang's -ast-dump=json. No YASA input is read.
// Count only directly spelled source sites in the main file, never macro or header locations.
#include <rapidjson/reader.h>
#include <rapidjson/filereadstream.h>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <iterator>
#include <set>
#include <string>
#include <tuple>
#include <vector>

using std::string;
struct Position {
    long long offset=-1;
    bool main=false, macro=false;
};
struct Frame {
    string key,role,kind,name,op,ref;
    bool post=false,implicit=false,hasBody=false,node=false,skip=false;
    int children=0;
    Position first,last;
};
struct Sites : rapidjson::BaseReaderHandler<rapidjson::UTF8<>, Sites> {
    string path,text;
    bool currentFile=false,translationUnit=false;
    std::vector<Frame> stack;
    std::vector<size_t> starts;
    std::set<std::tuple<string,size_t,string>> sites;
    explicit Sites(const string &file):path(file) {
        std::ifstream f(file,std::ios::binary);
        if(!f) throw std::runtime_error(file);
        text.assign(std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>());
        starts.push_back(0);
        for(size_t i=0;i<text.size();++i) if(text[i]=='\n') starts.push_back(i+1);
        stack.reserve(160);
    }
    static bool location(const string &r) {
        return r=="loc" || r=="begin" || r=="end" || r=="spellingLoc" || r=="expansionLoc";
    }
    bool Key(const char *s,rapidjson::SizeType n,bool) {
        stack.back().key.assign(s,n); return true;
    }
    bool StartObject() {
        string role=stack.empty() ? "root" : stack.back().key;
        bool node=stack.empty() || (role=="inner" && stack.back().node);
        bool skip=!stack.empty() && (stack.back().skip || stack.back().implicit);
        stack.emplace_back();
        auto &v=stack.back();
        v.role=std::move(role);v.node=node;v.skip=skip;
        return true;
    }
    // Clang elides consecutive file names, but not offsets. Never mistake
    // 'includedFrom' or a remapped presumedFile for a physical file transition.
    bool String(const char *s,rapidjson::SizeType n,bool) {
        if(stack.empty())return true;
        auto &v=stack.back();
        if(v.key=="file" && location(v.role)) currentFile=path==s;
        else if(v.key=="kind")v.kind.assign(s,n);
        else if(v.key=="name")v.name.assign(s,n);
        else if(v.key=="opcode")v.op.assign(s,n);
        return true;
    }
    bool Bool(bool b) {
        if(stack.back().key=="isImplicit")stack.back().implicit=b;
        if(stack.back().key=="isPostfix")stack.back().post=b;
        return true;
    }
    bool Uint(unsigned n){ return Uint64(n); }
    bool Uint64(uint64_t n){
        if(stack.back().key=="offset")stack.back().first.offset=n;
        return true;
    }
    static bool fn(const string &k) {
        return k=="FunctionDecl" || k=="CXXMethodDecl" || k=="CXXConstructorDecl"
               || k=="CXXDestructorDecl" || k=="CXXConversionDecl";
    }
    void emit(const Frame &v){
        if(!v.node || v.skip || v.implicit || !v.first.main || !v.last.main ||
            v.first.macro || v.last.macro || v.first.offset<0 || v.last.offset<v.first.offset ||
            (size_t)v.last.offset>=text.size())return;
        const size_t a=v.first.offset, b=v.last.offset;
        const auto row=std::upper_bound(starts.begin(),starts.end(),a)-starts.begin();
        if(fn(v.kind) && v.hasBody && !v.name.empty())
            sites.emplace("definition",row,v.name);
        else if(v.kind=="ReturnStmt" && text.compare(a,6,"return")==0)
            sites.emplace("return",row,"return");
        else if(v.kind=="UnaryOperator" && (v.op=="++" || v.op=="--") &&
                text.compare(v.post?b:a,2,v.op)==0)
            sites.emplace("increment",row,(v.post?"post":"pre")+v.op);
        else if((v.kind=="BinaryOperator" && v.op=="=") || v.kind=="CompoundAssignOperator")
            sites.emplace("assignment",row,v.op);
        else if(v.kind=="CallExpr" && !v.ref.empty())
            sites.emplace("call",row,v.ref);
    }
    bool EndObject(rapidjson::SizeType){
        auto &v=stack.back();
        if(location(v.role))v.first.main=currentFile;
        if(v.node)emit(v);
        if(stack.size()>=2){
            auto &p=stack[stack.size()-2];
            if(v.role=="begin")p.first=v.first;
            if(v.role=="end")p.last=v.first;
            if(v.role=="range"){p.first=v.first;p.last=v.last;}
            if(v.role=="spellingLoc" || v.role=="expansionLoc")p.first.macro=true;
            if(v.role=="referencedDecl" && p.kind=="DeclRefExpr" && v.kind=="FunctionDecl")
                p.ref=v.name;
            if(v.node && v.role=="inner"){
                if(v.kind=="CompoundStmt" || v.kind=="CXXTryStmt")p.hasBody=true;
                if(p.children==0 && (p.kind=="CallExpr" || p.kind=="ImplicitCastExpr" ||
                                     p.kind=="ParenExpr") && !v.ref.empty() && v.kind!="CallExpr")
                    p.ref=v.ref;
                ++p.children;
            }
        } else translationUnit=v.kind=="TranslationUnitDecl";
        stack.pop_back();
        return true;
    }
    void write(){
        if(!translationUnit || !stack.empty())throw std::runtime_error("incomplete AST");
        for(const auto &[kind,line,detail]:sites){
            if(detail.find_first_of("\t\r\n")!=string::npos) throw std::runtime_error("invalid key");
            std::cout << kind << '\t' << line << '\t' << detail << '\n';
        }
    }
};
int main(int argc,char **argv){
    if(argc!=2)return 2;
    Sites sites(argv[1]);
    char input[65536];
    rapidjson::FileReadStream stream(stdin,input,sizeof(input));
    rapidjson::Reader reader;
    if(!reader.Parse(stream,sites)) {
        std::cerr << "unexpected JSON near " << reader.GetErrorOffset() << '\n';
        return 1;
    }
    sites.write();
    return 0;
}
